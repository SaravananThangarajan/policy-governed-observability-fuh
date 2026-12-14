"""Episode-level stochastic model for assumption-violation (robustness) and
ablation experiments (v1.1.0).

This is a SIMULATION of the architecture's safeguards, not the executable FHIR
pipeline. The two safeguards it models (broker token-list check, consent-version
check) are also implemented in the executable pipeline (pgo/measure.py) and tested
end to end in tests/test_safeguards_pipeline.py; the other failure modes here are
modelled only.

It reproduces the generative process of `sim.simulate` (same location structure,
withholding probabilities and second-visit rule) but keeps per-episode state so
that specific failures can be injected after generation:

* identity mismatch at the broker (a withheld-event token credited to the wrong
  open episode);
* holder-side misclassification (false-negative and false-positive local counts);
* a holder using a stale linkage key (tokens unknown to the broker);
* stale consent at holders after opt-out revocation;
* broken cross-holder deduplication (ablation);
* growth of the non-connected (technical) gap.

Common random numbers: every replicate draws ALL of its uniforms from a stream
seeded by (seed, replicate index), in a fixed order, whatever the failure settings.
Settings run with the same seed therefore share identical synthetic worlds, so
differences between settings are paired comparisons.

Point-estimate rule: the s = 1 point estimate is WITHHELD (NaN) in any replicate in
which an integrity flag is raised (unknown tokens or consent-version mismatches),
because its identification assumptions are then known to be violated. Bounds are
still reported, widened conservatively and capped to [0, 1].

All quantities are synthetic. Error rates are stress-test settings, not estimates.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import sim

LOCS = sim.WORLD_LOCS


@dataclass
class Failure:
    id_mismatch: float = 0.0      # P(a withheld-event token is credited to a random other open episode)
    holder_fn: float = 0.0        # P(holder fails to report a truly withheld qualifying visit)
    holder_fp: float = 0.0        # P(holder falsely reports an open non-event episode as met)
    stale_key_holder: int | None = None   # index of holder whose tokens use a stale key
    revoked_share: float = 0.0    # share of opt-out patients whose opt-out was revoked before measurement
    stale_consent: float = 0.0    # P(a holder PDP still applies the revoked opt-out)
    missing_optout: float = 0.0   # share of opt-out patients whose ACTIVE opt-out is absent at holders (permissive)
    audit_coverage: float = 1.0   # P(a holder's consent-state evidence record exists for a queried patient)
    dedup: bool = True            # False = ablation: broker sums tokens without union
    version_check: bool = True    # broker compares the consent version cited in holder AuditEvents
    key_check: bool = True        # broker flags tokens that are not on its open-episode list


@dataclass
class World:
    N: int = 1413
    target: float = 0.55          # expected all-source rate (generating), as in the reference sweeps
    pi: float = 0.08
    s: float = 0.90
    weights: tuple = sim.WORLD_WEIGHTS
    withhold: tuple = sim.WORLD_WITHHOLD
    connected: tuple = sim.WORLD_CONNECTED
    second: float = 0.15

    def base_p(self):
        return self.target / (1 - self.pi + self.pi * self.s)


def with_gap(world: World, gap: float) -> World:
    """Set the non-connected location's share to `gap`, rescaling the others."""
    w = np.array(world.weights, float)
    con = np.array(world.connected, bool)
    w_con = w[con] / w[con].sum() * (1 - gap)
    w_new = np.zeros_like(w)
    w_new[con] = w_con
    w_new[~con] = gap / max((~con).sum(), 1)
    return World(**{**world.__dict__, "weights": tuple(w_new)})


def _draws(N, rng):
    """All random inputs of one replicate, in a fixed order (common random numbers)."""
    return {name: rng.random(N) for name in
            ("pl", "met", "loc1", "has2", "loc2", "wh1", "wh2", "revoke", "stale",
             "fn1", "fn2", "fp", "mis", "dest", "miss_opt", "audit")}


def _one(world: World, f: Failure, u: dict):
    N = world.N
    w = np.asarray(world.weights, float)
    w = w / w.sum()
    wh = np.asarray(world.withhold, float)
    con = np.asarray(world.connected, bool)
    L = len(w)
    p = world.base_p()

    pl = u["pl"] < world.pi                             # opt-out recorded during the period
    met = u["met"] < p * np.where(pl, world.s, 1.0)
    l1 = np.minimum(np.searchsorted(np.cumsum(w), u["loc1"], side="right"), L - 1)
    has2 = u["has2"] < world.second
    l2 = (l1 + 1 + np.minimum((u["loc2"] * (L - 1)).astype(int), L - 2)) % L

    revoked = pl & (u["revoke"] < f.revoked_share)      # registry: no longer opted out
    pl_registry = pl & ~revoked
    stale = revoked & (u["stale"] < f.stale_consent)     # a holder still applies the revoked opt-out
    missing = pl_registry & (u["miss_opt"] < f.missing_optout)   # holder lacks an active opt-out
    pl_holder = (pl_registry & ~missing) | stale
    # Detection uses the evidence a broker actually has: the consent-state record in
    # holder AuditEvents. Absent evidence is an unknown state, never "OK".
    evidence = u["audit"] < f.audit_coverage

    c1 = con[l1] & met
    c2 = con[l2] & met & has2
    h1 = c1 & (u["wh1"] < wh[l1])
    h2 = c2 & (u["wh2"] < wh[l2])
    v1, v2 = c1 & ~h1, c2 & ~h2
    reach = met & (con[l1] | (has2 & con[l2]))

    obs = met & ~pl_holder & (v1 | v2)
    open_ = ~obs
    eligible = open_ & ~pl_registry                      # episodes the broker asks holders to evaluate
    evaluable = eligible & ~pl_holder                    # holders skip patients they believe opted out
    rep1 = evaluable & h1 & ~(u["fn1"] < f.holder_fn)
    rep2 = evaluable & h2 & ~(u["fn2"] < f.holder_fn)
    fp = evaluable & ~met & (u["fp"] < f.holder_fp)

    # Tokens are per (episode, holder). A stale-key holder's tokens are unknown to the
    # broker; tokens from one stale key are consistent, so they deduplicate by episode.
    credited = np.zeros(N, bool)
    counts = np.zeros(N, int)
    unknown_eps = np.zeros(N, bool)
    for rep, loc in ((rep1, l1), (rep2, l2), (fp, l1)):
        bad = rep & (loc == f.stale_key_holder) if f.stale_key_holder is not None else np.zeros(N, bool)
        good = rep & ~bad
        unknown_eps |= bad
        credited |= good
        counts += good

    if f.id_mismatch > 0:                                # credit lands on a random eligible episode
        mis = credited & (u["mis"] < f.id_mismatch)
        targets = np.flatnonzero(eligible)
        if mis.any() and targets.size:
            idx = np.flatnonzero(mis)
            dest = targets[np.minimum((u["dest"][idx] * targets.size).astype(int), targets.size - 1)]
            credited[idx] = False
            counts[idx] = 0
            credited[dest] = True
            np.add.at(counts, dest, 1)

    K = int(credited.sum()) if f.dedup else int(counts.sum())
    m = int(obs.sum())

    # Conservative widening. Each flag adds at most one unresolved unit per episode,
    # only for open episodes not already counted as unresolved or credited.
    # Restrictive or unknown states widen (stale with evidence; no evidence at all);
    # the permissive state (missing opt-out) is flagged without widening.
    q_base = pl_registry & open_
    # Detection (all episodes) is separate from widening (open, unresolved episodes only).
    if f.version_check:
        detected = (stale & evidence) | ~evidence          # restrictive or unknown findings
        flag_consent = detected & open_ & ~credited & ~pl_registry   # widen these
        flag_missing = missing & evidence                  # permissive finding, no widening
    else:
        detected = np.zeros(N, bool)
        flag_consent = np.zeros(N, bool)
        flag_missing = np.zeros(N, bool)
    unknown_units = (unknown_eps & ~credited & ~q_base) if f.key_check else np.zeros(N, bool)
    unresolved = q_base | flag_consent | unknown_units
    q = int(unresolved.sum())
    lo = min((m + K) / N, 1.0)
    hi = min((m + K + q) / N, 1.0)
    flagged = bool(detected.any() or flag_missing.any() or (f.key_check and unknown_eps.any()))
    truly_withheld = met & ~obs & ~pl_registry & (h1 | h2)
    disclosed = obs & pl_registry                        # restricted events released to the measurer
    n_nonres = int((~pl_registry).sum()) - int(flag_consent.sum())
    s1 = float("nan") if flagged else (m + K) / max(n_nonres, 1)
    return {
        "tier0": m / N, "lo": lo, "hi": hi, "s1": s1,
        "tier1_hi": min((m + int(pl_registry.sum())) / N, 1.0),
        "truth": met.sum() / N, "truth_reach": reach.sum() / N,
        "flag_consent": int(flag_consent.sum()),
        "detected_consent": int(detected.sum()),
        "flag_unknown_tokens": int(unknown_eps.sum()) if f.key_check else 0,
        "point_withheld": float(flagged),
        "flag_missing": int(flag_missing.sum()),
        "disclosed": int(disclosed.sum()),
        "undetected_disclosed": int((disclosed & ~flag_missing).sum()),
        "misattributed": int((credited & ~truly_withheld).sum()),
        "credited": int(credited.sum()),
        "K": K, "q": q, "m": m,
    }


def run(world: World, f: Failure, reps: int, seed: int) -> dict:
    rows = [_one(world, f, _draws(world.N, np.random.default_rng([seed, i]))) for i in range(reps)]
    return {k: np.array([r[k] for r in rows], float) for k in rows[0]}


def summarize(res: dict) -> dict:
    lo, hi, tr, ta = res["lo"], res["hi"], res["truth_reach"], res["truth"]
    pp = lambda x: float(100 * np.mean(x))
    e = res["s1"] - tr
    ok = ~np.isnan(e)
    return {
        "tier0_err_pp": pp(res["tier0"] - tr),
        "s1_err_pp": float(100 * np.mean(e[ok])) if ok.any() else None,
        "s1_err_p2_5": float(100 * np.percentile(e[ok], 2.5)) if ok.any() else None,
        "s1_err_p97_5": float(100 * np.percentile(e[ok], 97.5)) if ok.any() else None,
        "point_withheld_share": float(np.mean(res["point_withheld"])),
        "width_pp": pp(hi - lo),
        "cover_connected": float(np.mean((lo <= tr + 1e-12) & (tr <= hi + 1e-12))),
        "cover_all_source": float(np.mean((lo <= ta + 1e-12) & (ta <= hi + 1e-12))),
        "lo_above_truth": float(np.mean(lo > tr + 1e-12)),
        "hi_below_truth": float(np.mean(hi < tr - 1e-12)),
        "tier1_cover_connected": float(np.mean((res["tier0"] <= tr) & (tr <= res["tier1_hi"]))),
        "mean_flag_consent": float(np.mean(res["flag_consent"])),
        "mean_flag_unknown_tokens": float(np.mean(res["flag_unknown_tokens"])),
        "share_reps_flagged": float(np.mean(res["point_withheld"])),
        "reps": int(res["point_withheld"].size),
        "reps_point_withheld": int(np.sum(res["point_withheld"])),
        "reps_point_retained": int(res["point_withheld"].size - np.sum(res["point_withheld"])),
        "mean_detected_consent": float(np.mean(res["detected_consent"])),
        "gap_connected_vs_all_pp": pp(ta - tr),
        "mean_flag_missing": float(np.mean(res["flag_missing"])),
        "mean_disclosed": float(np.mean(res["disclosed"])),
        "mean_undetected_disclosed": float(np.mean(res["undetected_disclosed"])),
        "misattributed_share": float(np.sum(res["misattributed"]) / max(np.sum(res["credited"]), 1)),
    }


def paired(res_a: dict, res_b: dict, metric: str = "cover") -> dict:
    """Paired difference (a - b) with Monte Carlo SE; valid because both runs used the
    same seed and therefore identical replicate-level random inputs."""
    def per_rep(r):
        if metric == "cover":
            return ((r["lo"] <= r["truth_reach"] + 1e-12) & (r["truth_reach"] <= r["hi"] + 1e-12)).astype(float)
        if metric == "width":
            return 100 * (r["hi"] - r["lo"])
        raise ValueError(metric)
    d = per_rep(res_a) - per_rep(res_b)
    return {"metric": metric, "mean_diff": float(np.mean(d)),
            "mcse": float(np.std(d, ddof=1) / np.sqrt(d.size)), "reps": int(d.size)}

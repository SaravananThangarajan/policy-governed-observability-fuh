"""v1.1.0 robustness (WP3) and comparator/ablation (WP4) experiments.

All settings share the same paired synthetic worlds (common random numbers, seed
SEED with replicate index), so differences between settings are paired.

Every setting uses the reference-world structure (N = 1,413; generating rate 55%;
8% patient-level opt-out with s = 0.9; location weights and withholding as in
v1.0.0, including the 15% non-connected practice) unless the experiment varies it.
Error rates are stress-test settings, not estimates of real-world prevalence.

Usage: python scripts/robustness.py [--out outputs] [--reps 4000]
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pgo import robust   # noqa: E402

SEED = 20261214


def row(label, world, failure, reps, rng, **extra):
    # `rng` is the common seed: every setting runs on the same paired synthetic worlds.
    s = robust.summarize(robust.run(world, failure, reps, rng))
    return {"setting": label, **extra, **s}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--reps", type=int, default=4000)
    a = ap.parse_args()
    rng = SEED          # common random numbers across all settings (paired comparisons)
    W = robust.World()
    F = robust.Failure()
    R = a.reps
    out = {"seed": SEED, "reps": R, "world": W.__dict__, "experiments": {}}
    ex = out["experiments"]

    ex["baseline"] = [row("no failure", W, F, R, rng)]

    # E1 identity linkage: random mismatch (undetectable) and stale key at one holder (detectable).
    ex["E1_identity_mismatch"] = [row(f"{e:.0%} mismatch", W, replace(F, id_mismatch=e), R, rng, rate=e)
                                  for e in (0.0, 0.01, 0.05, 0.10)]
    ex["E1_stale_key"] = [
        row("Part 2 holder stale key, key check on", W, replace(F, stale_key_holder=2), R, rng, key_check=True),
        row("Part 2 holder stale key, key check off", W, replace(F, stale_key_holder=2, key_check=False), R, rng,
            key_check=False)]

    # E2 holder misclassification: false negatives and false positives, separately.
    ex["E2_holder_false_negative"] = [row(f"FN {e:.0%}", W, replace(F, holder_fn=e), R, rng, rate=e)
                                      for e in (0.0, 0.01, 0.05, 0.10)]
    ex["E2_holder_false_positive"] = [row(f"FP {e:.0%}", W, replace(F, holder_fp=e), R, rng, rate=e)
                                      for e in (0.0, 0.01, 0.05, 0.10)]

    ex["E2_holder_combined_errors"] = [row(f"FN {e:.0%} + FP {e:.0%}", W, replace(F, holder_fn=e, holder_fp=e), R, rng, rate=e)
                                       for e in (0.01, 0.05, 0.10)]

    # E3 stale consent after revocation (20% of opt-outs revoked), version check on vs off.
    ex["E3_stale_consent"] = []
    for st in (0.0, 0.25, 0.5, 1.0):
        for vc in (True, False):
            ex["E3_stale_consent"].append(
                row(f"stale {st:.0%}, version check {'on' if vc else 'off'}", W,
                    replace(F, revoked_share=0.20, stale_consent=st, version_check=vc), R, rng,
                    stale=st, version_check=vc))

    # E3b incomplete consent-state evidence (absent AuditEvent evidence = unknown, widens)
    ex["E3b_audit_evidence_coverage"] = [row(f"evidence for {c:.0%} of queries", W,
                                             replace(F, audit_coverage=c), R, rng, audit_coverage=c)
                                         for c in (1.0, 0.99, 0.95, 0.80)]
    # E3c permissive failure: ACTIVE opt-out missing at holders (over-disclosure)
    ex["E3c_missing_optout_at_holder"] = []
    for mo in (0.0, 0.10, 0.25, 0.50):
        for vc in (True, False):
            ex["E3c_missing_optout_at_holder"].append(
                row(f"missing {mo:.0%}, consent-state check {'on' if vc else 'off'}", W,
                    replace(F, missing_optout=mo, version_check=vc), R, rng, missing=mo, version_check=vc))

    # E4 outcome-dependent opt-out (extends v1.0.0, which used s = 0.9 only).
    ex["E4_outcome_dependent_optout"] = [row(f"s = {s}", replace(W, s=s), F, R, rng, s=s)
                                         for s in (0.5, 0.7, 0.9, 1.0, 1.2, 1.5)]

    # E5 combined policy and technical gaps.
    ex["E5_technical_gap"] = [row(f"gap {g:.0%}", robust.with_gap(W, g), F, R, rng, gap=g)
                              for g in (0.0, 0.05, 0.15, 0.30)]

    # WP4a comparators on the baseline world: report bound widths and validity.
    res = robust.run(W, F, R, SEED)
    tr = res["truth_reach"]
    def cov(lo, hi):
        return float(np.mean((lo <= tr + 1e-12) & (tr <= hi + 1e-12)))
    out["WP4_comparators"] = {
        "conventional_point_tier0": {"mean_err_pp": float(100 * np.mean(res["tier0"] - tr)),
                                     "coverage": float(np.mean(np.isclose(res["tier0"], tr)))},
        "tier1_registry_only": {"width_pp": float(100 * np.mean(res["tier1_hi"] - res["tier0"])),
                                "coverage": cov(res["tier0"], res["tier1_hi"])},
        "manski_all_unobserved_missing": {"width_pp": float(100 * np.mean(1 - res["tier0"])),
                                          "coverage": cov(res["tier0"], np.ones_like(tr))},
        "manski_given_broker_counts": {"width_pp": float(100 * np.mean(res["hi"] - res["lo"])),
                                       "coverage": cov(res["lo"], res["hi"]),
                                       "note": "Identical to the broker bounds by construction: same inputs, same algebra"},
    }

    # WP4b ablations: each ablation is paired with its OWN matched control (same seed,
    # same injected failure, safeguard on vs off), with paired Monte Carlo SEs.
    fail = replace(F, revoked_share=0.20, stale_consent=0.5, stale_key_holder=2)
    pairs = [
        ("token-list (key) check", fail, replace(fail, key_check=False)),
        ("consent-state check", fail, replace(fail, version_check=False)),
        ("consent-state check, permissive failure (missing opt-out 25%)",
         replace(F, missing_optout=0.25), replace(F, missing_optout=0.25, version_check=False)),
        ("cross-holder deduplication (no injected failure)", F, replace(F, dedup=False)),
    ]
    out["WP4_ablations"] = []
    for name, f_on, f_off in pairs:
        r_on, r_off = robust.run(W, f_on, R, SEED), robust.run(W, f_off, R, SEED)
        s_on, s_off = robust.summarize(r_on), robust.summarize(r_off)
        out["WP4_ablations"].append({
            "element": name,
            "with": {"setting": f"with {name}", **s_on},
            "without": {"setting": f"without {name}", **s_off},
            "paired_coverage_diff": robust.paired(r_on, r_off, "cover"),
            "paired_width_diff_pp": robust.paired(r_on, r_off, "width"),
        })

    res_dir = Path(a.out) / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    (res_dir / "robustness.json").write_text(json.dumps(out, indent=2))
    write_md(out, res_dir / "robustness.md")
    print("wrote", res_dir / "robustness.json")


def write_md(d, path):
    L = ["# WP3 robustness and WP4 comparator/ablation results (v1.1.0 candidate)", "",
         f"Seed {d['seed']}; {d['reps']:,} paired replicates per setting (common random numbers); N = 1,413; "
         "generating rate 55%; 8% opt-out (s = 0.9 unless varied); reference location structure incl. 15% "
         "non-connected practice. Error rates are stress-test settings, not prevalence estimates.",
         "Pairing: settings that vary only a failure or safeguard run on IDENTICAL replicate worlds. Settings "
         "that vary a generating parameter (E4 outcome ratio s, E5 technical gap) share common random numbers "
         "but realize different worlds.",
         "Coverage = share of replicates whose bounds contain the truth. The s = 1 point estimate is withheld "
         "in replicates with an integrity flag; its error is averaged over the remaining replicates.", "",
         "Point error is averaged over replicates that retained a point estimate; the exact retained/withheld "
         "replicate counts are shown. Widening flags (unknown tokens; consent findings on open episodes) are "
         "shown separately from permissive findings (opt-out missing at holder: flagged, no widening).", "",
         "| Experiment | Setting | Coverage, connected truth | Coverage, all-source truth | Lower bound above truth "
         "| Upper bound below truth | s=1 error (pp) | Point retained / withheld (reps) | Width (pp) "
         "| Widening flags: consent episodes / unknown tokens | Permissive flags: missing opt-out |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]

    def fmt(exp, r):
        s1 = "—" if r["s1_err_pp"] is None else f"{r['s1_err_pp']:+.2f}"
        return (f"| {exp} | {r['setting']} | {100*r['cover_connected']:.1f}% | {100*r['cover_all_source']:.1f}% | "
                f"{100*r['lo_above_truth']:.1f}% | {100*r['hi_below_truth']:.1f}% | {s1} | "
                f"{r['reps_point_retained']:,} / {r['reps_point_withheld']:,} | {r['width_pp']:.2f} | "
                f"{r['mean_flag_consent']:.1f} / {r['mean_flag_unknown_tokens']:.1f} | {r['mean_flag_missing']:.1f} |")
    for k, v in d["experiments"].items():
        L += [fmt(k, r) for r in v]
    for ab in d["WP4_ablations"]:
        L += [fmt("WP4 ablation", ab["with"]), fmt("WP4 ablation", ab["without"])]
    L += ["", "## WP4 ablations: paired differences (with minus without; same replicate worlds)", "",
          "| Element | Coverage difference (pp) ± Monte Carlo SE | Width difference (pp) ± Monte Carlo SE | Point retained/withheld reps (with; without) | s=1 error with / without (pp) |",
          "|---|---|---|---|---|"]
    for ab in d["WP4_ablations"]:
        c, w = ab["paired_coverage_diff"], ab["paired_width_diff_pp"]
        L.append(f"| {ab['element']} | {100*c['mean_diff']:+.2f} ± {100*c['mcse']:.2f} | "
                 f"{w['mean_diff']:+.2f} ± {w['mcse']:.2f} | "
                 f"{ab['with']['reps_point_retained']}/{ab['with']['reps_point_withheld']}; "
                 f"{ab['without']['reps_point_retained']}/{ab['without']['reps_point_withheld']} | "
                 f"{'—' if ab['with']['s1_err_pp'] is None else format(ab['with']['s1_err_pp'], '+.2f')} / "
                 f"{'—' if ab['without']['s1_err_pp'] is None else format(ab['without']['s1_err_pp'], '+.2f')} |")
    L += ["", "Deduplication: no change in connected-source coverage in this simulated world (few episodes have "
          "withheld visits at two holders); it shifts the s = 1 point estimate slightly (see last column). "
          "Monte Carlo SEs describe simulation precision, not clinical uncertainty."]
    L += ["", "## Governance metrics (selected)", "",
          "| Setting | Restricted episodes disclosed (mean) | Disclosed but undetected (mean) | Patients flagged missing (mean) |",
          "|---|---|---|---|"]
    for r in d["experiments"]["E3c_missing_optout_at_holder"]:
        L.append(f"| {r['setting']} | {r['mean_disclosed']:.1f} | {r['mean_undetected_disclosed']:.1f} | {r['mean_flag_missing']:.1f} |")
    L += ["", "| Identity mismatch | Share of credited episodes attributed to the wrong episode |", "|---|---|"]
    for r in d["experiments"]["E1_identity_mismatch"]:
        L.append(f"| {r['setting']} | {100*r['misattributed_share']:.1f}% |")
    c = d["WP4_comparators"]
    L += ["", "## WP4 comparators (baseline world)", "", "| Method | Mean width (pp) | Coverage of connected truth |",
          "|---|---|---|",
          f"| Conventional point (Tier 0) | point; mean error {c['conventional_point_tier0']['mean_err_pp']:+.2f} pp "
          f"| {100*c['conventional_point_tier0']['coverage']:.1f}% |",
          f"| Registry-only range (Tier 1) | {c['tier1_registry_only']['width_pp']:.2f} | "
          f"{100*c['tier1_registry_only']['coverage']:.1f}% |",
          f"| Manski, all unobserved episodes treated as missing | {c['manski_all_unobserved_missing']['width_pp']:.2f} "
          f"| {100*c['manski_all_unobserved_missing']['coverage']:.1f}% |",
          f"| Manski given the broker's counts (= proposed bounds) | {c['manski_given_broker_counts']['width_pp']:.2f} "
          f"| {100*c['manski_given_broker_counts']['coverage']:.1f}% |", "",
          "Same inputs give the same algebra: the contribution is how the counts are obtained (governed, "
          "deduplicated, provenance-checked), not a new estimator.", "",
          "Scope: these results come from the episode-level simulation in pgo/robust.py. Its consent "
          "detection models the evidence a broker actually has (consent-state records in holder AuditEvents; "
          "absent evidence is treated as unknown and widens). The token-list and consent-state safeguards are "
          "also implemented in the executable FHIR pipeline and tested end to end through MeasureReport "
          "generation and validation (tests/test_safeguards_pipeline.py). Holder misclassification, identity "
          "mismatch, deduplication and technical-gap scenarios are simulated only. Detection is retrospective: "
          "it cannot undo a disclosure that already occurred."]
    path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()

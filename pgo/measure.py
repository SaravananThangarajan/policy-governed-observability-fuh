"""Simplified FUH-AD (30-day) evaluation at three reporting tiers.

Tier 0  "naive": the measure engine counts what it can see. Under silent denial
        this is the fixed-denominator Regime B with hidden numerator events.
Tier 1  "measurer-side bounds": an aggregate count of episodes under patient-level
        restriction (from the HIE consent registry) gives assumption-free bounds
        for that mechanism only. Record-level restrictions remain invisible.
Tier 2  "honest broker": holders evaluate the numerator locally for episodes the
        measurer could not close and return keyed tokens to the HIE broker, which
        releases only aggregate counts (K) with small-cell suppression.

Simplifications (documented, ILLUSTRATIVE): no FUH denominator exclusions
(e.g., readmission/transfer logic), illustrative value-set subsets, follow-up
window 1-30 days after discharge, one measure-period.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import codes as C
from .cohort import CONNECTED_HOLDERS, ORGS, World
from .pdp import POLICY_VERSION, PolicySetJ, Request
from .server import HolderServer

SMALL_CELL = 11       # counts 1..10 are suppressed (CMS-style cell-size rule)
MEASURER_ACTOR = "summit-dqm-engine"


def is_qualifying(enc: dict, discharge: date) -> bool:
    if enc["class"]["code"] != "AMB":
        return False
    cpt = {c["code"] for t in enc.get("type", []) for c in t["coding"] if c["system"] == C.CPT}
    dx = {c["code"] for r in enc.get("reasonCode", []) for c in r["coding"]}
    if not (cpt & set(C.MH_VISIT_CPT)) or not (dx & set(C.MENTAL_ILLNESS_DX)):
        return False
    d = (date.fromisoformat(enc["period"]["start"][:10]) - discharge).days
    lo, hi = C.FOLLOW_UP_WINDOW_DAYS
    return lo <= d <= hi


def denominator(world: World):
    """Fixed denominator from the measurer's own claims-derived index discharges."""
    eps = []
    for c in world.claims:
        dis = date.fromisoformat(c["period"]["end"])
        dx = {cd["code"] for r in c["reasonCode"] for cd in r["coding"]}
        if world.cfg.period_start <= dis <= world.cfg.last_discharge and \
                dx & set(C.MENTAL_ILLNESS_DX):
            eps.append({"episode": c["identifier"][0]["value"],
                        "patient": c["subject"]["reference"].split("/")[1],
                        "discharge": dis})
    return eps


@dataclass
class Run:
    N: int
    observed_met: dict                      # episode -> bool
    servers: dict
    broker_response: dict = field(default_factory=dict)
    holder_responses: list = field(default_factory=list)
    broker_internal: dict = field(default_factory=dict)


def build_servers(world: World, mode="query-time", deny_mode="silent",
                  stale_consent_holders=None, holder_consent_views=None):
    """`stale_consent_holders` (v1.1.0 failure injection, default None = v1.0.0
    behaviour): {holder: set(patient ids)} whose LATEST HIE consent version that
    holder has not received, e.g. a revocation that did not propagate."""
    trusted = {o: v["type"] for o, v in ORGS.items()}
    J = PolicySetJ(trusted, evaluation_mode=mode,
                   trusted_actors={"org-meas": {MEASURER_ACTOR}})
    stale = stale_consent_holders or {}

    def view(h):
        if holder_consent_views and h in holder_consent_views:
            return holder_consent_views[h]       # failure injection: arbitrary holder view
        pids = stale.get(h)
        if not pids:
            return world.hie_consents
        return {pid: (vs[:-1] if pid in pids and len(vs) > 1 else vs)
                for pid, vs in world.hie_consents.items()}
    return {h: HolderServer(h, world.stores[h], view(h), world.p2_consents, J,
                            deny_mode=deny_mode) for h in CONNECTED_HOLDERS}, J


def run_tier0(world: World, servers: dict) -> Run:
    eps = denominator(world)
    obs = {}
    for e in eps:
        R = Request(e["patient"], MEASURER_ACTOR, "org-meas", C.PURPOSE_QUALITY,
                    "Encounter", world.cfg.query_time)
        lo = e["discharge"] + timedelta(days=C.FOLLOW_UP_WINDOW_DAYS[0])
        hi = e["discharge"] + timedelta(days=C.FOLLOW_UP_WINDOW_DAYS[1])
        met = False
        for h, srv in servers.items():
            b = srv.search_encounters(R, lo, hi)
            met |= any(is_qualifying(x["resource"], e["discharge"]) for x in b["entry"]
                       if x["resource"]["resourceType"] == "Encounter")
        obs[e["episode"]] = met
    return Run(len(eps), obs, servers)


def _patient_level_restricted(srv: HolderServer, pid, discharge, query_time):
    """Does a patient-level rule (J2) block any day of this episode's window?"""
    for d in range(C.FOLLOW_UP_WINDOW_DAYS[0], C.FOLLOW_UP_WINDOW_DAYS[1] + 1):
        day = (discharge + timedelta(days=d)).isoformat()
        probe = {"resourceType": "Encounter", "period": {"start": day}, "meta": {},
                 "subject": {"reference": f"Patient/{pid}"}}
        R = Request(pid, MEASURER_ACTOR, "org-meas", C.PURPOSE_QUALITY, "Encounter",
                    query_time)
        dec = srv.decide(R, probe)
        if not dec.permit and dec.rule == "J2-hie-opt-out":
            return True
    return False


def _suppress(n):
    return None if 0 < n < SMALL_CELL else n


def _reporting_basis(bases):
    """Choose a release category or stop when the simulated rule set is incomplete.

    An indeterminate or unsupported denial is not evidence that the event can be
    counted in one of the three supported privacy buckets. Do not guess.
    """
    priority = ("J2-hie-opt-out", "J3-part2-no-covering-consent",
                "J4-hipaa-selfpay-restriction")
    unknown = set(bases).difference(priority)
    if unknown:
        raise ValueError(f"Cannot release count with unresolved PDP rules: {sorted(unknown)}")
    return next((basis for basis in priority if basis in bases), None)


def _privacy_release_counts(by_basis):
    """Suppress total K when it would reveal a hidden cause-specific small cell.

    This is arithmetic protection, not access authorization. Production counts
    need additional safeguards against repeated and differencing queries.
    """
    k = sum(by_basis.values())
    suppressed_parts = [v for v in by_basis.values() if 0 < v < SMALL_CELL]
    minimum = k - sum(suppressed_parts) + len(suppressed_parts)
    maximum = k - sum(suppressed_parts) + (SMALL_CELL - 1) * len(suppressed_parts)
    k_released = None if suppressed_parts else _suppress(k)
    return k_released, (minimum, maximum)


def _query_key(holder, pid, lo, hi):
    return (holder, pid, lo.isoformat(), hi.isoformat())


def _consent_state_check(world: World, run: Run, eps):
    """Safeguard (v1.1.0), reconciled PER QUERY, not per patient.

    Expected-query ledger: for every denominator episode the measurer sent one search
    to every connected holder, identified by (holder, patient, window start, window
    end) at the measurement time. Each holder AuditEvent records that query (query
    entity), the evaluation time (recorded) and affirmative consent-state evidence:
    the latest HIE consent version the holder held for the patient, or "none-held".

    Scope: HIE patient-level opt-out consent only (not Part 2 consents or self-pay
    restrictions), and version IDENTITY only, not the policy content or whether the
    holder executed it correctly.

    Categories, per episode (an episode is affected if ANY holder's query for it is):
      stale          holder held an older version than the registry (restrictive risk)
      missing        registry has a consent, holder held none (permissive: possible
                     unauthorized disclosure, detected only AFTER it occurred)
      contradictory  holder held a version the registry lacks, or the ledger shows
                     conflicting evidence / evaluation time for the same query
      no-evidence    no AuditEvent with consent-state evidence for an expected query
    Returns {category: set(episode ids)} over ALL episodes (detection), irrespective of
    whether the outcome was observed. Whether to widen is decided separately."""
    reg = {pid: (vs[-1]["id"], int(vs[-1]["meta"]["versionId"]))
           for pid, vs in world.hie_consents.items() if vs}
    ledger = {}
    for h, srv in run.servers.items():
        for ev in srv.audit:
            ents = ev.get("entity", [])
            desc = next((e.get("description") for e in ents if e.get("description")), "")
            try:
                params = dict(kv.split("=", 1) for kv in desc.split("?", 1)[1].split("&")
                              if not kv.startswith("date="))
                dates = [kv[5:] for kv in desc.split("?", 1)[1].split("&") if kv.startswith("date=")]
                lo = next(d[2:] for d in dates if d.startswith("ge"))
                hi = next(d[2:] for d in dates if d.startswith("le"))
                key = (h, params["patient"], lo, hi)
            except (IndexError, KeyError, StopIteration, ValueError):
                continue
            state = None
            for ent in ents:
                det = [d.get("valueString") for d in ent.get("detail", [])
                       if d.get("type") == "consent-state"]
                if det:
                    if det[0] == "none-held":
                        state = ("none",)
                    else:
                        ref = ent["what"]["reference"].split("/")
                        state = (ref[1], int(ref[3]))
            if state is None:
                continue                                    # audit without evidence = no evidence
            ledger.setdefault(key, set()).add((state, ev.get("recorded")))
    out = {"stale": set(), "missing": set(), "contradictory": set(), "no-evidence": set()}
    for e in eps:
        lo = e["discharge"] + timedelta(days=C.FOLLOW_UP_WINDOW_DAYS[0])
        hi = e["discharge"] + timedelta(days=C.FOLLOW_UP_WINDOW_DAYS[1])
        pid = e["patient"]
        for h in run.servers:
            got = ledger.get(_query_key(h, pid, lo, hi))
            if not got:
                out["no-evidence"].add(e["episode"])
                continue
            if len(got) > 1 or any(t != world.cfg.query_time for _, t in got):
                out["contradictory"].add(e["episode"])
                continue
            ((state, _),) = got
            if state == ("none",):
                if pid in reg:
                    out["missing"].add(e["episode"])
            elif pid not in reg or state[0] != reg[pid][0] or state[1] > reg[pid][1]:
                out["contradictory"].add(e["episode"])
            elif state[1] < reg[pid][1]:
                out["stale"].add(e["episode"])
    return out


def _release(n):
    """Small-cell protection for integrity counts: (released value, conservative units)."""
    if 0 < n < SMALL_CELL:
        return None, SMALL_CELL - 1
    return n, n


def honest_broker(world: World, run: Run, include_patient_level_in_K=False,
                  key=b"broker-holder-shared-secret-demo", holder_keys=None,
                  key_check=True, version_check=True):
    """HIE as honest broker. Measurer sends the full episode list with its observed
    flags; each connected holder evaluates the numerator locally for open episodes
    and returns HMAC tokens (no identities) with the PDP basis that withheld them.
    Broker unions tokens, applies small-cell suppression, returns counts only."""
    eps = denominator(world)
    any_srv = next(iter(run.servers.values()))
    # Patient-level restriction is read from the HIE registry's own consent view,
    # not from any holder (a holder may hold stale consent).
    registry = HolderServer("org-hie", [], world.hie_consents, world.p2_consents, any_srv.J)
    open_eps = [e for e in eps if not run.observed_met[e["episode"]]]
    pl = {e["episode"] for e in eps
          if _patient_level_restricted(registry, e["patient"], e["discharge"],
                                       world.cfg.query_time)}

    tokens = {}            # token -> set of bases
    holder_params = []
    for h, srv in run.servers.items():
        out = []
        for e in open_eps:
            R = Request(e["patient"], MEASURER_ACTOR, "org-meas", C.PURPOSE_QUALITY,
                        "Encounter", world.cfg.query_time)
            bases = set()
            for enc in srv.local_encounters(e["patient"]):
                if is_qualifying(enc, e["discharge"]):
                    d = srv.decide(R, enc)
                    if d.permit:
                        raise ValueError("Permitted qualifying visit on an open episode: broker view inconsistent")
                    bases.add(d.rule)
            if bases:
                hkey = (holder_keys or {}).get(h, key)
                tok = hmac.new(hkey, e["episode"].encode(), hashlib.sha256).hexdigest()[:24]
                out.append((tok, sorted(bases)))
                tokens.setdefault(tok, set()).update(bases)
        holder_params.append(_holder_parameters(h, out))

    tok_of = {hmac.new(key, e["episode"].encode(), hashlib.sha256).hexdigest()[:24]: e["episode"]
              for e in open_eps}
    priority = ["J2-hie-opt-out", "J3-part2-no-covering-consent",
                "J4-hipaa-selfpay-restriction"]
    by_basis = {b: 0 for b in priority}
    K = 0
    K_pl = 0
    # Safeguard (v1.1.0): tokens not on the broker's own open-episode list (e.g. a
    # holder on a stale key) cannot be linked; they are never counted in K. With
    # key_check they are reported and widen the upper bound; without it they are
    # silently dropped (ablation).
    unknown = {t: b for t, b in tokens.items() if t not in tok_of}
    tokens = {t: b for t, b in tokens.items() if t in tok_of}
    for tok, bases in tokens.items():
        basis = _reporting_basis(bases)
        if basis is None:
            raise ValueError("Cannot release a broker token without an attributed PDP rule")
        if basis == "J2-hie-opt-out":
            K_pl += 1
            if not include_patient_level_in_K:
                continue
        by_basis[basis] += 1
        K += 1
    n_pl = len(pl)
    n_pl_obs = sum(run.observed_met[e] for e in pl)
    # With patient-level episodes included, holders have checked every open episode,
    # so nothing remains unascertained at connected sources.
    n_pl_open = 0 if include_patient_level_in_K else n_pl - n_pl_obs
    # Primary and cause-specific releases must be protected together. Publishing
    # K when just one basis is suppressed could reveal its exact count by
    # subtraction from the other published bases.
    k_released, (k_min, k_max) = _privacy_release_counts(by_basis)
    # Keep secret diagnostics on the execution object, OUTSIDE the response
    # returned to callers; no underscore-prefix convention is an access control.
    run.broker_internal = {
        "K": K,
        "episodes_in_K": sorted(tok_of[t] for t, b in tokens.items()
                                if include_patient_level_in_K or
                                "J2-hie-opt-out" not in b),
    }
    resp = {
        "K": k_released, "K_released": k_released,
        "K_release_bounds": (k_min, k_max),
        "by_basis": {b: _suppress(v) for b, v in by_basis.items()
                     if b != "J2-hie-opt-out" or include_patient_level_in_K},
        "n_patient_level": n_pl, "n_patient_level_observed_met": n_pl_obs,
        "n_patient_level_open": n_pl_open,
        "include_patient_level_in_K": include_patient_level_in_K,
    }
    # Integrity flags are added only when raised, so a clean run's broker response is
    # unchanged. Rule: RESTRICTIVE or UNKNOWN integrity states (unknown tokens, stale,
    # contradictory or absent consent evidence) may hide qualifying events, so their
    # open, unresolved episodes widen the upper bound. A PERMISSIVE state (consent
    # missing at the holder) cannot hide events (it over-discloses), so it is flagged
    # without widening. Any flag withholds the point estimate. Released flag counts
    # use small-cell suppression; suppressed counts widen by the maximum of their range.
    n_unknown = len(unknown) if key_check else 0
    state = _consent_state_check(world, run, eps) if version_check else {}
    credited = set(run.broker_internal["episodes_in_K"])
    open_ids = {e["episode"] for e in open_eps}
    # Detection and statistical adjustment are separate. Every detected finding is
    # recorded (and withholds the point estimate), whether or not the episode's outcome
    # was observed. Widening applies only to open episodes that are not already
    # unresolved (patient-level) or credited, and only for restrictive/unknown states.
    integrity, units = {}, 0
    if n_unknown:
        v, u = _release(n_unknown)
        integrity["unknown_tokens"] = v                # allowance: cannot be mapped to episodes
        units += u
    widen_eps = set()
    for cat in ("stale", "contradictory", "no-evidence", "missing"):
        found = state.get(cat, set())
        if not found:
            continue
        integrity[f"consent_{cat.replace('-', '_')}_episodes_detected"] = _release(len(found))[0]
        if cat == "missing":
            disclosed = {ep for ep in found if run.observed_met[ep]}
            integrity["consent_missing_disclosed_episodes"] = _release(len(disclosed))[0]
        else:
            widen_eps |= {ep for ep in found if ep in open_ids and ep not in pl and ep not in credited}
    if widen_eps:
        v, u = _release(len(widen_eps))
        integrity["integrity_widened_episodes"] = v    # exact, disjoint from other strata
        units += u
    if integrity:
        resp["integrity"] = integrity
        resp["integrity_widening_units"] = units
    run.broker_response = resp
    run.holder_responses = holder_params
    return resp


def _holder_parameters(holder, out):
    return {"resourceType": "Parameters", "id": f"broker-response-{holder}",
            "parameter": [{"name": "source", "valueReference":
                           {"reference": f"Organization/{holder}"}},
                          {"name": "policy-set", "valueUri":
                           f"{C.POLICY_SET_URI}|{POLICY_VERSION}"}] +
            [{"name": "withheld-qualifying-episode", "part": [
                {"name": "token", "valueString": t},
                *[{"name": "basis", "valueCode": b} for b in bases]]} for t, bases in out]}


def estimates(run: Run, s_range=(0.7, 1.3)):
    N = run.N
    obs = sum(run.observed_met.values())
    out = {"N": N, "observed_met": obs, "tier0": obs / N}
    br = run.broker_response
    if not br:
        return out
    n_pl, n_pl_open = br["n_patient_level"], br["n_patient_level_open"]
    out["tier1_bounds"] = (obs / N, (obs + n_pl - br["n_patient_level_observed_met"]) / N)
    if br["K_released"] is None:
        k_lo, k_hi = br.get("K_release_bounds", (1, SMALL_CELL - 1))
    else:
        k_lo = k_hi = br["K_released"]
    out["K"] = br["K_released"]
    # Conservative widening for integrity flags (v1.1.0), capped at the open episodes.
    n_open = N - obs
    extra = br.get("integrity_widening_units", 0)
    hi_count = min(obs + k_hi + n_pl_open + extra, obs + n_open)
    out["tier2_bounds"] = ((obs + k_lo) / N, hi_count / N)
    if br.get("integrity"):
        out["c_patient"] = 1 - n_pl / N
        out["integrity_flags"] = dict(br["integrity"])
        out["integrity_widening_units"] = extra
        out["tier2_point_withheld"] = "integrity flag raised: identification assumptions violated"
        return out
    if br["include_patient_level_in_K"]:
        out["tier2_point"] = (obs + k_lo) / N if k_lo == k_hi else None
        out["c_patient"] = 1 - n_pl / N
        return out
    # Interval under an assumed outcome ratio s for the patient-level group.
    # If K is suppressed, no single point estimate is releasable. Vary BOTH
    # K within its released range and s within the prespecified sensitivity range.
    n_np = N - n_pl
    def p_of(s, k):
        r_np = ((obs - br["n_patient_level_observed_met"] + k) / n_np
                if n_np else float("nan"))
        return (n_np * r_np + n_pl * min(1.0, s * r_np)) / N
    if k_lo == k_hi:
        out["tier2_s1"] = p_of(1.0, k_lo)
    lo_b, hi_b = out["tier2_bounds"]
    out["tier2_s_interval"] = (max(lo_b, p_of(s_range[0], k_lo)),
                              min(hi_b, p_of(s_range[1], k_hi)))
    out["c_patient"] = 1 - n_pl / N
    return out


def truth(world: World):
    """Oracle: the measure logic applied to every record at every source, ignoring
    policy. `p_reachable` restricts to exchange-connected sources. (Generator-level
    flags are not used: with readmissions, a visit generated for one episode can
    legitimately fall in another episode's window.)"""
    by_pid = {}
    for h, rs in world.stores.items():
        for r in rs:
            if r["resourceType"] == "Encounter" and r["class"]["code"] == "AMB":
                by_pid.setdefault(r["subject"]["reference"].split("/")[1], []).append((h, r))
    eps = denominator(world)
    met = reach = 0
    per_episode = {}
    for e in eps:
        hits = {h for h, r in by_pid.get(e["patient"], []) if is_qualifying(r, e["discharge"])}
        m, rc = bool(hits), bool(hits & set(CONNECTED_HOLDERS))
        met += m
        reach += rc
        per_episode[e["episode"]] = m
    N = len(eps)
    return {"N": N, "p_true": met / N, "met": met, "technical_only_met": met - reach,
            "p_reachable": reach / N, "per_episode": per_episode}

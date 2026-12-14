"""End-to-end tests (v1.1.0) of the safeguards IMPLEMENTED in the executable FHIR
pipeline, as opposed to those simulated in pgo/robust.py. Each test runs the full
chain: FHIR resources -> PDP/PEP (with AuditEvents) -> broker -> estimates ->
MeasureReport -> structural validation. Deterministic synthetic world."""
import copy

import pytest

from pgo import measure as M
from pgo.cohort import CONNECTED_HOLDERS, build_world
from pgo.report import integrity_structure_definition, measure_report
from pgo.validate import validate_resource


@pytest.fixture(scope="module")
def world():
    return build_world()


def _chain(world, mode="query-time", views=None, stale=None, clear_audit=None, tamper=None, **kw):
    servers, _ = M.build_servers(world, mode, stale_consent_holders=stale,
                                 holder_consent_views=views)
    run = M.run_tier0(world, servers)
    if clear_audit:
        servers[clear_audit].audit.clear()
    if tamper:
        tamper(servers)
    M.honest_broker(world, run, **kw)
    est = M.estimates(run)
    mr = measure_report(run, est, world, "tier2", mode)
    assert validate_resource(mr) == []
    return est, mr, M.truth(world)["p_reachable"]


def _strata(mr):
    out = {}
    for st in mr["group"][0]["stratifier"][0]["stratum"]:
        den = next((p.get("count") for p in st["population"]
                    if p["code"]["coding"][0]["code"] == "denominator"), None)
        out[st["value"]["coding"][0]["code"]] = den
    return out


def _drop_first_audit(holder, pid):
    def f(servers):
        a = servers[holder].audit
        idx = [i for i, ev in enumerate(a) if ev["entity"][0]["what"]["reference"] == f"Patient/{pid}"]
        del a[idx[0]]
    return f


def _contains(est, truth):
    lo, hi = est["tier2_bounds"]
    return lo <= truth <= hi


def _flags(mr):
    ext = [e for e in mr["group"][0]["extension"] if e["url"].endswith("measure-integrity")]
    if not ext:
        return {}
    out = {}
    for f in ext[0]["extension"]:
        if f["url"] == "flag":
            d = {x["url"]: list(x.values())[1] for x in f["extension"]}
            out[d["type"]] = d
    return out


def test_integrity_structure_definition_is_valid():
    assert validate_resource(integrity_structure_definition()) == []


def test_clean_run_no_flags_complete_report_v100_numbers(world):
    est, mr, truth = _chain(world)
    assert "integrity_flags" not in est and mr["status"] == "complete" and not _flags(mr)
    assert est["K"] == 98 and _contains(est, truth)
    assert abs(est["tier2_s1"] - 0.4985) < 1e-4


def test_stale_linkage_key_detected_widened_reported(world):
    est, mr, truth = _chain(world, holder_keys={"org-p2": b"stale-key"})
    assert est["integrity_flags"]["unknown_tokens"] == 92
    assert est["K"] < 98 and _contains(est, truth)
    assert "tier2_s1" not in est and mr["status"] == "error"
    assert _flags(mr)["unknown-tokens"]["action"] == "widened"
    # an unmappable allowance is never a stratum count; the negative stratum is unknown
    assert _strata(mr)["no-qualifying-evidence"] is None
    assert 0.0 <= est["tier2_bounds"][0] <= est["tier2_bounds"][1] <= 1.0


def test_stale_linkage_key_without_check_gives_invalid_bounds(world):
    est, mr, truth = _chain(world, holder_keys={"org-p2": b"stale-key"}, key_check=False)
    assert "integrity_flags" not in est and not _contains(est, truth)


def test_stale_revocation_detected_and_count_suppressed(world):
    revoked = {pid for pid, vs in world.hie_consents.items() if len(vs) > 1}
    est, mr, truth = _chain(world, stale={h: revoked for h in CONNECTED_HOLDERS})
    flags = est["integrity_flags"]
    assert "consent_stale_episodes_detected" in flags
    assert flags["consent_stale_episodes_detected"] is None   # 1-10: suppressed on release
    assert _flags(mr)["integrity-widened-episodes"]["action"] == "widened"
    assert _contains(est, truth) and mr["status"] == "error"


def test_missing_active_optout_at_holders_is_detected(world):
    """Permissive failure (auditor's scenario): holders lack ACTIVE opt-outs that the
    registry holds, so restricted visits are disclosed. Must be flagged, point withheld."""
    active = {pid for pid, vs in world.hie_consents.items() if vs[-1]["status"] == "active"}
    view = {pid: vs for pid, vs in world.hie_consents.items() if pid not in active}
    est, mr, truth = _chain(world, views={h: view for h in CONNECTED_HOLDERS})
    assert est["observed_met"] == 598                         # 45 restricted episodes disclosed
    flags = est["integrity_flags"]
    assert flags["consent_missing_episodes_detected"] == 107
    assert flags["consent_missing_disclosed_episodes"] == 45
    assert est["integrity_widening_units"] == 0                # over-disclosure cannot hide events
    assert "tier2_s1" not in est and mr["status"] == "error"
    assert _flags(mr)["consent-missing-episodes-detected"]["action"] == "flag-only"
    assert sum(v for v in _strata(mr).values()) == 1413        # exact strata reconcile


def test_newly_imposed_restriction_missing_at_one_holder(world):
    pid = next(p for p, vs in world.hie_consents.items() if vs[-1]["status"] == "active")
    view = {p: vs for p, vs in world.hie_consents.items() if p != pid}
    est, _, _ = _chain(world, views={"org-cmhc": view})
    assert est["integrity_flags"]["consent_missing_episodes_detected"] is None     # small count, suppressed


def test_contradictory_consent_version_is_detected(world):
    revoked = sorted(pid for pid, vs in world.hie_consents.items() if len(vs) > 1)
    view = copy.deepcopy(world.hie_consents)
    for pid in revoked:
        fake = copy.deepcopy(view[pid][-1])
        fake["meta"]["versionId"] = "3"
        fake["status"] = "active"
        view[pid].append(fake)
    est, mr, _ = _chain(world, views={"org-hosp": view})
    assert "consent_contradictory_episodes_detected" in est["integrity_flags"]
    assert est["integrity_widening_units"] > 0 and mr["status"] == "error"


def test_absent_audit_evidence_is_unknown_not_ok(world):
    est, mr, truth = _chain(world, clear_audit="org-cmhc")
    assert est["integrity_flags"]["consent_no_evidence_episodes_detected"] == 1413
    assert _contains(est, truth) and mr["status"] == "error"


def test_encounter_time_clean_run_raises_no_flag(world):
    est, mr, _ = _chain(world, mode="encounter-time")
    assert "integrity_flags" not in est and mr["status"] == "complete"


# ---- Round-4 regression tests ------------------------------------------------------

def test_combined_failures_never_produce_negative_or_unreconciled_strata(world):
    """Stale Part 2 key + all CMHC audit evidence removed (auditor's case: was -92)."""
    est, mr, truth = _chain(world, clear_audit="org-cmhc", holder_keys={"org-p2": b"stale-key"})
    st = _strata(mr)
    assert all(v is None or v >= 0 for v in st.values())
    assert st["no-qualifying-evidence"] is None                # unknown, not clamped
    exact = [v for v in st.values() if v is not None]
    assert sum(exact) <= 1413
    assert _contains(est, truth) and est["tier2_bounds"][1] <= 1.0


def test_missing_evidence_for_one_of_a_patients_repeated_queries_is_detected(world):
    from collections import Counter
    eps = M.denominator(world)
    pid = next(p for p, n in Counter(e["patient"] for e in eps).items() if n > 1)
    est, mr, _ = _chain(world, tamper=_drop_first_audit("org-hosp", pid))
    assert "consent_no_evidence_episodes_detected" in est["integrity_flags"]
    assert "tier2_s1" not in est and mr["status"] == "error"


def test_missing_evidence_for_an_observed_episode_is_detected_without_widening(world):
    """Detection is separate from widening: an observed outcome needs no extra
    uncertainty, but its missing authorization evidence is still a finding."""
    from collections import Counter
    servers, _ = M.build_servers(world, "query-time")
    run = M.run_tier0(world, servers)
    eps = M.denominator(world)
    n = Counter(e["patient"] for e in eps)
    pid = next(e["patient"] for e in eps if run.observed_met[e["episode"]] and n[e["patient"]] == 1)
    est, mr, _ = _chain(world, tamper=_drop_first_audit("org-hosp", pid))
    assert "consent_no_evidence_episodes_detected" in est["integrity_flags"]
    assert "integrity_widened_episodes" not in est["integrity_flags"]
    assert "tier2_s1" not in est and mr["status"] == "error"

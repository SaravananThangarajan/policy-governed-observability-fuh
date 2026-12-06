"""Tests: PDP rules, measure invariants, closed forms, and agreement between the
FHIR pipeline and the vectorized Monte Carlo model."""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pgo import codes as C                        # noqa: E402
from pgo import measure as M                      # noqa: E402
from pgo import sim                               # noqa: E402
from pgo.oracle import semantic_truth              # noqa: E402
from pgo.cohort import WorldConfig, build_world, organization_resources   # noqa: E402
from pgo.pdp import PolicySetJ, Request, evaluate  # noqa: E402
from pgo.report import measure_report, structure_definitions   # noqa: E402
from pgo.validate import validate_resource          # noqa: E402

TRUST = {"org-meas": "pay", "org-hie": "other"}
T = "2027-02-15T09:00:00+00:00"


def enc(day="2026-05-10", labels=()):
    return {"resourceType": "Encounter", "period": {"start": day},
            "subject": {"reference": "Patient/p1"},
            "meta": {"security": [dict(l) for l in labels]}}


def R(org="org-meas", purpose=C.PURPOSE_QUALITY):
    return Request("p1", "a", org, purpose, "Encounter", T)


def optout(start, status="active", end=None, v=1):
    c = {"id": "optout-p1", "meta": {"versionId": str(v)}, "status": status,
         "provision": {"type": "deny", "period": {"start": start}}}
    if end:
        c["provision"]["period"]["end"] = end
    return c


# ---------------------------------------------------------------- PDP rules
def test_untrusted_requester_denied():
    d = evaluate(R(org="org-unknown"), enc(), None, None, PolicySetJ(TRUST))
    assert not d.permit and d.rule == "J1-untrusted-requester"


def test_plain_record_permitted_for_quality():
    assert evaluate(R(), enc(), None, None, PolicySetJ(TRUST)).permit


def test_non_tpo_purpose_denied():
    d = evaluate(R(purpose="HMARKT"), enc(), None, None, PolicySetJ(TRUST))
    assert not d.permit and d.rule == "J5-purpose-not-permitted"


def test_request_actor_scope_subject_and_time_fail_closed():
    J = PolicySetJ(TRUST, trusted_actors={"org-meas": {"approved-actor"}})
    assert evaluate(R(), enc(), None, None, J).rule == "J1-untrusted-actor"
    good = Request("p1", "approved-actor", "org-meas", C.PURPOSE_QUALITY, "Encounter", T)
    assert evaluate(good, enc(), None, None, J).permit
    bad_scope = Request("p1", "approved-actor", "org-meas", C.PURPOSE_QUALITY,
                        "Observation", T)
    assert evaluate(bad_scope, enc(), None, None, J).rule == "J1-scope-mismatch"
    wrong_patient = dict(enc(), subject={"reference": "Patient/p2"})
    assert evaluate(good, wrong_patient, None, None, J).rule == "J1-subject-mismatch"
    bad_time = Request("p1", "approved-actor", "org-meas", C.PURPOSE_QUALITY,
                       "Encounter", "not-a-date")
    assert evaluate(bad_time, enc(), None, None, J).rule == "J0-invalid-evaluation-time"


def test_unsupported_restricted_label_fails_closed():
    d = evaluate(R(), enc(labels=[C.LABEL_RESTRICTED]), None, None, PolicySetJ(TRUST))
    assert not d.permit and d.rule == "J0-unresolved-restriction-label"


def test_optout_query_vs_encounter_time():
    cst = [optout("2026-06-01")]            # opt-out after a May visit
    assert not evaluate(R(), enc(), cst, None, PolicySetJ(TRUST, "query-time")).permit
    assert evaluate(R(), enc(), cst, None, PolicySetJ(TRUST, "encounter-time")).permit


def test_revoked_optout_versions():
    cst = [optout("2026-01-01"), optout("2026-01-01", "inactive", "2027-01-20", v=2)]
    q = evaluate(R(), enc(), cst, None, PolicySetJ(TRUST, "query-time"))
    e = evaluate(R(), enc(), cst, None, PolicySetJ(TRUST, "encounter-time"))
    assert q.permit                                   # revoked before query time
    assert not e.permit and e.consent_ref == "Consent/optout-p1/_history/1"


def test_part2_requires_covering_consent_r4_semantics():
    rec = enc(labels=[C.LABEL_RESTRICTED, C.LABEL_PART2])
    J = PolicySetJ(TRUST)
    assert not evaluate(R(), rec, None, None, J).permit
    nested = {"id": "p2", "status": "active", "patient": {"reference": "Patient/p1"},
              "provision": {"type": "deny", "provision": [
        {"type": "permit", "purpose": [{"code": c}]} for c in ("TREAT", "HPAYMT", "HOPERAT")]}}
    assert evaluate(R(), rec, None, nested, J).permit            # HQUALIMP under HOPERAT
    # One provision listing several purposes means ALL must apply (FHIR R4):
    # a single-purpose request cannot satisfy it.
    conj = {"id": "p2", "status": "active", "patient": {"reference": "Patient/p1"},
            "provision": {"type": "deny", "provision": [
        {"type": "permit", "purpose": [{"code": "TREAT"}, {"code": "HOPERAT"}]}]}}
    assert not evaluate(R(), rec, None, conj, J).permit
    treat_only = {"id": "p2", "status": "active", "patient": {"reference": "Patient/p1"},
                  "provision": {"type": "deny", "provision": [
        {"type": "permit", "purpose": [{"code": "TREAT"}]}]}}
    assert not evaluate(R(), rec, None, treat_only, J).permit
    inactive = dict(nested, status="inactive")
    assert not evaluate(R(), rec, None, inactive, J).permit


def test_part2_patient_and_effective_period_enforced():
    rec = enc(labels=[C.LABEL_RESTRICTED, C.LABEL_PART2])
    allowed = {"id": "p2", "status": "active", "patient": {"reference": "Patient/p1"},
               "provision": {"type": "permit", "purpose": [{"code": "HOPERAT"}],
                             "period": {"start": "2026-01-01", "end": "2026-12-31"}}}
    J = PolicySetJ(TRUST)
    assert not evaluate(R(), rec, None, allowed, J).permit # 2027 query after expiry
    encounter_J = PolicySetJ(TRUST, "encounter-time")
    assert evaluate(R(), rec, None, allowed, encounter_J).permit
    wrong = dict(allowed, patient={"reference": "Patient/another"})
    assert not evaluate(R(), rec, None, wrong, encounter_J).permit


def test_indeterminate_consent_history_fails_closed():
    bad = [optout("2026-01-01", v=2), optout("2026-01-01", v=1)]   # out of order
    d = evaluate(R(), enc(), bad, None, PolicySetJ(TRUST))
    assert not d.permit and d.rule == "J0-consent-state-indeterminate"


def test_selfpay_restriction_only_against_health_plan():
    rec = enc(labels=[C.LABEL_RESTRICTED, C.LABEL_SELFPAY])
    assert not evaluate(R(), rec, None, None, PolicySetJ(TRUST)).permit
    trust = dict(TRUST, **{"org-prov": "prov"})
    assert evaluate(R(org="org-prov", purpose="TREAT"), rec, None, None,
                    PolicySetJ(trust)).permit


# ------------------------------------------------------- measure invariants
@pytest.fixture(scope="module")
def runs():
    w = build_world(WorldConfig(n_episodes=800, seed=7))
    out = {}
    for incl in (False, True):
        servers, _ = M.build_servers(w, "query-time")
        r = M.run_tier0(w, servers)
        M.honest_broker(w, r, include_patient_level_in_K=incl)
        out[incl] = (r, M.estimates(r))
    return w, out


def test_qualifying_logic():
    base = {"class": {"code": "AMB"}, "type": [C.cc(C.CPT, "90834")],
            "reasonCode": [C.cc(C.ICD10CM, "F32.2")], "period": {"start": "2026-03-11"}}
    d = date(2026, 3, 1)
    assert M.is_qualifying(base, d)
    assert not M.is_qualifying(dict(base, period={"start": "2026-03-01"}), d)   # same day
    assert not M.is_qualifying(dict(base, period={"start": "2026-04-01"}), d)   # day 31
    assert not M.is_qualifying(dict(base, reasonCode=[C.cc(C.ICD10CM, "J06.9")]), d)


def test_observed_is_subset_of_truth(runs):
    w, out = runs
    r, _ = out[False]
    truth = M.truth(w)["per_episode"]
    assert all(truth[e] for e, v in r.observed_met.items() if v)


@pytest.mark.parametrize("seed", [1, 7, 19, 42, 1000])
def test_generator_ledger_oracle_agrees_without_sharing_qualifier(seed):
    w = build_world(WorldConfig(seed=seed, n_episodes=200))
    a, b = semantic_truth(w), M.truth(w)
    assert a["N"] == b["N"]
    assert a["met"] == b["met"]
    assert a["met_reachable"] == round(b["p_reachable"] * b["N"])
    assert a["per_episode"] == b["per_episode"]


def test_independent_oracle_detects_corrupted_fhir_measure_evidence():
    w = build_world(WorldConfig(n_episodes=60, seed=43, p_followup=1,
                                optout_share=0, optout_revoked_n=0,
                                readmit_patient_share=0, second_visit_prob=0,
                                late_visit_prob=0))
    before = semantic_truth(w)
    assert before["met"] == 60
    first = next(r for s in w.stores.values() for r in s
                 if r["resourceType"] == "Encounter" and r["class"]["code"] == "AMB"
                 and r["type"][0]["coding"][0]["code"] in C.MH_VISIT_CPT
                 and r["reasonCode"][0]["coding"][0]["code"] in C.MENTAL_ILLNESS_DX)
    first["type"][0]["coding"][0]["code"] = "corrupted-not-a-visit"
    assert semantic_truth(w)["met"] == 60  # independently generated event truth
    assert M.truth(w)["met"] == 59          # FHIR computation now detects a gap


def test_permitted_alternate_source_restores_ascertainment():
    """A denied visit is not necessarily an unobserved outcome if another
    connected and authorized holder has a qualifying visit for that episode.
    """
    w = build_world(WorldConfig(n_episodes=600, seed=19, second_visit_prob=0.9))
    servers, _ = M.build_servers(w, "query-time")
    r = M.run_tier0(w, servers)
    recovered = 0
    for e in M.denominator(w):
        request = Request(e["patient"], M.MEASURER_ACTOR, "org-meas",
                          C.PURPOSE_QUALITY, "Encounter", w.cfg.query_time)
        decisions = []
        for srv in servers.values():
            for rec in srv.local_encounters(e["patient"]):
                if M.is_qualifying(rec, e["discharge"]):
                    decisions.append(srv.decide(request, rec).permit)
        if True in decisions and False in decisions:
            recovered += 1
            assert r.observed_met[e["episode"]]
    assert recovered > 0


def test_full_inclusion_recovers_reachable_truth_exactly(runs):
    """With all policy-withheld events counted, Tier 2 equals the true rate at
    exchange-connected sources: the residual gap is purely technical."""
    w, out = runs
    r, est = out[True]
    tr = M.truth(w)
    if r.broker_response["K_released"] is not None:
        assert est["tier2_point"] == pytest.approx(tr["p_reachable"], abs=1e-12)


def test_tier2_bounds_contain_reachable_truth(runs):
    w, out = runs
    _, est = out[False]
    tr = M.truth(w)
    lo, hi = est["tier2_bounds"]
    assert lo <= tr["p_reachable"] <= hi


def test_strata_partition_denominator(runs):
    w, out = runs
    r, est = out[False]
    mr = measure_report(r, est, w, "tier2", "query-time")
    strata = mr["group"][0]["stratifier"][0]["stratum"]
    total = sum(next(p["count"] for p in s["population"]
                     if p["code"]["coding"][0]["code"] == "denominator") for s in strata)
    assert total == est["N"]
    # FHIR stratum numerators cannot add successes missing from the reported
    # numerator; broker-only evidence belongs in an ascertainment count.
    stratified_num = sum(p["count"] for s in strata for p in s["population"]
                         if p["code"]["coding"][0]["code"] == "numerator")
    assert stratified_num == est["observed_met"]
    broker_only = next(s for s in strata if s["value"]["coding"][0]["code"] ==
                       "policy-withheld-met")
    assert all(p["code"]["coding"][0]["code"] != "numerator"
               for p in broker_only["population"])
    assert not validate_resource(mr)


def test_broker_deduplicates_across_holders():
    """An episode withheld at two holders must count once in K."""
    w = build_world(WorldConfig(n_episodes=1000, seed=11, second_visit_prob=0.9,
                                selfpay_restriction_share=0.5))
    servers, _ = M.build_servers(w, "query-time")
    r = M.run_tier0(w, servers)
    br = M.honest_broker(w, r)
    toks = []
    for h in r.holder_responses:
        for p in h["parameter"]:
            if p["name"] != "withheld-qualifying-episode":
                continue
            bases = {x["valueCode"] for x in p["part"] if x["name"] == "basis"}
            if "J2-hie-opt-out" not in bases:          # default K excludes opt-outs
                toks.append(next(x["valueString"] for x in p["part"] if x["name"] == "token"))
    assert len(toks) > len(set(toks))                 # same episode reported by >1 holder
    assert br["K"] == len(set(toks)) == len(r.broker_internal["episodes_in_K"])


def test_small_cell_suppression():
    assert M._suppress(0) == 0 and M._suppress(5) is None and M._suppress(11) == 11


def test_complementary_suppression_prevents_subtraction():
    # If K=25 were published alongside one published basis of 20, the
    # difference would disclose the hidden basis count of five.
    k, (lo, hi) = M._privacy_release_counts({"J3": 20, "J4": 5})
    assert k is None and (lo, hi) == (21, 30)
    k0, bound = M._privacy_release_counts({"J3": 80, "J4": 18})
    assert k0 == 98 and bound == (98, 98)


def test_suppressed_broker_count_has_no_public_point_estimate():
    # Public-facing response cannot reveal the exact K via a parallel "K" key
    # or via a nominal s=1 point computed using one end of a released interval.
    simulated_release = {"K": None, "K_released": None,
                         "K_release_bounds": (21, 30),
                         "n_patient_level": 8,
                         "n_patient_level_observed_met": 0,
                         "n_patient_level_open": 8,
                         "include_patient_level_in_K": False}
    r = M.Run(N=100, observed_met={str(i): i < 40 for i in range(100)},
              servers={}, broker_response=simulated_release)
    out = M.estimates(r)
    assert out["K"] is None and "tier2_s1" not in out
    assert out["tier2_s_interval"][0] < out["tier2_s_interval"][1]


def test_end_to_end_broker_suppression_never_releases_raw_K():
    w = build_world(WorldConfig(n_episodes=150, seed=18, optout_share=0,
                                optout_revoked_n=0))
    servers, _ = M.build_servers(w)
    r = M.run_tier0(w, servers)
    release = M.honest_broker(w, r)
    assert 0 < r.broker_internal["K"] < 21
    assert release["K"] is None and release["K_released"] is None
    assert all(v is None for v in release["by_basis"].values())
    assert "_K_internal" not in release and "_episodes_in_K_internal" not in release
    assert "tier2_s1" not in M.estimates(r)


def test_no_policy_or_technical_gap_means_no_paired_error():
    out = sim.simulate(120, 200, p=0.55, s=1, pi=0,
                       weights=(0.5, 0.5), withhold=(0, 0),
                       connected=(True, True), rng=np.random.default_rng(17))
    est = sim.estimators(out, 120)
    assert np.array_equal(est["tier0"], est["truth"])
    assert np.array_equal(sim.band(est["tier0"]), sim.band(est["truth"]))


def test_broker_unknown_denial_fails_closed():
    assert M._reporting_basis({"J3-part2-no-covering-consent"}) == \
        "J3-part2-no-covering-consent"
    with pytest.raises(ValueError, match="unresolved PDP rules"):
        M._reporting_basis({"J0-consent-state-indeterminate", "J3-part2-no-covering-consent"})


def test_structure_definitions_valid():
    for sd in structure_definitions():
        assert not validate_resource(sd)
    obs, _ = structure_definitions()
    nested = next(e for e in obs["differential"]["element"]
                  if e["id"] == "Extension.extension:withheldByBasis.extension")
    assert nested["slicing"]["discriminator"][0] == {"type": "value", "path": "url"}
    for o in organization_resources():
        assert not validate_resource(o)


# ------------------------------------------------------------ closed forms
@pytest.mark.parametrize("c,s", [(0.7, 1.0), (0.5, 0.7), (0.9, 1.3)])
def test_regime_closed_forms(c, s):
    p = 0.55
    pi_ = p / (c + (1 - c) * s)
    pr = s * pi_
    dA = pi_ / p - 1
    dB = c * pi_ / p - 1
    assert dA == pytest.approx((1 - c) * (1 - s) / (c + (1 - c) * s))
    assert dB == pytest.approx(-(1 - c) * s / (c + (1 - c) * s))
    assert p - c * pi_ == pytest.approx((1 - c) * pr)        # Regime B shortfall


# ------------------------------------- FHIR pipeline vs vectorized model
def test_pipeline_matches_vectorized_model():
    vals = {"tier0": [], "K": [], "pl": [], "met": []}
    seeds = range(30)
    for sd in seeds:
        w = build_world(WorldConfig(seed=1000 + sd))
        servers, _ = M.build_servers(w, "query-time")
        r = M.run_tier0(w, servers)
        M.honest_broker(w, r)
        e = M.estimates(r)
        vals["tier0"].append(e["tier0"])
        vals["K"].append(r.broker_response["K"] / r.N)
        vals["pl"].append(r.broker_response["n_patient_level"] / r.N)
        vals["met"].append(M.truth(w)["p_true"])
    pi = float(np.mean(vals["pl"]))
    out = sim.simulate(1413, 4000, p=0.55, s=0.9, pi=pi, rng=np.random.default_rng(1))
    est = sim.estimators(out, 1413)
    assert np.mean(vals["tier0"]) == pytest.approx(est["tier0"].mean(), abs=0.006)
    assert np.mean(vals["K"]) == pytest.approx((out["K"] / 1413).mean(), abs=0.004)


def test_expected_flip_zone_thresholds():
    pi, s = .08, .9
    factor = (1-pi)/(1-pi+pi*s)
    assert factor == pytest.approx(0.9274193548387097)
    assert .4 / factor == pytest.approx(.43130434782608695)
    assert .6 / factor == pytest.approx(.6469565217391304)


def test_no_optout_no_withholding_has_zero_category_flip():
    out = sim.simulate(1413, 250, p=.63, s=.9, pi=0, weights=(.5,.5),
                       withhold=(0.,0.), connected=(True,True),
                       rng=np.random.default_rng(20261204))
    e=sim.estimators(out,1413)
    assert np.array_equal(sim.band(e["tier0"]),sim.band(e["truth"]))
    assert np.array_equal(sim.band(e["tier2_s1"]),sim.band(e["truth"]))

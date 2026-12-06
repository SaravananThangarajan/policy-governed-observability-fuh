"""FHIR MeasureReport output and the two extension StructureDefinitions.

Design choice: the standard group population counts (initial-population,
denominator, numerator, measureScore) are left exactly as the measure
specification computes them from available data. Policy-governed observability is
carried (a) as a stratifier on ascertainment status, which is standard
MeasureReport structure, and (b) in two complex extensions. Nothing repurposes the
formal denominator-exclusion population.
"""
from __future__ import annotations

from . import codes as C
from .pdp import POLICY_VERSION


def _pop(code, count):
    p = {"code": C.cc(C.MEASURE_POPULATION, code)}
    if count is not None:
        p["count"] = count
    return p


def _dec(x, nd=4):
    return round(float(x), nd)


def measure_report(run, est, world, tier: str, mode: str):
    N, obs = est["N"], est["observed_met"]
    mr = {
        "resourceType": "MeasureReport",
        "id": f"fuh-ad-30-{tier}-{mode}",
        "status": "complete",
        "type": "summary",
        "measure": C.MEASURE_URL,
        "date": world.cfg.query_time,
        "reporter": {"reference": "Organization/org-meas"},
        "period": {"start": world.cfg.period_start.isoformat(), "end": "2026-12-31"},
        "group": [{
            "population": [_pop("initial-population", N), _pop("denominator", N),
                           _pop("numerator", obs)],
            "measureScore": {"value": _dec(obs / N)},
        }],
    }
    if tier == "tier0":
        return mr

    br = run.broker_response
    K = br["K_released"]
    n_pl = br["n_patient_level"]
    n_pl_open = br["n_patient_level_open"]
    rest = None if K is None else N - obs - K - n_pl_open

    def stratum(code, display, den, num):
        pops = [_pop("denominator", den)]
        if num is not None:
            pops.append(_pop("numerator", num))
        s = {"value": C.cc(C.ASCERTAINMENT, code, display), "population": pops}
        if den and num is not None:
            s["measureScore"] = {"value": _dec(num / den)}
        return s

    mr["group"][0]["stratifier"] = [{
        "code": [C.cc(C.ASCERTAINMENT, "ascertainment-status", "Outcome ascertainment status")],
        "stratum": [
            stratum("observed-met", "Numerator event observed by the measure engine", obs, obs),
            stratum("policy-withheld-met",
                    "Qualifying event reported only to the honest broker; NOT an official "
                    "observed numerator event", K, None),
            stratum("policy-restricted-unascertained",
                    "Episode under patient-level restriction; outcome not ascertained",
                    n_pl_open, None),
            stratum("no-qualifying-evidence",
                    "No qualifying event observed or withheld at any connected source",
                    rest, 0 if rest is not None else None),
        ],
    }]

    obs_ext = [
        {"url": "policySet", "valueUri": f"{C.POLICY_SET_URI}|{POLICY_VERSION}"},
        {"url": "evaluationMode", "valueCode": mode},
        {"url": "consentStateAsOf", "valueDateTime": world.cfg.query_time},
        {"url": "patientLevelObservability", "valueDecimal": _dec(est["c_patient"])},
        {"url": "patientLevelRestrictedEpisodes", "valueInteger": n_pl},
    ]
    if K is None:
        obs_ext.append({"url": "withheldQualifyingSuppressed", "valueBoolean": True})
    else:
        obs_ext.append({"url": "withheldQualifyingEvents", "valueInteger": K})
    for basis, v in br["by_basis"].items():
        part = [{"url": "basis", "valueCode": basis}]
        part.append({"url": "count", "valueInteger": v} if v is not None else
                    {"url": "suppressed", "valueBoolean": True})
        obs_ext.append({"url": "withheldByBasis", "extension": part})
    obs_ext += [
        {"url": "includesPatientLevelInWithheld",
         "valueBoolean": br["include_patient_level_in_K"]},
        {"url": "broker", "valueReference": {"reference": "Organization/org-hie"}},
        {"url": "scopeNote", "valueString": (
            "Covers policy-governed restriction at exchange-connected sources only. "
            "Events at non-participating sources (technical unavailability) are not "
            "represented and remain a separate, unquantified gap.")},
    ]
    adj = [{"url": "lower", "valueDecimal": _dec(est["tier2_bounds"][0])},
           {"url": "upper", "valueDecimal": _dec(est["tier2_bounds"][1])}]
    if "tier2_s1" in est:
        adj.append({"url": "assumedEqualOutcomes", "valueDecimal": _dec(est["tier2_s1"])})
    if "tier2_s_interval" in est:
        adj += [{"url": "sensitivityLower", "valueDecimal": _dec(est["tier2_s_interval"][0])},
                {"url": "sensitivityUpper", "valueDecimal": _dec(est["tier2_s_interval"][1])},
                {"url": "assumption", "valueString":
                 "Outcome ratio s for patient-level restricted episodes, "
                 "sensitivity interval over s in [0.7, 1.3], and the released "
                 "broker K range when exact counts are suppressed."}]
    elif est.get("tier2_point") is not None:
        adj.append({"url": "assumedEqualOutcomes", "valueDecimal": _dec(est["tier2_point"])})
    mr["group"][0]["extension"] = [
        {"url": C.EXT_OBSERVABILITY, "extension": obs_ext},
        {"url": C.EXT_ADJUSTED, "extension": adj},
    ]
    return mr


# --------------------------------------------------------------------------- #
# StructureDefinitions for the two complex extensions                          #
# --------------------------------------------------------------------------- #
def _sub(parent, name, types, short, mn=0, mx="1", nested=None):
    base = f"Extension.extension:{name}"
    els = [
        {"id": base, "path": "Extension.extension", "sliceName": name, "short": short,
         "min": mn, "max": mx},
        {"id": f"{base}.url", "path": "Extension.extension.url", "fixedUri": name},
    ]
    if nested:
        els.append({"id": f"{base}.extension", "path": "Extension.extension.extension",
                    "slicing": {"discriminator": [{"type": "value", "path": "url"}],
                                "rules": "open"}})
        for sub, typ in nested:
            sb = f"{base}.extension:{sub}"
            els += [{"id": sb, "path": "Extension.extension.extension", "sliceName": sub,
                     "min": 1 if sub == "basis" else 0, "max": "1"},
                    {"id": f"{sb}.url", "path": "Extension.extension.extension.url",
                     "fixedUri": sub},
                    {"id": f"{sb}.value[x]", "path": "Extension.extension.extension.value[x]",
                     "type": [{"code": typ}]}]
        els.append({"id": f"{base}.value[x]", "path": "Extension.extension.value[x]",
                    "max": "0"})
    else:
        els.append({"id": f"{base}.value[x]", "path": "Extension.extension.value[x]",
                    "type": [{"code": t} for t in types]})
    return els


def _sd(url, sid, name, title, desc, subs):
    els = [{"id": "Extension", "path": "Extension", "short": title, "definition": desc},
           {"id": "Extension.extension", "path": "Extension.extension",
            "slicing": {"discriminator": [{"type": "value", "path": "url"}],
                        "rules": "open"}}]
    for s in subs:
        els += _sub(None, *s)
    els += [{"id": "Extension.url", "path": "Extension.url", "fixedUri": url},
            {"id": "Extension.value[x]", "path": "Extension.value[x]", "max": "0"}]
    return {
        "resourceType": "StructureDefinition", "id": sid, "url": url, "version": "0.1.0",
        "name": name, "title": title, "status": "draft", "experimental": True,
        "description": desc, "fhirVersion": "4.0.1", "kind": "complex-type",
        "abstract": False,
        "context": [{"type": "element", "expression": "MeasureReport.group"}],
        "type": "Extension",
        "baseDefinition": "http://hl7.org/fhir/StructureDefinition/Extension",
        "derivation": "constraint",
        "differential": {"element": els},
    }


def structure_definitions():
    obs = _sd(C.EXT_OBSERVABILITY, "policy-governed-observability",
              "PolicyGovernedObservability", "Policy-governed observability",
              "Documents how consent, authorization and data-segmentation policy affected "
              "outcome ascertainment for this measure group: the policy set and consent "
              "state used, patient-level observability, and aggregate counts of qualifying "
              "events withheld by policy (released by an honest broker with small-cell "
              "suppression).",
              [("policySet", ["uri"], "Versioned rule set J applied (canonical|version)", 1),
               ("evaluationMode", ["code"], "query-time | encounter-time", 1),
               ("consentStateAsOf", ["dateTime"], "Instant of the consent snapshot", 1),
               ("patientLevelObservability", ["decimal"],
                "c: share of denominator episodes not under patient-level restriction", 1),
               ("patientLevelRestrictedEpisodes", ["integer"], "Count of such episodes", 1),
               ("withheldQualifyingEvents", ["integer"],
                "K: episodes with a qualifying event withheld by record-level policy"),
               ("withheldQualifyingSuppressed", ["boolean"],
                "True when K or a component was suppressed to prevent deduction"),
               ("withheldByBasis", [], "K by decisive PDP rule", 0, "*",
                [("basis", "code"), ("count", "integer"), ("suppressed", "boolean")]),
               ("includesPatientLevelInWithheld", ["boolean"],
                "Whether patient-level restricted episodes were evaluated by holders"),
               ("broker", ["Reference"], "Honest broker that released the counts"),
               ("scopeNote", ["string"], "Mechanisms not covered (e.g., technical gaps)")])
    adj = _sd(C.EXT_ADJUSTED, "policy-adjusted-score", "PolicyAdjustedScore",
              "Policy-adjusted score",
              "Bounds on the score at exchange-connected sources had policy not restricted "
              "ascertainment, CONDITIONAL on complete enumeration of connected sources, "
              "correct cross-holder deduplication and truthful holder counts; plus an optional "
              "sensitivity interval under a stated outcome-ratio assumption. Not a bound on "
              "all-source performance. Supplements, never replaces, measureScore.",
              [("lower", ["decimal"], "Lower bound", 1),
               ("upper", ["decimal"], "Upper bound", 1),
               ("assumedEqualOutcomes", ["decimal"], "Point value at s = 1"),
               ("sensitivityLower", ["decimal"], "Lower end over assumed s range"),
               ("sensitivityUpper", ["decimal"], "Upper end over assumed s range"),
               ("assumption", ["string"], "Statement of the assumption")])
    return obs, adj

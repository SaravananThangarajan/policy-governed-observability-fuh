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
from .conformance import measure_url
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
        "measure": measure_url(tier),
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
    integrity = br.get("integrity") or {}
    units = br.get("integrity_widening_units", 0)
    if integrity:
        # The report is produced, but its adjusted figures are affected by a detected
        # integrity failure: status "error" (FHIR R4 MeasureReport.status).
        mr["status"] = "error"
    # Strata are mutually exclusive EXACT counts or unknown (count omitted). The
    # integrity-unresolved stratum holds only the exact, disjoint set of open episodes
    # widened for consent-state findings. Unknown-token allowances cannot be mapped to
    # episodes, so they are never a stratum count; when present, the negative stratum
    # is unknown because some of its episodes may have hidden events.
    widened = integrity.get("integrity_widened_episodes", 0) if integrity else 0
    exact = (K is not None and widened is not None and "unknown_tokens" not in integrity)
    rest = (N - obs - K - n_pl_open - (widened or 0)) if exact else None
    if rest is not None and rest < 0:
        raise ValueError("stratum accounting inconsistent: negative no-qualifying-evidence count")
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
    if integrity and ("integrity_widened_episodes" in integrity):
        # Integrity-related unknowns are never classified as established negatives.
        mr["group"][0]["stratifier"][0]["stratum"].insert(3, stratum(
            "integrity-unresolved",
            "Open episode whose outcome is unresolved because a consent-state integrity "
            "check failed (exact; disjoint from the other strata)",
            widened, None))
    if rest is not None:
        total = obs + (K or 0) + n_pl_open + (widened or 0) + rest
        assert total == N, "strata must reconcile with the denominator"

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
    if integrity:
        widening = {"unknown_tokens", "integrity_widened_episodes"}
        ie = []
        for flag, v in integrity.items():
            part = [{"url": "type", "valueCode": flag.replace("_", "-")},
                    {"url": "action", "valueCode": "widened" if flag in widening else "flag-only"}]
            part.append({"url": "count", "valueInteger": v} if v is not None else
                        {"url": "suppressed", "valueBoolean": True})
            ie.append({"url": "flag", "extension": part})
        ie += [{"url": "wideningUnits", "valueInteger": units},
               {"url": "allowanceNote", "valueString": (
                   "wideningUnits is a conservative upper allowance added to the upper bound "
                   "(unknown tokens cannot be mapped to episodes; suppressed counts widen by "
                   "the maximum of their range). It is not a population count.")},
               {"url": "pointEstimateWithheld", "valueBoolean": True},
               {"url": "note", "valueString": (
                   "Detected after the measurement queries. Detection cannot reverse a "
                   "disclosure that already occurred (flag-only items); it prevents the "
                   "affected outcomes being reported as established negatives. Consent "
                   "checks cover HIE opt-out version identity only.")}]
        mr["group"][0]["extension"].append({"url": C.EXT_INTEGRITY, "extension": ie})
    return mr


def integrity_structure_definition():
    """v1.1.0 third extension: structured integrity flags for a MeasureReport group."""
    return _sd(C.EXT_INTEGRITY, "measure-integrity", "MeasureIntegrity", "Measure integrity flags",
               "Integrity failures detected while ascertaining outcomes (unlinkable broker "
               "tokens; stale, contradictory, absent or missing consent-state evidence at a "
               "holder), the action taken (widened bounds or flag only), small-cell-protected "
               "counts, and whether the point estimate was withheld.",
               [("flag", [], "One detected integrity failure category", 0, "*",
                 [("type", "code"), ("action", "code"), ("count", "integer"), ("suppressed", "boolean")]),
                ("wideningUnits", ["integer"], "Unresolved units added to the upper bound", 1),
                ("allowanceNote", ["string"], "States that wideningUnits is an allowance, not a count"),
                ("pointEstimateWithheld", ["boolean"], "True when any flag is raised", 1),
                ("note", ["string"], "Interpretation note")])


# --------------------------------------------------------------------------- #
# StructureDefinitions for the two complex extensions                          #
# --------------------------------------------------------------------------- #
def _sub(parent, name, types, short, mn=0, mx="1", nested=None):
    base = f"Extension.extension:{name}"
    els = [
        {"id": base, "path": "Extension.extension", "sliceName": name, "short": short,
         "min": mn, "max": mx},
    ]
    if nested:
        els.append({"id": f"{base}.extension", "path": "Extension.extension.extension",
                    "slicing": {"discriminator": [{"type": "value", "path": "url"}],
                                "rules": "open"}})
        for sub, typ in nested:
            sb = f"{base}.extension:{sub}"
            els += [{"id": sb, "path": "Extension.extension.extension", "sliceName": sub,
                     "min": 1 if sub in ("basis", "type") else 0, "max": "1"},
                    {"id": f"{sb}.url", "path": "Extension.extension.extension.url",
                     "fixedUri": sub},
                    {"id": f"{sb}.value[x]", "path": "Extension.extension.extension.value[x]",
                     "type": [{"code": typ}]}]
    # Extension.extension precedes Extension.url in the R4 base definition.
    # Complete all nested descendants before the parent URL and value.
    els.append({"id": f"{base}.url", "path": "Extension.extension.url", "fixedUri": name})
    if nested:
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

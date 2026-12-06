"""Validation of emitted resources.

1. Structural validation against FHIR R4B pydantic models (fhir.resources),
   used as a preliminary approximation for an R4-oriented project. R4B and R4
   are DISTINCT versions; equivalence is not assumed.
2. Checks the model library does not enforce: required-binding codes we rely on,
   and that every local reference resolves.

Separately, scripts/validate_r4_independent.py checks all emitted resources
against independent Rust R4 structural models (fhirkit-rs). Neither check
establishes profile, terminology, or server conformance. The official HL7
validator (validator_cli.jar with hl7.fhir.r4.core) must still be run before
claims of full conformance; it could not be fetched in this environment.
"""
from __future__ import annotations

import copy
import re

from fhir.resources.R4B import get_fhir_model_class

ENUMS = {
    ("Consent", "status"): {"draft", "proposed", "active", "rejected", "inactive",
                            "entered-in-error"},
    ("Encounter", "status"): {"planned", "arrived", "triaged", "in-progress", "onleave",
                              "finished", "cancelled", "entered-in-error", "unknown"},
    ("MeasureReport", "status"): {"complete", "pending", "error"},
    ("MeasureReport", "type"): {"individual", "subject-list", "summary", "data-collection"},
    ("AuditEvent", "action"): {"C", "R", "U", "D", "E"},
    ("AuditEvent", "outcome"): {"0", "4", "8", "12"},
    ("StructureDefinition", "status"): {"draft", "active", "retired", "unknown"},
}


ELEMENT_ID = re.compile(r"^[A-Za-z0-9\-.:\[\]]+$")


def validate_resource(r: dict):
    errs = []
    target = r
    if r["resourceType"] == "StructureDefinition":
        # fhir.resources applies the `id` datatype regex to ElementDefinition.id,
        # but element ids legitimately contain ':' (slices) and '[x]'. Check them
        # against the element-id pattern here and validate the rest structurally.
        target = copy.deepcopy(r)
        for el in target.get("differential", {}).get("element", []):
            eid = el.pop("id", "")
            if not ELEMENT_ID.match(eid) or not eid.startswith("Extension"):
                errs.append(f"StructureDefinition/{r['id']}: bad element id {eid!r}")
    try:
        get_fhir_model_class(r["resourceType"]).parse_obj(target)
    except Exception as e:  # noqa: BLE001
        errs.append(f"{r['resourceType']}/{r.get('id')}: {str(e)[:300]}")
    for (rt, fld), allowed in ENUMS.items():
        if r["resourceType"] == rt and fld in r and r[fld] not in allowed:
            errs.append(f"{rt}/{r.get('id')}: {fld}={r[fld]!r} not in value set")
    if r["resourceType"] == "Consent":
        t = r.get("provision", {}).get("type")
        if t not in (None, "deny", "permit"):
            errs.append(f"Consent/{r['id']}: provision.type={t!r}")
    return errs


def _refs(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "reference" and isinstance(v, str):
                out.append(v)
            else:
                _refs(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _refs(v, out)
    return out


def check_references(resources: list, extra_ids: set = frozenset()):
    have = {f"{r['resourceType']}/{r['id']}" for r in resources} | set(extra_ids)
    missing = set()
    for r in resources:
        for ref in _refs(r, []):
            base = "/".join(ref.split("/")[:2])
            if base not in have:
                missing.add(ref)
    return sorted(missing)

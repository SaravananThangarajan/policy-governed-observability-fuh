"""A data holder's FHIR endpoint: search + Policy Enforcement Point + AuditEvent.

Implements Encounter search by patient and date window. Every candidate resource
passes through the PDP. In "silent" mode (the privacy-preserving default) denied
resources are simply absent from the searchset; the requester cannot distinguish
"withheld" from "does not exist". In "explicit" mode an OperationOutcome reports
how many were withheld, which itself discloses that restricted records exist.
"""
from __future__ import annotations

import base64
import itertools
from datetime import date

from . import codes as C
from .pdp import Request, PolicySetJ, evaluate

_audit_seq = itertools.count(1)


class HolderServer:
    def __init__(self, org_id, resources, hie_consents, p2_consents, J: PolicySetJ,
                 deny_mode="silent"):
        assert deny_mode in ("silent", "explicit")
        self.org = org_id
        self.encounters = {}
        for r in resources:
            if r["resourceType"] == "Encounter":
                pid = r["subject"]["reference"].split("/")[1]
                self.encounters.setdefault(pid, []).append(r)
        self.hie = hie_consents
        self.p2 = p2_consents
        self.J = J
        self.deny_mode = deny_mode
        self.audit = []

    # ---- local (holder-internal) access, no PEP: used only for the holder's own
    # aggregate evaluation in the honest-broker protocol --------------------------
    def local_encounters(self, pid):
        return list(self.encounters.get(pid, []))

    def decide(self, R: Request, resource):
        return evaluate(R, resource, self.hie.get(R.subject), self.p2.get(R.subject), self.J)

    # ---- external search through the PEP --------------------------------------
    def search_encounters(self, R: Request, date_ge: date, date_le: date, cls="AMB"):
        candidates = [e for e in self.encounters.get(R.subject, [])
                      if e["class"]["code"] == cls and
                      date_ge.isoformat() <= e["period"]["start"][:10] <= date_le.isoformat()]
        returned, decisions = [], []
        for e in candidates:
            d = self.decide(R, e)
            decisions.append((e, d))
            if d.permit:
                returned.append(e)
        bundle = {"resourceType": "Bundle", "type": "searchset", "total": len(returned),
                  "entry": [{"fullUrl": f"{C.BASE}/{self.org}/Encounter/{e['id']}",
                             "resource": e, "search": {"mode": "match"}} for e in returned]}
        withheld = len(candidates) - len(returned)
        if self.deny_mode == "explicit" and withheld:
            bundle["entry"].append({"resource": {
                "resourceType": "OperationOutcome",
                "issue": [{"severity": "information", "code": "suppressed",
                           "diagnostics": f"{withheld} resource(s) withheld by policy"}]},
                "search": {"mode": "outcome"}})
        self.audit.append(self._audit_event(R, date_ge, date_le, decisions))
        return bundle

    def _consent_state_entity(self, pid):
        held = self.hie.get(pid) or []
        ctype = C.coding("http://hl7.org/fhir/resource-types", "Consent")
        if held:
            latest = held[-1]
            return {"what": {"reference": f"Consent/{latest['id']}/_history/{latest['meta']['versionId']}"},
                    "type": ctype,
                    "detail": [{"type": "consent-state", "valueString": "latest-held"}]}
        return {"what": {"identifier": {"system": f"{C.BASE}/hie-consent-registry",
                                        "value": f"Patient/{pid}"}},
                "type": ctype,
                "detail": [{"type": "consent-state", "valueString": "none-held"}]}

    def _audit_event(self, R, date_ge, date_le, decisions):
        n = next(_audit_seq)
        entities = [{
            "what": {"reference": f"Patient/{R.subject}"},
            "type": C.coding("http://terminology.hl7.org/CodeSystem/audit-entity-type", "1",
                             "Person"),
        }]
        q = (f"Encounter?patient={R.subject}&class=AMB&date=ge{date_ge.isoformat()}"
             f"&date=le{date_le.isoformat()}")
        entities.append({"type": C.coding("http://terminology.hl7.org/CodeSystem/audit-entity-type",
                                          "2", "System Object"),
                         "query": base64.b64encode(q.encode()).decode(),
                         "description": q})
        consent_refs = set()
        for e, d in decisions:
            ent = {"what": {"reference": f"Encounter/{e['id']}/_history/{e['meta']['versionId']}"},
                   "type": C.coding("http://hl7.org/fhir/resource-types", "Encounter"),
                   "detail": [{"type": "pdp-decision",
                               "valueString": f"{'Permit' if d.permit else 'Deny'}:{d.rule}"},
                              {"type": "policy-set", "valueString": d.policy}]}
            if e.get("meta", {}).get("security"):
                ent["securityLabel"] = e["meta"]["security"]
            entities.append(ent)
            if d.consent_ref:
                consent_refs.add(d.consent_ref)
        for ref in sorted(consent_refs):
            entities.append({"what": {"reference": ref},
                             "type": C.coding("http://hl7.org/fhir/resource-types", "Consent")})
        # v1.1.0: affirmative consent-state evidence for EVERY query, including when
        # the holder holds no HIE consent for the patient. The broker compares this
        # with the registry; a missing reference is never read as "consent applied".
        entities.append(self._consent_state_entity(R.subject))
        any_deny = any(not d.permit for _, d in decisions)
        return {
            "resourceType": "AuditEvent",
            "id": f"audit-{self.org}-{n:06d}",
            "type": C.coding(C.DICOM_DCM, "110112", "Query"),
            "subtype": [C.coding(C.RESTFUL_INTERACTION, "search-type", "search-type")],
            "action": "E",
            "recorded": R.time,
            # 0 = success. A partially withheld result is still a successful query;
            # the per-entity pdp-decision details carry the denials.
            "outcome": "0",
            "outcomeDesc": ("some results withheld by policy" if any_deny else
                            "all matching results returned"),
            "purposeOfEvent": [C.cc(C.V3_ACTREASON, R.purpose)],
            "agent": [{
                "who": {"reference": f"Organization/{R.org}"},
                "altId": R.actor,
                "requestor": True,
                "policy": [decisions[0][1].policy if decisions else
                           f"{C.POLICY_SET_URI}|{self.J.version}"],
            }],
            "source": {"observer": {"reference": f"Organization/{self.org}"},
                       "type": [C.coding(C.AUDIT_SOURCE_TYPE, "4", "Application Server")]},
            "entity": entities,
        }

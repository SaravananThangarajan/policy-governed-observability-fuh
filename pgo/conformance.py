"""Experimental reporting definitions accepted by the Stage 2 synthetic HL7 pilot.
These describe external Python calculations, not executable CQL or official measures.
"""
from __future__ import annotations
import json
from . import codes as C

# Exact pilot payload, returned as fresh objects on each call.
_DEFINITIONS = r'''
[
  {
    "resourceType": "CodeSystem",
    "id": "ascertainment-status",
    "url": "http://example.org/fhir/pgo/CodeSystem/ascertainment-status",
    "version": "0.1.0",
    "name": "PGOAscertainmentStatus",
    "status": "draft",
    "experimental": true,
    "description": "Local synthetic report codes only, not clinical terminology.",
    "caseSensitive": true,
    "content": "complete",
    "count": 6,
    "concept": [
      {
        "code": "ascertainment-status",
        "display": "Outcome ascertainment status",
        "definition": "Code identifying the ascertainment stratifier, not a clinical outcome category."
      },
      {
        "code": "observed-met",
        "display": "Numerator event observed by the measure engine",
        "definition": "An episode with a qualifying event visible to the measure engine."
      },
      {
        "code": "policy-withheld-met",
        "display": "Qualifying event reported only to the honest broker; NOT an official observed numerator event",
        "definition": "An episode with a qualifying event reported only through the broker; not added to the observed numerator."
      },
      {
        "code": "policy-restricted-unascertained",
        "display": "Episode under patient-level restriction; outcome not ascertained",
        "definition": "An episode left open under patient-level restriction."
      },
      {
        "code": "no-qualifying-evidence",
        "display": "No qualifying event observed or withheld at any connected source",
        "definition": "Residual category within the connected-source scope. Count omitted when integrity or suppression prevents exact allocation; not proof of no follow-up at non-connected sources."
      },
      {
        "code": "integrity-unresolved",
        "display": "Open episode whose outcome is unresolved because a consent-state integrity check failed (exact; disjoint from the other strata)",
        "definition": "Exact disjoint subset of open episodes affected by the modeled consent-state integrity check; not an unknown-token allowance."
      }
    ]
  },
  {
    "resourceType": "CodeSystem",
    "id": "restriction-basis",
    "url": "http://example.org/fhir/pgo/CodeSystem/restriction-basis",
    "version": "0.1.0",
    "name": "PGORestrictionBasis",
    "status": "draft",
    "experimental": true,
    "description": "Local illustrative security label; not a legal determination or a standard HL7 label.",
    "caseSensitive": true,
    "content": "complete",
    "count": 1,
    "concept": [
      {
        "code": "hipaa-selfpay-restriction",
        "display": "HIPAA 164.522(a)(1)(vi) restriction to health plan",
        "definition": "Synthetic marker for the modeled restriction on disclosure to a health plan for a fully out-of-pocket paid service. Does not establish legal compliance."
      }
    ]
  },
  {
    "resourceType": "Measure",
    "id": "FUH-AD-30-simplified-tier0",
    "url": "http://example.org/fhir/pgo/Measure/FUH-AD-30-simplified-tier0",
    "version": "0.1.0",
    "name": "PGOSyntheticFUHAD30Tier0",
    "title": "Synthetic simplified FUH-AD 30-day reporting tier0",
    "status": "draft",
    "experimental": true,
    "description": "Descriptive reporting contract for a synthetic research implementation; not an official NCQA/CMS measure or standalone executable quality measure.",
    "disclaimer": "Illustrative value sets and episode-based logic; no clinical, regulatory or production use. The actual calculation is in the accompanying Python reference implementation, not in FHIR CQL.",
    "scoring": {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/measure-scoring",
          "code": "proportion"
        }
      ]
    },
    "group": [
      {
        "description": "Discharge-episode-based observed follow-up proportion.",
        "population": [
          {
            "code": {
              "coding": [
                {
                  "system": "http://terminology.hl7.org/CodeSystem/measure-population",
                  "code": "initial-population"
                }
              ]
            },
            "description": "Index discharges selected by the simplified synthetic denominator function.",
            "criteria": {
              "language": "text/x-python",
              "expression": "pgo.measure.denominator(world)",
              "description": "External Python reference implementation; requires the synthetic world and policy-configured servers. Not executable by a generic FHIR Measure engine."
            }
          },
          {
            "code": {
              "coding": [
                {
                  "system": "http://terminology.hl7.org/CodeSystem/measure-population",
                  "code": "denominator"
                }
              ]
            },
            "description": "Same selected discharge episodes; no formal denominator exclusions in this synthetic experiment.",
            "criteria": {
              "language": "text/x-python",
              "expression": "pgo.measure.denominator(world)",
              "description": "External Python reference implementation; requires the synthetic world and policy-configured servers. Not executable by a generic FHIR Measure engine."
            }
          },
          {
            "code": {
              "coding": [
                {
                  "system": "http://terminology.hl7.org/CodeSystem/measure-population",
                  "code": "numerator"
                }
              ]
            },
            "description": "Qualifying follow-up observed by the measure engine in days 1 through 30 at connected sources under the evaluated policy. Broker counts do not change this numerator.",
            "criteria": {
              "language": "text/x-python",
              "expression": "[episode for episode, met in pgo.measure.run_tier0(world, servers).observed_met.items() if met]",
              "description": "External Python reference implementation; requires the synthetic world and policy-configured servers. Not executable by a generic FHIR Measure engine."
            }
          }
        ]
      }
    ]
  },
  {
    "resourceType": "Measure",
    "id": "FUH-AD-30-simplified-tier2",
    "url": "http://example.org/fhir/pgo/Measure/FUH-AD-30-simplified-tier2",
    "version": "0.1.0",
    "name": "PGOSyntheticFUHAD30Tier2",
    "title": "Synthetic simplified FUH-AD 30-day reporting tier2",
    "status": "draft",
    "experimental": true,
    "description": "Descriptive reporting contract for a synthetic research implementation; not an official NCQA/CMS measure or standalone executable quality measure.",
    "disclaimer": "Illustrative value sets and episode-based logic; no clinical, regulatory or production use. The actual calculation is in the accompanying Python reference implementation, not in FHIR CQL.",
    "scoring": {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/measure-scoring",
          "code": "proportion"
        }
      ]
    },
    "group": [
      {
        "description": "Discharge-episode-based observed follow-up proportion.",
        "population": [
          {
            "code": {
              "coding": [
                {
                  "system": "http://terminology.hl7.org/CodeSystem/measure-population",
                  "code": "initial-population"
                }
              ]
            },
            "description": "Index discharges selected by the simplified synthetic denominator function.",
            "criteria": {
              "language": "text/x-python",
              "expression": "pgo.measure.denominator(world)",
              "description": "External Python reference implementation; requires the synthetic world and policy-configured servers. Not executable by a generic FHIR Measure engine."
            }
          },
          {
            "code": {
              "coding": [
                {
                  "system": "http://terminology.hl7.org/CodeSystem/measure-population",
                  "code": "denominator"
                }
              ]
            },
            "description": "Same selected discharge episodes; no formal denominator exclusions in this synthetic experiment.",
            "criteria": {
              "language": "text/x-python",
              "expression": "pgo.measure.denominator(world)",
              "description": "External Python reference implementation; requires the synthetic world and policy-configured servers. Not executable by a generic FHIR Measure engine."
            }
          },
          {
            "code": {
              "coding": [
                {
                  "system": "http://terminology.hl7.org/CodeSystem/measure-population",
                  "code": "numerator"
                }
              ]
            },
            "description": "Qualifying follow-up observed by the measure engine in days 1 through 30 at connected sources under the evaluated policy. Broker counts do not change this numerator.",
            "criteria": {
              "language": "text/x-python",
              "expression": "[episode for episode, met in pgo.measure.run_tier0(world, servers).observed_met.items() if met]",
              "description": "External Python reference implementation; requires the synthetic world and policy-configured servers. Not executable by a generic FHIR Measure engine."
            }
          }
        ],
        "stratifier": [
          {
            "code": {
              "coding": [
                {
                  "system": "http://example.org/fhir/pgo/CodeSystem/ascertainment-status",
                  "code": "ascertainment-status",
                  "display": "Outcome ascertainment status"
                }
              ]
            },
            "description": "Aggregate ascertainment strata derived by pgo.measure.honest_broker, pgo.measure.estimates and pgo.report.measure_report. Counts or numerator breakdowns may be absent when not established or released. No inference of hidden cells."
          }
        ]
      }
    ]
  }
]
'''

def definitions():
    return json.loads(_DEFINITIONS)


def measure_url(tier):
    if tier not in ("tier0", "tier2"):
        raise ValueError(f"Unknown reporting tier: {tier}")
    return C.MEASURE_URL + "-" + tier


def reporting_contract_errors(reports, artifacts):
    """Check canonical resolution and coding identities, not clinical correctness."""
    measures = {r["url"]: r for r in artifacts if r["resourceType"] == "Measure"}
    def codes(concept):
        return {(c.get("system"), c.get("code")) for c in concept.get("coding", [])}
    errs = []
    for r in reports:
        m = measures.get(r.get("measure"))
        if m is None:
            errs.append(f"{r['id']}: unresolved Measure {r.get('measure')}")
            continue
        if len(r.get("group", [])) != len(m.get("group", [])):
            errs.append(f"{r['id']}: group count mismatch")
            continue
        for rg, mg in zip(r["group"], m["group"]):
            rp = [codes(p["code"]) for p in rg.get("population", [])]
            mp = [codes(p["code"]) for p in mg.get("population", [])]
            if rp != mp:
                errs.append(f"{r['id']}: population coding mismatch")
            rs = [codes(c) for st in rg.get("stratifier", []) for c in st.get("code", [])]
            ms = [codes(st["code"]) for st in mg.get("stratifier", [])]
            if rs != ms:
                errs.append(f"{r['id']}: stratifier coding mismatch")
    return errs

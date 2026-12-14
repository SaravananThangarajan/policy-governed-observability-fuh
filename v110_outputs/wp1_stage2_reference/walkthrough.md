# Step-by-step walkthrough: FUH-AD 30-day on synthetic FHIR R4 data

Generated from the reference run. Every resource and decision below is the actual output of the code, not a hand-written example.

**Actors.** Measurer: Summit Health Plan VBC Quality Office (`org-meas`), computing a digital measure from clinical data exchanged through the HIE. Holders: Riverside General Hospital, Harbor CMHC, Northside Integrated Recovery Clinic (a 42 CFR Part 2 program), and Lakeview Psychotherapy Group (not exchange-connected). Honest broker: Granite Regional HIE.

**Request context.** For every index discharge the measure engine issues, at each connected holder, `Encounter?patient=<id>&class=AMB&date=ge<d+1>&date=le<d+30>` with purpose of use `HQUALIMP` at 2027-02-15T09:00:00+00:00. The holder's PEP sends each candidate resource to the PDP and, in the default silent mode, omits denied resources from the searchset.

## A. Visible follow-up (no restriction)

Episode `ep00001`, patient `pt00000`, discharged 2026-07-09; qualifying visit `ep00001-v1` at `org-cmhc` on day 5.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00001-v1",
  "meta": {
    "versionId": "1"
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90837",
          "display": "Psychotherapy, 60 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00000"
  },
  "period": {
    "start": "2026-07-14",
    "end": "2026-07-14"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F25.0",
          "display": "Schizoaffective disorder, bipolar type"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-cmhc"
  }
}
```

**Evaluation mode: query-time.**
PDP decision: `Permit:J5-permit-tpo`. Measure engine observed numerator event: `True`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-cmhc-000002",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "all matching results returned",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-cmhc"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDAwMCZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDctMTAmZGF0ZT1sZTIwMjYtMDgtMDg=",
      "description": "Encounter?patient=pt00000&class=AMB&date=ge2026-07-10&date=le2026-08-08"
    },
    {
      "what": {
        "reference": "Encounter/ep00001-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Permit:J5-permit-tpo"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ]
    },
    {
      "what": {
        "identifier": {
          "system": "http://example.org/fhir/pgo/hie-consent-registry",
          "value": "Patient/pt00000"
        }
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "none-held"
        }
      ]
    }
  ]
}
```

## B. Part 2 record, no covering consent: withheld (record-level)

Episode `ep00023`, patient `pt00020`, discharged 2026-01-05; qualifying visit `ep00023-v1` at `org-p2` on day 22.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00023-v1",
  "meta": {
    "versionId": "1",
    "security": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-Confidentiality",
        "code": "R",
        "display": "restricted"
      },
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "42CFRPart2",
        "display": "42 CFR Part2"
      }
    ]
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90834",
          "display": "Psychotherapy, 45 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00020"
  },
  "period": {
    "start": "2026-01-27",
    "end": "2026-01-27"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F25.0",
          "display": "Schizoaffective disorder, bipolar type"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-p2"
  }
}
```

**Evaluation mode: query-time.**
PDP decision: `Deny:J3-part2-no-covering-consent`. Measure engine observed numerator event: `False`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-p2-000069",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "some results withheld by policy",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-p2"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDAyMCZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDEtMDYmZGF0ZT1sZTIwMjYtMDItMDQ=",
      "description": "Encounter?patient=pt00020&class=AMB&date=ge2026-01-06&date=le2026-02-04"
    },
    {
      "what": {
        "reference": "Encounter/ep00023-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Deny:J3-part2-no-covering-consent"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ],
      "securityLabel": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-Confidentiality",
          "code": "R",
          "display": "restricted"
        },
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
          "code": "42CFRPart2",
          "display": "42 CFR Part2"
        }
      ]
    },
    {
      "what": {
        "identifier": {
          "system": "http://example.org/fhir/pgo/hie-consent-registry",
          "value": "Patient/pt00020"
        }
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "none-held"
        }
      ]
    }
  ]
}
```

## C. Part 2 record with a TPO consent on file: permitted

Episode `ep00002`, patient `pt00001`, discharged 2026-09-10; qualifying visit `ep00002-v1` at `org-p2` on day 27.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00002-v1",
  "meta": {
    "versionId": "1",
    "security": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-Confidentiality",
        "code": "R",
        "display": "restricted"
      },
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "42CFRPart2",
        "display": "42 CFR Part2"
      }
    ]
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90832",
          "display": "Psychotherapy, 30 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00001"
  },
  "period": {
    "start": "2026-10-07",
    "end": "2026-10-07"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F33.2",
          "display": "Major depressive disorder, recurrent severe without psychotic features"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-p2"
  }
}
```

Part 2 consent at the program:

```json
{
  "resourceType": "Consent",
  "id": "p2tpo-pt00001",
  "meta": {
    "versionId": "1"
  },
  "status": "active",
  "scope": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/consentscope",
        "code": "patient-privacy",
        "display": "Privacy Consent"
      }
    ]
  },
  "category": [
    {
      "coding": [
        {
          "system": "http://loinc.org",
          "code": "59284-0",
          "display": "Patient Consent"
        }
      ]
    }
  ],
  "patient": {
    "reference": "Patient/pt00001"
  },
  "dateTime": "2025-12-02T12:00:00+00:00",
  "organization": [
    {
      "reference": "Organization/org-p2"
    }
  ],
  "policyRule": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "42CFRPart2",
        "display": "42 CFR Part2"
      }
    ]
  },
  "provision": {
    "type": "deny",
    "period": {
      "start": "2025-12-02"
    },
    "securityLabel": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "42CFRPart2",
        "display": "42 CFR Part2"
      }
    ],
    "provision": [
      {
        "type": "permit",
        "purpose": [
          {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
            "code": "TREAT"
          }
        ]
      },
      {
        "type": "permit",
        "purpose": [
          {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
            "code": "HPAYMT"
          }
        ]
      },
      {
        "type": "permit",
        "purpose": [
          {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
            "code": "HOPERAT"
          }
        ]
      }
    ]
  }
}
```

**Evaluation mode: query-time.**
PDP decision: `Permit:J5-permit-tpo`. Measure engine observed numerator event: `True`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-p2-000006",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "all matching results returned",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-p2"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDAwMSZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDktMTEmZGF0ZT1sZTIwMjYtMTAtMTA=",
      "description": "Encounter?patient=pt00001&class=AMB&date=ge2026-09-11&date=le2026-10-10"
    },
    {
      "what": {
        "reference": "Encounter/ep00002-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Permit:J5-permit-tpo"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ],
      "securityLabel": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-Confidentiality",
          "code": "R",
          "display": "restricted"
        },
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
          "code": "42CFRPart2",
          "display": "42 CFR Part2"
        }
      ]
    },
    {
      "what": {
        "reference": "Consent/p2tpo-pt00001/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      }
    },
    {
      "what": {
        "identifier": {
          "system": "http://example.org/fhir/pgo/hie-consent-registry",
          "value": "Patient/pt00001"
        }
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "none-held"
        }
      ]
    }
  ]
}
```

## D. HIPAA self-pay restriction to the health plan: withheld (record-level)

Episode `ep00020`, patient `pt00017`, discharged 2026-05-23; qualifying visit `ep00020-v1` at `org-cmhc` on day 1.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00020-v1",
  "meta": {
    "versionId": "1",
    "security": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-Confidentiality",
        "code": "R",
        "display": "restricted"
      },
      {
        "system": "http://example.org/fhir/pgo/CodeSystem/restriction-basis",
        "code": "hipaa-selfpay-restriction",
        "display": "HIPAA 164.522(a)(1)(vi) restriction to health plan"
      }
    ]
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90832",
          "display": "Psychotherapy, 30 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00017"
  },
  "period": {
    "start": "2026-05-24",
    "end": "2026-05-24"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F31.9",
          "display": "Bipolar disorder, unspecified"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-cmhc"
  }
}
```

**Evaluation mode: query-time.**
PDP decision: `Deny:J4-hipaa-selfpay-restriction`. Measure engine observed numerator event: `False`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-cmhc-000059",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "some results withheld by policy",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-cmhc"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDAxNyZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDUtMjQmZGF0ZT1sZTIwMjYtMDYtMjI=",
      "description": "Encounter?patient=pt00017&class=AMB&date=ge2026-05-24&date=le2026-06-22"
    },
    {
      "what": {
        "reference": "Encounter/ep00020-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Deny:J4-hipaa-selfpay-restriction"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ],
      "securityLabel": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-Confidentiality",
          "code": "R",
          "display": "restricted"
        },
        {
          "system": "http://example.org/fhir/pgo/CodeSystem/restriction-basis",
          "code": "hipaa-selfpay-restriction",
          "display": "HIPAA 164.522(a)(1)(vi) restriction to health plan"
        }
      ]
    },
    {
      "what": {
        "identifier": {
          "system": "http://example.org/fhir/pgo/hie-consent-registry",
          "value": "Patient/pt00017"
        }
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "none-held"
        }
      ]
    }
  ]
}
```

## E. Patient-level HIE opt-out: withheld

Episode `ep00145`, patient `pt00128`, discharged 2026-10-20; qualifying visit `ep00145-v1` at `org-cmhc` on day 2.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00145-v1",
  "meta": {
    "versionId": "1"
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90832",
          "display": "Psychotherapy, 30 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00128"
  },
  "period": {
    "start": "2026-10-22",
    "end": "2026-10-22"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F20.9",
          "display": "Schizophrenia, unspecified"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-cmhc"
  }
}
```

HIE consent registry (all versions):

```json
{
  "resourceType": "Consent",
  "id": "optout-pt00128",
  "meta": {
    "versionId": "1"
  },
  "status": "active",
  "scope": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/consentscope",
        "code": "patient-privacy",
        "display": "Privacy Consent"
      }
    ]
  },
  "category": [
    {
      "coding": [
        {
          "system": "http://loinc.org",
          "code": "59284-0",
          "display": "Patient Consent"
        }
      ]
    }
  ],
  "patient": {
    "reference": "Patient/pt00128"
  },
  "dateTime": "2025-09-10T12:00:00+00:00",
  "organization": [
    {
      "reference": "Organization/org-hie"
    }
  ],
  "policyRule": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "OPTOUT"
      }
    ]
  },
  "provision": {
    "type": "deny",
    "period": {
      "start": "2025-09-10"
    },
    "actor": [
      {
        "role": {
          "coding": [
            {
              "system": "http://terminology.hl7.org/CodeSystem/v3-ParticipationType",
              "code": "IRCP",
              "display": "information recipient"
            }
          ]
        },
        "reference": {
          "reference": "Organization/org-hie",
          "display": "Any recipient via the HIE"
        }
      }
    ]
  }
}
```

**Evaluation mode: query-time.**
PDP decision: `Deny:J2-hie-opt-out`. Measure engine observed numerator event: `False`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-cmhc-000434",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "some results withheld by policy",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-cmhc"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDEyOCZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMTAtMjEmZGF0ZT1sZTIwMjYtMTEtMTk=",
      "description": "Encounter?patient=pt00128&class=AMB&date=ge2026-10-21&date=le2026-11-19"
    },
    {
      "what": {
        "reference": "Encounter/ep00145-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Deny:J2-hie-opt-out"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ]
    },
    {
      "what": {
        "reference": "Consent/optout-pt00128/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      }
    },
    {
      "what": {
        "reference": "Consent/optout-pt00128/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "latest-held"
        }
      ]
    }
  ]
}
```

## F. Opt-out dated after the follow-up visit (dynamic consent)

Episode `ep00044`, patient `pt00037`, discharged 2026-06-08; qualifying visit `ep00044-v1` at `org-cmhc` on day 18.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00044-v1",
  "meta": {
    "versionId": "1"
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90837",
          "display": "Psychotherapy, 60 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00037"
  },
  "period": {
    "start": "2026-06-26",
    "end": "2026-06-26"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F25.0",
          "display": "Schizoaffective disorder, bipolar type"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-cmhc"
  }
}
```

HIE consent registry (all versions):

```json
{
  "resourceType": "Consent",
  "id": "optout-pt00037",
  "meta": {
    "versionId": "1"
  },
  "status": "active",
  "scope": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/consentscope",
        "code": "patient-privacy",
        "display": "Privacy Consent"
      }
    ]
  },
  "category": [
    {
      "coding": [
        {
          "system": "http://loinc.org",
          "code": "59284-0",
          "display": "Patient Consent"
        }
      ]
    }
  ],
  "patient": {
    "reference": "Patient/pt00037"
  },
  "dateTime": "2026-07-29T12:00:00+00:00",
  "organization": [
    {
      "reference": "Organization/org-hie"
    }
  ],
  "policyRule": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "OPTOUT"
      }
    ]
  },
  "provision": {
    "type": "deny",
    "period": {
      "start": "2026-07-29"
    },
    "actor": [
      {
        "role": {
          "coding": [
            {
              "system": "http://terminology.hl7.org/CodeSystem/v3-ParticipationType",
              "code": "IRCP",
              "display": "information recipient"
            }
          ]
        },
        "reference": {
          "reference": "Organization/org-hie",
          "display": "Any recipient via the HIE"
        }
      }
    ]
  }
}
```

**Evaluation mode: query-time.**
PDP decision: `Deny:J2-hie-opt-out`. Measure engine observed numerator event: `False`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-cmhc-000131",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "some results withheld by policy",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-cmhc"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDAzNyZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDYtMDkmZGF0ZT1sZTIwMjYtMDctMDg=",
      "description": "Encounter?patient=pt00037&class=AMB&date=ge2026-06-09&date=le2026-07-08"
    },
    {
      "what": {
        "reference": "Encounter/ep00044-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Deny:J2-hie-opt-out"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ]
    },
    {
      "what": {
        "reference": "Consent/optout-pt00037/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      }
    },
    {
      "what": {
        "reference": "Consent/optout-pt00037/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "latest-held"
        }
      ]
    }
  ]
}
```

**Evaluation mode: encounter-time.**
PDP decision: `Permit:J5-permit-tpo`. Measure engine observed numerator event: `True`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-cmhc-008609",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "all matching results returned",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-cmhc"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDAzNyZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDYtMDkmZGF0ZT1sZTIwMjYtMDctMDg=",
      "description": "Encounter?patient=pt00037&class=AMB&date=ge2026-06-09&date=le2026-07-08"
    },
    {
      "what": {
        "reference": "Encounter/ep00044-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Permit:J5-permit-tpo"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ]
    },
    {
      "what": {
        "reference": "Consent/optout-pt00037/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "latest-held"
        }
      ]
    }
  ]
}
```

## G. Opt-out later revoked (consent version 2)

Episode `ep00386`, patient `pt00353`, discharged 2026-08-15; qualifying visit `ep00386-v1` at `org-cmhc` on day 20.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00386-v1",
  "meta": {
    "versionId": "1"
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90834",
          "display": "Psychotherapy, 45 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00353"
  },
  "period": {
    "start": "2026-09-04",
    "end": "2026-09-04"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F33.2",
          "display": "Major depressive disorder, recurrent severe without psychotic features"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-cmhc"
  }
}
```

HIE consent registry (all versions):

```json
{
  "resourceType": "Consent",
  "id": "optout-pt00353",
  "meta": {
    "versionId": "1"
  },
  "status": "active",
  "scope": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/consentscope",
        "code": "patient-privacy",
        "display": "Privacy Consent"
      }
    ]
  },
  "category": [
    {
      "coding": [
        {
          "system": "http://loinc.org",
          "code": "59284-0",
          "display": "Patient Consent"
        }
      ]
    }
  ],
  "patient": {
    "reference": "Patient/pt00353"
  },
  "dateTime": "2025-11-27T12:00:00+00:00",
  "organization": [
    {
      "reference": "Organization/org-hie"
    }
  ],
  "policyRule": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "OPTOUT"
      }
    ]
  },
  "provision": {
    "type": "deny",
    "period": {
      "start": "2025-11-27"
    },
    "actor": [
      {
        "role": {
          "coding": [
            {
              "system": "http://terminology.hl7.org/CodeSystem/v3-ParticipationType",
              "code": "IRCP",
              "display": "information recipient"
            }
          ]
        },
        "reference": {
          "reference": "Organization/org-hie",
          "display": "Any recipient via the HIE"
        }
      }
    ]
  }
}
```
```json
{
  "resourceType": "Consent",
  "id": "optout-pt00353",
  "meta": {
    "versionId": "2"
  },
  "status": "inactive",
  "scope": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/consentscope",
        "code": "patient-privacy",
        "display": "Privacy Consent"
      }
    ]
  },
  "category": [
    {
      "coding": [
        {
          "system": "http://loinc.org",
          "code": "59284-0",
          "display": "Patient Consent"
        }
      ]
    }
  ],
  "patient": {
    "reference": "Patient/pt00353"
  },
  "dateTime": "2025-11-27T12:00:00+00:00",
  "organization": [
    {
      "reference": "Organization/org-hie"
    }
  ],
  "policyRule": {
    "coding": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
        "code": "OPTOUT"
      }
    ]
  },
  "provision": {
    "type": "deny",
    "period": {
      "start": "2025-11-27",
      "end": "2027-01-20"
    },
    "actor": [
      {
        "role": {
          "coding": [
            {
              "system": "http://terminology.hl7.org/CodeSystem/v3-ParticipationType",
              "code": "IRCP",
              "display": "information recipient"
            }
          ]
        },
        "reference": {
          "reference": "Organization/org-hie",
          "display": "Any recipient via the HIE"
        }
      }
    ]
  }
}
```

**Evaluation mode: query-time.**
PDP decision: `Permit:J5-permit-tpo`. Measure engine observed numerator event: `True`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-cmhc-001157",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "all matching results returned",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-cmhc"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDM1MyZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDgtMTYmZGF0ZT1sZTIwMjYtMDktMTQ=",
      "description": "Encounter?patient=pt00353&class=AMB&date=ge2026-08-16&date=le2026-09-14"
    },
    {
      "what": {
        "reference": "Encounter/ep00386-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Permit:J5-permit-tpo"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ]
    },
    {
      "what": {
        "reference": "Consent/optout-pt00353/_history/2"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "latest-held"
        }
      ]
    }
  ]
}
```

**Evaluation mode: encounter-time.**
PDP decision: `Deny:J2-hie-opt-out`. Measure engine observed numerator event: `False`.

Holder's AuditEvent (trimmed to this resource):

```json
{
  "resourceType": "AuditEvent",
  "id": "audit-org-cmhc-009635",
  "type": {
    "system": "http://dicom.nema.org/resources/ontology/DCM",
    "code": "110112",
    "display": "Query"
  },
  "action": "E",
  "recorded": "2027-02-15T09:00:00+00:00",
  "outcome": "0",
  "outcomeDesc": "some results withheld by policy",
  "purposeOfEvent": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/v3-ActReason",
          "code": "HQUALIMP"
        }
      ]
    }
  ],
  "agent": [
    {
      "who": {
        "reference": "Organization/org-meas"
      },
      "altId": "summit-dqm-engine",
      "requestor": true,
      "policy": [
        "http://example.org/fhir/pgo/PolicySet/J|2026.1"
      ]
    }
  ],
  "source": {
    "observer": {
      "reference": "Organization/org-cmhc"
    },
    "type": [
      {
        "system": "http://terminology.hl7.org/CodeSystem/security-source-type",
        "code": "4",
        "display": "Application Server"
      }
    ]
  },
  "entity": [
    {
      "type": {
        "system": "http://terminology.hl7.org/CodeSystem/audit-entity-type",
        "code": "2",
        "display": "System Object"
      },
      "query": "RW5jb3VudGVyP3BhdGllbnQ9cHQwMDM1MyZjbGFzcz1BTUImZGF0ZT1nZTIwMjYtMDgtMTYmZGF0ZT1sZTIwMjYtMDktMTQ=",
      "description": "Encounter?patient=pt00353&class=AMB&date=ge2026-08-16&date=le2026-09-14"
    },
    {
      "what": {
        "reference": "Encounter/ep00386-v1/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Encounter"
      },
      "detail": [
        {
          "type": "pdp-decision",
          "valueString": "Deny:J2-hie-opt-out"
        },
        {
          "type": "policy-set",
          "valueString": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
        }
      ]
    },
    {
      "what": {
        "reference": "Consent/optout-pt00353/_history/1"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      }
    },
    {
      "what": {
        "reference": "Consent/optout-pt00353/_history/2"
      },
      "type": {
        "system": "http://hl7.org/fhir/resource-types",
        "code": "Consent"
      },
      "detail": [
        {
          "type": "consent-state",
          "valueString": "latest-held"
        }
      ]
    }
  ]
}
```

## H. Follow-up only at a non-connected practice (technical, not policy)

Episode `ep00009`, patient `pt00007`, discharged 2026-09-30; qualifying visit `ep00009-v1` at `org-priv` on day 24.

Follow-up Encounter at the holder:

```json
{
  "resourceType": "Encounter",
  "id": "ep00009-v1",
  "meta": {
    "versionId": "1"
  },
  "status": "finished",
  "class": {
    "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
    "code": "AMB",
    "display": "ambulatory"
  },
  "type": [
    {
      "coding": [
        {
          "system": "http://www.ama-assn.org/go/cpt",
          "code": "90832",
          "display": "Psychotherapy, 30 minutes"
        }
      ]
    }
  ],
  "subject": {
    "reference": "Patient/pt00007"
  },
  "period": {
    "start": "2026-10-24",
    "end": "2026-10-24"
  },
  "reasonCode": [
    {
      "coding": [
        {
          "system": "http://hl7.org/fhir/sid/icd-10-cm",
          "code": "F20.9",
          "display": "Schizophrenia, unspecified"
        }
      ]
    }
  ],
  "serviceProvider": {
    "reference": "Organization/org-priv"
  }
}
```

**Evaluation mode: query-time.**

No AuditEvent: the holder is not exchange-connected, so no request reached it. The measure engine counts this episode as not met (observed_met = False); the broker cannot see it either.


## Honest-broker exchange

The measurer sends the broker its episode list with observed flags. Each connected holder evaluates the numerator locally for episodes the measurer could not close and returns keyed tokens (HMAC-SHA256 of the episode id under ONE key issued by the broker to all holders for this measurement cycle, so the same episode yields the same token at every holder) plus the PDP rule that withheld the event. Excerpt of one holder's response (`broker-response-org-cmhc`, first two tokens):

```json
{
  "resourceType": "Parameters",
  "id": "broker-response-org-cmhc",
  "parameter": [
    {
      "name": "source",
      "valueReference": {
        "reference": "Organization/org-cmhc"
      }
    },
    {
      "name": "policy-set",
      "valueUri": "http://example.org/fhir/pgo/PolicySet/J|2026.1"
    },
    {
      "name": "withheld-qualifying-episode",
      "part": [
        {
          "name": "token",
          "valueString": "b9b2c041b5dfc397b927636d"
        },
        {
          "name": "basis",
          "valueCode": "J4-hipaa-selfpay-restriction"
        }
      ]
    },
    {
      "name": "withheld-qualifying-episode",
      "part": [
        {
          "name": "token",
          "valueString": "58d222f08fe5af070852352e"
        },
        {
          "name": "basis",
          "valueCode": "J2-hie-opt-out"
        }
      ]
    }
  ]
}
```

The broker unions tokens across holders (an episode withheld at two holders counts once), excludes patient-level opt-outs by default, applies small-cell suppression (1-10), and releases counts only:

```json
{
  "K": 98,
  "K_released": 98,
  "K_release_bounds": [
    98,
    98
  ],
  "by_basis": {
    "J3-part2-no-covering-consent": 80,
    "J4-hipaa-selfpay-restriction": 18
  },
  "n_patient_level": 107,
  "n_patient_level_observed_met": 0,
  "n_patient_level_open": 107,
  "include_patient_level_in_K": false
}
```

## Why silent denial produces Regime B

In silent mode the searchset for case B is identical to the searchset for an episode with no follow-up at all (`total: 0`). The measure engine cannot distinguish withheld from absent, so it books a non-event against a fixed denominator. Explicit mode would add an OperationOutcome saying a resource was withheld, which itself discloses that a Part 2 or restricted record exists. The broker counts are the minimal disclosure that removes the bias without revealing which patients have restricted records.

r.py

  tests/test_wp1_corrections.py

  tests/test_validator_wrapper.py

Backup: /REDACTED_HOME/Downloads/pgo_v1.1.0-candidate (3)/wp1_stage1_backup_20261214T143202998969Z

Existing outputs unchanged. Run regression tests before regenerating resources.

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python -m pytest tests/ -q

........................................................................ [ 85%]

............                                                             [100%]

**84 passed** in 38.67s

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python scripts/run_reference.py --out v110_outputs/wp1_stage1_reference

\# Reference run: synthetic FUH-AD (30-day), N = 1413 index discharges



All parameters are illustrative. Truth is known because the data are synthetic.



\- True rate (all sources): \*\*55.4%\*\*

\- True rate reachable at exchange-connected sources: \*\*49.8%\*\* (80 episodes met only at the non-connected practice)



\| Evaluation | Tier 0 reported | Tier 1 diagnostic range (not a valid bound) | K released | Tier 2 conditional connected-source bounds | Tier 2 at s = 1 | Tier 2, s in [0.7, 1.3] |

\|---|---|---|---|---|---|---|

\| query-time\\|patient-level-in-K=False | 39.1% | 39.1% - 46.7% | 98 | 46.1% - 53.6% | 49.8% | 48.7% - 51.0% |

\| query-time\\|patient-level-in-K=True | 39.1% | 39.1% - 46.7% | 150 | 49.8% - 49.8% | 49.8% | n/a |

\| encounter-time\\|patient-level-in-K=False | 39.6% | 39.6% - 45.7% | 100 | 46.6% - 52.8% | 49.7% | 48.8% - 50.6% |

\| encounter-time\\|patient-level-in-K=True | 39.6% | 39.6% - 45.7% | 144 | 49.8% - 49.8% | 49.8% | n/a |

\| integrity-demo\\|query-time\\|org-p2-stale-key | 39.1% | 39.1% - 46.7% | 20 | 40.6% - 54.6% | n/a | n/a |



Validation: 10249 structural validation calls, 0 errors, 0 unresolved references.

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python -c 'import json; a=json.load(open("outputs/results/reference_run.json")); b=json.load(open("v110_outputs/wp1_stage1_reference/results/reference_run.json")); assert a == b, "Differences detected"; print("PASS: Original and corrected scientific results are identical")'

PASS: Original and corrected scientific results are identical

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python scripts/run_hl7_validator.py --jar validator_cli.jar --sha256 ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37 --fhir v110_outputs/wp1_stage1_reference/fhir --tx https\://tx.fhir.org --synthetic-example-urls --out v110_outputs/hl7_stage1

{

  "validator_version": "7.0.10",

  "validator_sha256": "ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37",

  "java": "openjdk version \\"25.0.5.1\\" 2026-11-17 LTS",

  "fhir_version": "4.0.1",

  "tx": "https\://tx.fhir.org",

  "instances_by_type": {

    "AuditEvent": 4239,

    "Encounter": 4162,

    "Consent": 208,

    "Organization": 6,

    "Patient": 1308,

    "Provenance": 208,

    "Parameters": 3,

    "MeasureReport": 7

  },

  "synthetic_example_urls": true,

  "instances_total": 10141,

  "profiles_loaded_as_ig": [

    "measure-integrity.json",

    "policy-adjusted-score.json",

    "policy-governed-observability.json"

  ],

  "started": "2026-12-14T14:36:01Z"

}

instances {'cmd': 'java -Xmx6g -jar validator_cli.jar v110_outputs/hl7_stage1/instances -version 4.0.1 -ig v110_outputs/wp1_stage1_reference/fhir/structuredefinitions -tx https\://tx.fhir.org -output v110_outputs/hl7_stage1/validation_instances.json -output-style json -allow-example-urls true', 'exit_code': 0, 'seconds': 1032.5, 'output_exists': True}

structuredefinitions {'cmd': 'java -Xmx6g -jar validator_cli.jar v110_outputs/wp1_stage1_reference/fhir/structuredefinitions -version 4.0.1 -ig v110_outputs/wp1_stage1_reference/fhir/structuredefinitions -tx https\://tx.fhir.org -output v110_outputs/hl7_stage1/validation_structuredefinitions.json -output-style json -allow-example-urls true', 'exit_code': 0, 'seconds': 10.0, 'output_exists': True}

\# Official HL7 validator results



\*\*Status: passed_synthetic\*\* — reconciled 10,144 of 10,144 expected files.

Synthetic-example mode: example URLs explicitly permitted; not strict publication/production conformance.

Validator 7.0.10 (SHA256 ffbde7e60e6a949a...), FHIR 4.0.1, 10,141 instances. Connection to terminology server https\://tx.fhir.org evidenced in both validator logs.



\| Severity | Count |

\|---|---|

\| information | 561 |

\| warning | 10,989 |



\| Resource type | Errors | Warnings | Information |

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python scripts/run_hl7_validator.py --jar validator_cli.jar --sha256 ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37 --fhir v110_outputs/wp1_stage1_reference/fhir --tx https\://tx.fhir.org --synthetic-example-urls --out v110_outputs/hl7_stage1

output directory v110_outputs/hl7_stage1 is not empty; refuse to mix with stale results (use --clean)

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % open v110_outputs/hl7_stage1

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % zip -r "$HOME/Downloads/wp1_stage2_input.zip" v110_outputs/wp1_stage1_reference/fhir/measurereports v110_outputs/wp1_stage1_reference/fhir/structuredefinitions v110_outputs/wp1_stage1_reference/results

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/ (stored 0%)

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/fuh-ad-30-tier0-query-time.json (deflated 70%)

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/fuh-ad-30-tier2-query-time-rec.json (deflated 84%)

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/fuh-ad-30-tier2-query-time-plK.json (deflated 85%)

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/fuh-ad-30-tier2-encounter-time-rec.json (deflated 84%)

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/fuh-ad-30-tier2-encounter-time-plK.json (deflated 85%)

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/fuh-ad-30-tier2-query-time-integrity-demo.json (deflated 82%)

  adding: v110_outputs/wp1_stage1_reference/fhir/measurereports/fuh-ad-30-tier0-encounter-time.json (deflated 70%)

  adding: v110_outputs/wp1_stage1_reference/fhir/structuredefinitions/ (stored 0%)

  adding: v110_outputs/wp1_stage1_reference/fhir/structuredefinitions/policy-governed-observability.json (deflated 87%)

  adding: v110_outputs/wp1_stage1_reference/fhir/structuredefinitions/policy-adjusted-score.json (deflated 83%)

  adding: v110_outputs/wp1_stage1_reference/fhir/structuredefinitions/measure-integrity.json (deflated 86%)

  adding: v110_outputs/wp1_stage1_reference/results/ (stored 0%)

  adding: v110_outputs/wp1_stage1_reference/results/reference_run.json (deflated 79%)

  adding: v110_outputs/wp1_stage1_reference/results/validation.json (deflated 14%)

  adding: v110_outputs/wp1_stage1_reference/results/reference_run.md (deflated 53%)

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % open -R "$HOME/Downloads/wp1_stage2_input.zip"

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python "$HOME/Downloads/wp1_stage2_pilot.py"

Stage 2 pilot: 14 files; original Stage 1 evidence unchanged.

{

  "exit_code": 0,

  "coverage_complete": true,

  "expected": 14,

  "results": 14,

  "missing": [],

  "unexpected": [],

  "duplicates": [],

  "malformed": 0,

  "terminology_connection_evidenced": true,

  "severity": {

    "warning": 32,

    "information": 5,

    "error": 48

  },

  "status": "pilot_requires_review"

}

Evidence folder: /REDACTED_HOME/Downloads/pgo_v1.1.0-candidate (3)/v110_outputs/hl7_stage2_pilot_20261214T153041108039Z

Upload summary.json, validation.json, manifest.json and console.log. Do not replace Stage 1 files.

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % open v110_outputs/hl7_stage2_pilot_20261214T153041108039Z

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python "$HOME/Downloads/wp1_stage2_pilot_v2.py"

Stage 2 pilot v2: 14 files; original Stage 1 evidence unchanged.

{

  "exit_code": 0,

  "coverage_complete": true,

  "expected": 14,

  "results": 14,

  "missing": [],

  "unexpected": [],

  "duplicates": [],

  "malformed": 0,

  "terminology_connection_evidenced": true,

  "severity": {

    "warning": 20,

    "information": 5

  },

  "status": "pilot_passed_synthetic"

}

Evidence folder: /REDACTED_HOME/Downloads/pgo_v1.1.0-candidate (3)/v110_outputs/hl7_stage2_pilot_v2_20261214T153925547410Z

Upload summary.json, validation.json, manifest.json and console.log. Do not replace Stage 1 files.

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % open v110_outputs/hl7_stage2_pilot_v2_20261214T153925547410Z

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python "$HOME/Downloads/apply_wp1_stage2.py"

WP1 stage-2 patch installed and verified:

  pgo/conformance.py

  pgo/report.py

  scripts/run_reference.py

  scripts/run_hl7_validator.py

  scripts/fhir_server_roundtrip.py

  scripts/run_hapi_roundtrip.sh

  scripts/load_to_fhir_server.py

  tests/test_wp1_stage2.py

  tests/test_validator_wrapper.py

Backup: /REDACTED_HOME/Downloads/pgo_v1.1.0-candidate (3)/wp1_stage2_backup_20261214T154649351991Z

Existing outputs unchanged. Run regression tests before regenerating resources.

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python -m pytest tests/ -q

........................................................................ [ 81%]

................                                                         [100%]

**88 passed** in 28.66s

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python scripts/run_reference.py --out v110_outputs/wp1_stage2_reference

\# Reference run: synthetic FUH-AD (30-day), N = 1413 index discharges



All parameters are illustrative. Truth is known because the data are synthetic.



\- True rate (all sources): \*\*55.4%\*\*

\- True rate reachable at exchange-connected sources: \*\*49.8%\*\* (80 episodes met only at the non-connected practice)



\| Evaluation | Tier 0 reported | Tier 1 diagnostic range (not a valid bound) | K released | Tier 2 conditional connected-source bounds | Tier 2 at s = 1 | Tier 2, s in [0.7, 1.3] |

\|---|---|---|---|---|---|---|

\| query-time\\|patient-level-in-K=False | 39.1% | 39.1% - 46.7% | 98 | 46.1% - 53.6% | 49.8% | 48.7% - 51.0% |

\| query-time\\|patient-level-in-K=True | 39.1% | 39.1% - 46.7% | 150 | 49.8% - 49.8% | 49.8% | n/a |

\| encounter-time\\|patient-level-in-K=False | 39.6% | 39.6% - 45.7% | 100 | 46.6% - 52.8% | 49.7% | 48.8% - 50.6% |

\| encounter-time\\|patient-level-in-K=True | 39.6% | 39.6% - 45.7% | 144 | 49.8% - 49.8% | 49.8% | n/a |

\| integrity-demo\\|query-time\\|org-p2-stale-key | 39.1% | 39.1% - 46.7% | 20 | 40.6% - 54.6% | n/a | n/a |



Validation: 10253 structural validation calls, 0 errors, 0 unresolved references.

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python -c 'import json; a=json.load(open("outputs/results/reference_run.json")); b=json.load(open("v110_outputs/wp1_stage2_reference/results/reference_run.json")); assert a == b, "Differences detected"; print("PASS: Original and final integrated scientific results are identical")'

PASS: Original and final integrated scientific results are identical

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python -c 'import json; a=json.load(open("outputs/results/reference_run.json")); b=json.load(open("v110_outputs/wp1_stage2_reference/results/reference_run.json")); assert a == b, "Differences detected"; print("PASS: Original and final integrated scientific results are identical")'

PASS: Original and final integrated scientific results are identical

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % python scripts/run_hl7_validator.py --jar validator_cli.jar --sha256 ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37 --fhir v110_outputs/wp1_stage2_reference/fhir --tx https\://tx.fhir.org --synthetic-example-urls --out v110_outputs/hl7_stage2_final

{

  "validator_version": "7.0.10",

  "validator_sha256": "ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37",

  "java": "openjdk version \\"25.0.5.1\\" 2026-11-17 LTS",

  "fhir_version": "4.0.1",

  "tx": "https\://tx.fhir.org",

  "instances_by_type": {

    "AuditEvent": 4239,

    "Encounter": 4162,

    "Consent": 208,

    "Organization": 6,

    "Patient": 1308,

    "Provenance": 208,

    "Parameters": 3,

    "CodeSystem": 2,

    "Measure": 2,

    "MeasureReport": 7

  },

  "synthetic_example_urls": true,

  "instances_total": 10145,

  "profiles_loaded_as_ig": [

    "measure-integrity.json",

    "policy-adjusted-score.json",

    "policy-governed-observability.json"

  ],

  "conformance_loaded_as_ig": [

    "CodeSystem-ascertainment-status.json",

    "CodeSystem-restriction-basis.json",

    "Measure-FUH-AD-30-simplified-tier0.json",

    "Measure-FUH-AD-30-simplified-tier2.json"

  ],

  "started": "2026-12-14T15:49:53Z"

}

instances {'cmd': 'java -Xmx6g -jar validator_cli.jar v110_outputs/hl7_stage2_final/instances -version 4.0.1 -ig v110_outputs/hl7_stage2_final/ig -tx https\://tx.fhir.org -output v110_outputs/hl7_stage2_final/validation_instances.json -output-style json -allow-example-urls true', 'exit_code': 0, 'seconds': 25.8, 'output_exists': True}

structuredefinitions {'cmd': 'java -Xmx6g -jar validator_cli.jar v110_outputs/wp1_stage2_reference/fhir/structuredefinitions -version 4.0.1 -ig v110_outputs/hl7_stage2_final/ig -tx https\://tx.fhir.org -output v110_outputs/hl7_stage2_final/validation_structuredefinitions.json -output-style json -allow-example-urls true', 'exit_code': 0, 'seconds': 9.5, 'output_exists': True}

\# Official HL7 validator results



\*\*Status: passed_synthetic\*\* — reconciled 10,148 of 10,148 expected files.

Synthetic-example mode: example URLs explicitly permitted; not strict publication/production conformance.

Validator 7.0.10 (SHA256 ffbde7e60e6a949a...), FHIR 4.0.1, 10,145 instances. Connection to terminology server https\://tx.fhir.org evidenced in both validator logs.



\| Severity | Count |

\|---|---|

\| information | 561 |

\| warning | 10,967 |



\| Resource type | Errors | Warnings | Information |

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % open v110_outputs/hl7_stage2_final

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % open -a Docker

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % docker info --format '{{.ServerVersion}}'

29.10.1

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % PGO_RUN_OUT=v110_outputs/wp1_stage2_reference HAPI_PRESERVE_PROVENANCE=1 HAPI_IMAGE=hapiproject/hapi\@sha256:55213612779ab3eeec919226b7bad378f0061ade823393a61d7dd46dd5087a3d bash scripts/run_hapi_roundtrip.sh

\== Python environment



**[**&#x6E;otic&#x65;**]** A new release of pip is available: 26.2.1 -> 26.3.1

**[**&#x6E;otic&#x65;**]** To update, run: pip install --upgrade pip

\== Starting fresh HAPI server: hapiproject/hapi\@sha256:55213612779ab3eeec919226b7bad378f0061ade823393a61d7dd46dd5087a3d

docker.io/hapiproject/hapi\@sha256:55213612779ab3eeec919226b7bad378f0061ade823393a61d7dd46dd5087a3d

pinned image digest: hapiproject/hapi\@sha256:55213612779ab3eeec919226b7bad378f0061ade823393a61d7dd46dd5087a3d

\== Waiting for http\://127.0.0.1:8080/fhir/metadata (up to 5 min)

server up

\== Running round trip (10-30 min)

server: {'name': 'HAPI FHIR Server', 'version': '8.10.0'} 4.0.1

  loaded wave: Organization (6)

  loaded wave: Patient (1308)

  loaded wave: Encounter+Part2 Consent (4260)

  loaded wave: HIE Consent version 1 (105)

  loaded wave: HIE Consent version 2 (5)

  loaded wave: Provenance (208)

  loaded wave: AuditEvent (4239)

  loaded wave: StructureDefinition (3)

  loaded wave: CodeSystem (2)

  loaded wave: Measure (2)

  loaded wave: MeasureReport (7)



VERDICT: ALL CORE CHECKS PASSED

  1_server_identity: PASS

  2_persistence: PASS

  3_content_fidelity: PASS

  4_consent_history: PASS

  5_reference_integrity: PASS

  6_search: PASS

  7_measurereport: PASS

  8_recalculation: PASS

  9_negative_tests: PASS

report: v110_outputs/wp1_stage2_reference/results/hapi_roundtrip_20261214T155426Z/fhir_server_roundtrip.json

\== Stopping server

Results in v110_outputs/wp1_stage2_reference/results/hapi_roundtrip_20261214T155426Z  (send me fhir_server_roundtrip.json and console.log)

(.venv-roundtrip) researcher\@research-host pgo_v1.1.0-candidate (3) % 
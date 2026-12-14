# v1.1.0 candidate (NOT a release — do not publish until WP1/WP2 are run and audited)

65/65 tests pass. outputs/ is regenerated with v1.1.0 code (see AUDIT_RESPONSE round 3 for exactly what changed vs v1.0.0). FHIR inventory: 10,144 objects. See FEATURE_STATUS.md and ENVIRONMENT_MANIFEST.json.
See AUDIT_RESPONSE_2026-12-14.md for every audit item and its evidence.

New:
- pgo/robust.py, scripts/robustness.py — WP3/WP4 simulation (paired worlds); results in v110_outputs/results/robustness.{json,md}
- pgo/measure.py — implemented safeguards: broker token-list check; AuditEvent consent-version check; registry-based opt-out detection
- tests/test_robust.py (9), tests/test_safeguards_pipeline.py (6)
- scripts/fhir_server_roundtrip.py + scripts/run_hapi_roundtrip.sh — WP2
- scripts/run_hl7_validator.py — WP1

## WP2 on your Mac (Docker Desktop running; Python 3.11 or newer — check with `python3 --version`), from this folder:
    bash scripts/run_hapi_roundtrip.sh
Send back: outputs/results/hapi_roundtrip_<timestamp>/ (fhir_server_roundtrip.json, console.log, docker_image.txt)

## WP1 on your Mac (Java 17+ installed), from this folder:
    curl -L -o validator_cli.jar https://github.com/hapifhir/org.hl7.fhir.core/releases/latest/download/validator_cli.jar
    shasum -a 256 validator_cli.jar
    python3 scripts/run_hl7_validator.py --jar validator_cli.jar --tx https://tx.fhir.org --out v110_outputs/hl7
    (exit 0 passed, 3 completed with errors, 4 partial, 2 failed — send the results whatever the status)
Send back: v110_outputs/hl7/summary.md, summary.json, manifest.json and the two console_*.log files.
(Alternatively allow packages.fhir.org, packages2.fhir.org, hl7.org, tx.fhir.org in claude.ai Settings > Capabilities and I run it.)

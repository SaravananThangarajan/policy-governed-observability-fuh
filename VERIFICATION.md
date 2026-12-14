# v1.1.0 verification record — 14 December 2026

This record consolidates the investigator's execution logs and a package-level audit; it is not an independent fresh execution of every experiment. Original historical verification is retained in `history/pre-freeze/VERIFICATION.md`.

## Package-level checks performed

Both input ZIP CRC checks passed. Parsed reference-run JSON equality confirmed. Both final raw HL7 OperationOutcome bundles parsed; all 10,148 unique file paths matched console validation paths exactly; severity totals matched summary. Final HAPI JSON reports all nine checks passed; all 225 raw difference records concern Meta.security ordering paths. No code/test or final scientific artifact was changed during packaging. Figures are the supplied historical figures; their regeneration/pixel equivalence was not retested here.

## Investigator execution evidence

88 tests in 28.66 s. 10,253 local structural checks with zero errors/unresolved references. HL7 runs (10,145 instances + 3 StructureDefinitions): both exit 0, parse OK, terminology connection evidenced. HAPI revision wp2-audit-3-stage2: 10,145 writes, 10,140 distinct resources, 208 historical Provenance targets, 105 HIE Consent histories (five with two versions), 1,413 episode searches, seven reports, 9,700/9,700 recalculation inputs, five negative tests. HAPI HTTP calls: 14362. Clean and integrity-failure recalculation both passed. The H2 database is in-memory; persistence refers to retrieval within the run. The comparison excludes documented server-owned metadata/narrative and normalizes security-label ordering; it is not byte-identical raw JSON.

## Subsequent release audit (reported by investigator, 14 December 2026)

A Linux execution (Python 3.13.18) reportedly reproduced the reference and robustness results and passed 88/88 tests after generating the missing outputs/fhir tree. The release auditor found four wrapper tests failed before generation; the instructions below now generate the tree first. This is an investigator-reported second-environment check, not an independent investigator replication or a new test execution during this packaging update. The retrospective Mac environment capture is included in PGO_Final_Environment.txt and requirements-final-mac-freeze.txt.

## Warning register (final official HL7 run)

| Warning | Count |
|---|---:|
| dom-6 missing narrative | 10,145 |
| Part 2 SecurityLabels binding | 499 |
| Consent policy binding | 208 |
| Local restriction-basis CodeSystem resolution | 54 |
| Local security-label binding | 54 |
| Unsupported text/x-python expression | 6 |
| Deprecated other coding | 1 |
| Total | 10,967 |

Information: 553 retired ActUSPrivacyLaw ValueSet references, 3 Parameters source-name notices, 5 extension slice cardinality notices. The restriction-basis definition is loaded but 54 use-site resolution warnings remain; do not claim complete terminology resolution. No warnings are suppressed by this packaging. Example URLs are explicitly permitted by the synthetic validator mode. The earlier baseline, Stage 1 and both pilots are archived under history/hl7; their outcomes are not the final release outcome.

## Reproduction commands (from repository root)

```bash
python3 -m venv .venv-reproduce
source .venv-reproduce/bin/activate
python -m pip install -r requirements-v1.1.0.txt
python scripts/run_reference.py --out reproduction/reference
mkdir -p outputs/fhir
cp -R reproduction/reference/fhir/. outputs/fhir/  # wrapper tests read this path
python -m pytest tests/ -q
python -c 'import json; assert json.load(open("outputs/results/reference_run.json")) == json.load(open("reproduction/reference/results/reference_run.json")); print("PASS: reference results equal")'
python scripts/monte_carlo.py --out reproduction/simulation --reps 4000
python scripts/flip_zone.py --out reproduction/simulation
python scripts/robustness.py --out reproduction/robustness --reps 4000
python scripts/make_architecture_figure.py
python scripts/make_robustness_figure.py --results reproduction/robustness/results/robustness.json --out reproduction/figures
```

Use the HL7 validator 7.0.10 JAR, SHA256 `ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37` (not bundled). Obtain the pinned version from the HL7 FHIR core release repository and verify checksum before running:

```bash
python scripts/run_hl7_validator.py --jar validator_cli.jar --sha256 ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37 --fhir reproduction/reference/fhir --tx https://tx.fhir.org --synthetic-example-urls --out reproduction/hl7
PGO_RUN_OUT=reproduction/reference HAPI_PRESERVE_PROVENANCE=1 HAPI_IMAGE=hapiproject/hapi@sha256:55213612779ab3eeec919226b7bad378f0061ade823393a61d7dd46dd5087a3d bash scripts/run_hapi_roundtrip.sh
```

HAPI script creates its own .venv-roundtrip; start Docker first. Use a new reproduction directory for subsequent runs. Validator terminologies may change over time even with the pinned JAR. Do not claim identical warning totals under an altered terminology service/cache. Check `sha256sum -c SHA256SUMS.txt` (Linux) or `shasum -a 256 -c SHA256SUMS.txt` (macOS) before making changes.

Manuscript figure assets: the corrected architecture schematic and RGB threshold image are included alongside the r6 robustness figure. The drawing script reproduces the schematic; the threshold image is an RGB conversion of the previously archived figure.

# Policy-governed observability for behavioral health quality measurement

## v1.1.0 — frozen research release candidate (14 December 2026)

Executable FHIR R4 reference design and synthetic evaluation. All data and policy parameters are illustrative. Not an official NCQA/CMS measure, production implementation, legal determination or clinical validation. Publication, DOI assignment and final manuscript review are not part of this archive verification.

The fixed claims denominator contains 1,413 synthetic discharge episodes. Tier 0 uses visible follow-up; Tier 1 is a diagnostic registry-only range, not a valid bound; Tier 2 uses governed broker counts and conditional connected-source bounds. The estimator is not novel: Manski bounds with the same counts are algebraically identical. The contribution is the governed evidence architecture and integrity-aware reporting.

## Evidence at a glance

- Regression suite: 88/88 passed on the investigator's Mac (recorded execution, not rerun during packaging).
- Local validation: 10,253 calls, zero errors and unresolved references.
- Official HL7 validator 7.0.10, R4 4.0.1: 10,148/10,148 files reconciled, zero errors/fatal; 10,967 warnings and 561 information messages. Explicit synthetic example-URL mode; not strict production conformance.
- HAPI FHIR 8.10.0: nine of nine checks passed, 10,140 distinct resources, 10,145 writes; 225 raw security-label ordering differences, zero substantive differences under the recorded normalization. Historical Consent targets preserved using documented HAPI-specific transport adaptation.
- Original and integrated reference result JSON objects are exactly equal.

## Locate the evidence

| Work package | Files |
|---|---|
| WP0 reference and original simulations | `outputs/results/` and `outputs/figures/` |
| WP1 final dataset | `v110_outputs/wp1_stage2_reference/fhir/` |
| WP1 final official validator | `v110_outputs/hl7_stage2_final/` |
| WP2 final HAPI evidence | `v110_outputs/wp1_stage2_reference/results/hapi_roundtrip_20261214T155426Z/` |
| WP3/WP4 robustness and comparisons | `v110_outputs/results/robustness.json` and `.md` |
| Earlier evidence and documentation | `history/`, and earlier HAPI run folders under `outputs/results/` |

`outputs/results/` contains historical baseline artifacts, not the final FHIR dataset. The final dataset is under `v110_outputs/wp1_stage2_reference/fhir/`. The duplicated flattened validator inputs are excluded; they can be reconstructed by the wrapper. `history/` is archival and not the source of current run instructions. The original README there contains the detailed design and pseudocode as of the earlier version.

## Reproduce in a clean extraction

See `VERIFICATION.md` for pinned commands, `ENVIRONMENT_MANIFEST.json` for provenance and `FEATURE_STATUS.md` for scope. Use new output directories; never overwrite archived evidence. `SHA256SUMS.txt` verifies the contents of this package. The validator JAR and Docker image must be obtained separately. Internet access is required for the terminology server.

## Scientific limits

Bounds target exchange-connected sources and depend on enumeration, truthful counts and correct deduplication. The HIE consent-state check addresses version identity and detects failures retrospectively; it does not establish correct policy content or prevent disclosure. Unknown tokens widen bounds; integrity flags withhold the point estimate. Small-cell suppression does not protect repeated/differencing releases. Static HMAC keys and policy mappings are synthetic examples only. Python Measure criteria are not independently executable by a generic FHIR/CQL engine. HAPI tests demonstrate one configured server, not production durability or universal portability. See the warning register in `VERIFICATION.md`.

## Citation and license

Use `CITATION.cff` after confirming the actual release date/DOI. Code MIT; synthetic data, results and figures CC BY 4.0, as stated in LICENSE (including author-created material under `v110_outputs/`). No v1.1.0 DOI has been assigned here. The public candidate includes narrowly redacted evidence copies; see `PUBLICATION_REDACTIONS.json` for the affected paths and before/after hashes. Retain the unredacted r7 archive privately.

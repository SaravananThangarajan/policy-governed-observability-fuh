# Feature status (v1.1.0 candidate, 14 Dec 2026)

Levels: S = simulated only (pgo/robust.py) · I = implemented in the executable FHIR pipeline · T = internally tested end to end (synthetic) · V = validated against the official HL7 R4 validator · X = tested on an independent external FHIR server

| Feature | S | I | T | V | X |
|---|---|---|---|---|---|
| PDP/PEP with silent denial, AuditEvents, Provenance | | ✓ | ✓ | pending | pending |
| Honest broker, HMAC tokens, deduplication, small-cell suppression | ✓ | ✓ | ✓ | pending | pending |
| Broker token-list check (unknown tokens flagged, widen, point withheld) | ✓ | ✓ | ✓ | pending | pending |
| Affirmative consent-state evidence in every AuditEvent + broker check reconciled per expected query (stale / missing / contradictory / no evidence) | ✓ | ✓ | ✓ | pending | pending |
| Integrity-aware MeasureReport (status, exact disjoint integrity-unresolved stratum, unknown counts where not exact, measure-integrity extension) | | ✓ | ✓ | pending | persistence and recalculation pending |
| Small-cell suppression of integrity flag counts | | ✓ | ✓ | n/a | n/a |
| Holder misclassification (false positives / negatives) | ✓ | | | | |
| Identity mismatch at broker | ✓ | | | | |
| Technical (non-connected) gap | ✓ | ✓ (one practice) | ✓ | | |
| Outcome-dependent opt-out (s) | ✓ | | | | |
| Prevention of unauthorized disclosure | — | — | — | — | — |

Prevention vs detection: the safeguards DETECT integrity failures after the measurement queries and stop affected outcomes being reported as established negatives. They do not PREVENT a holder from disclosing a record whose opt-out it never received; prevention requires correct consent propagation and enforcement at the holder before release.

Scope of the consent-state check: HIE patient-level opt-out consent only (not 42 CFR Part 2 consents or self-pay restrictions), and version IDENTITY only: it verifies which consent version a holder held, not the policy content or that the holder executed it correctly.

Small-cell suppression applies to released counts, including integrity flag counts. It is arithmetic protection for single releases, not comprehensive privacy protection: repeated, combined or differencing releases are not protected.

Integrity "widening units" are a conservative allowance added to the upper bound, not a population count. Unknown-token allowances cannot be mapped to episodes and never appear as a stratum count.

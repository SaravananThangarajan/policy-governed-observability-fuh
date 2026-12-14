# WP3 robustness and WP4 comparator/ablation results (v1.1.0 candidate)

Seed 20261214; 4,000 paired replicates per setting (common random numbers); N = 1,413; generating rate 55%; 8% opt-out (s = 0.9 unless varied); reference location structure incl. 15% non-connected practice. Error rates are stress-test settings, not prevalence estimates.
Pairing: settings that vary only a failure or safeguard run on IDENTICAL replicate worlds. Settings that vary a generating parameter (E4 outcome ratio s, E5 technical gap) share common random numbers but realize different worlds.
Coverage = share of replicates whose bounds contain the truth. The s = 1 point estimate is withheld in replicates with an integrity flag; its error is averaged over the remaining replicates.

Point error is averaged over replicates that retained a point estimate; the exact retained/withheld replicate counts are shown. Widening flags (unknown tokens; consent findings on open episodes) are shown separately from permissive findings (opt-out missing at holder: flagged, no widening).

| Experiment | Setting | Coverage, connected truth | Coverage, all-source truth | Lower bound above truth | Upper bound below truth | s=1 error (pp) | Point retained / withheld (reps) | Width (pp) | Widening flags: consent episodes / unknown tokens | Permissive flags: missing opt-out |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | no failure | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E1_identity_mismatch | 0% mismatch | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E1_identity_mismatch | 1% mismatch | 100.0% | 0.1% | 0.0% | 0.0% | +0.37 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E1_identity_mismatch | 5% mismatch | 100.0% | 0.1% | 0.0% | 0.0% | +0.34 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E1_identity_mismatch | 10% mismatch | 100.0% | 0.1% | 0.0% | 0.0% | +0.31 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E1_stale_key | Part 2 holder stale key, key check on | 100.0% | 0.1% | 0.0% | 0.0% | — | 0 / 4,000 | 12.76 | 0.0 / 68.3 | 0.0 |
| E1_stale_key | Part 2 holder stale key, key check off | 37.8% | 0.0% | 0.0% | 62.2% | -4.81 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_negative | FN 0% | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_negative | FN 1% | 100.0% | 0.1% | 0.0% | 0.0% | +0.31 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_negative | FN 5% | 100.0% | 0.1% | 0.0% | 0.0% | +0.04 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_negative | FN 10% | 100.0% | 0.0% | 0.0% | 0.0% | -0.31 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_positive | FP 0% | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_positive | FP 1% | 100.0% | 1.0% | 0.0% | 0.0% | +0.83 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_positive | FP 5% | 99.3% | 33.7% | 0.7% | 0.0% | +2.62 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_false_positive | FP 10% | 20.5% | 94.0% | 79.5% | 0.0% | +4.86 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_combined_errors | FN 1% + FP 1% | 100.0% | 0.9% | 0.0% | 0.0% | +0.77 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_combined_errors | FN 5% + FP 5% | 99.7% | 22.8% | 0.4% | 0.0% | +2.27 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E2_holder_combined_errors | FN 10% + FP 10% | 51.5% | 83.1% | 48.4% | 0.0% | +4.17 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E3_stale_consent | stale 0%, version check on | 100.0% | 0.0% | 0.0% | 0.0% | +0.31 | 4,000 / 0 | 6.39 | 0.0 / 0.0 | 0.0 |
| E3_stale_consent | stale 0%, version check off | 100.0% | 0.0% | 0.0% | 0.0% | +0.31 | 4,000 / 0 | 6.39 | 0.0 / 0.0 | 0.0 |
| E3_stale_consent | stale 25%, version check on | 100.0% | 0.0% | 0.0% | 0.0% | +0.20 | 29 / 3,971 | 6.79 | 5.7 / 0.0 | 0.0 |
| E3_stale_consent | stale 25%, version check off | 100.0% | 0.0% | 0.0% | 0.0% | +0.12 | 4,000 / 0 | 6.39 | 0.0 / 0.0 | 0.0 |
| E3_stale_consent | stale 50%, version check on | 100.0% | 0.0% | 0.0% | 0.0% | — | 0 / 4,000 | 7.19 | 11.4 / 0.0 | 0.0 |
| E3_stale_consent | stale 50%, version check off | 100.0% | 0.0% | 0.0% | 0.0% | -0.07 | 4,000 / 0 | 6.39 | 0.0 / 0.0 | 0.0 |
| E3_stale_consent | stale 100%, version check on | 100.0% | 0.1% | 0.0% | 0.0% | — | 0 / 4,000 | 7.99 | 22.6 / 0.0 | 0.0 |
| E3_stale_consent | stale 100%, version check off | 100.0% | 0.0% | 0.0% | 0.0% | -0.44 | 4,000 / 0 | 6.39 | 0.0 / 0.0 | 0.0 |
| E3b_audit_evidence_coverage | evidence for 100% of queries | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E3b_audit_evidence_coverage | evidence for 99% of queries | 100.0% | 1.1% | 0.0% | 0.0% | — | 0 / 4,000 | 8.47 | 6.8 / 0.0 | 0.0 |
| E3b_audit_evidence_coverage | evidence for 95% of queries | 100.0% | 45.8% | 0.0% | 0.0% | — | 0 / 4,000 | 10.36 | 33.6 / 0.0 | 0.0 |
| E3b_audit_evidence_coverage | evidence for 80% of queries | 100.0% | 100.0% | 0.0% | 0.0% | — | 0 / 4,000 | 17.48 | 134.2 / 0.0 | 0.0 |
| E3c_missing_optout_at_holder | missing 0%, consent-state check on | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E3c_missing_optout_at_holder | missing 0%, consent-state check off | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E3c_missing_optout_at_holder | missing 10%, consent-state check on | 100.0% | 0.1% | 0.0% | 0.0% | — | 0 / 4,000 | 7.69 | 0.0 / 0.0 | 11.4 |
| E3c_missing_optout_at_holder | missing 10%, consent-state check off | 100.0% | 0.1% | 0.0% | 0.0% | +0.71 | 4,000 / 0 | 7.69 | 0.0 / 0.0 | 0.0 |
| E3c_missing_optout_at_holder | missing 25%, consent-state check on | 100.0% | 0.1% | 0.0% | 0.0% | — | 0 / 4,000 | 7.24 | 0.0 / 0.0 | 28.3 |
| E3c_missing_optout_at_holder | missing 25%, consent-state check off | 100.0% | 0.1% | 0.0% | 0.0% | +1.19 | 4,000 / 0 | 7.24 | 0.0 / 0.0 | 0.0 |
| E3c_missing_optout_at_holder | missing 50%, consent-state check on | 100.0% | 0.1% | 0.0% | 0.0% | — | 0 / 4,000 | 6.49 | 0.0 / 0.0 | 56.5 |
| E3c_missing_optout_at_holder | missing 50%, consent-state check off | 100.0% | 0.1% | 0.0% | 0.0% | +2.00 | 4,000 / 0 | 6.49 | 0.0 / 0.0 | 0.0 |
| E4_outcome_dependent_optout | s = 0.5 | 100.0% | 14.7% | 0.0% | 0.0% | +2.00 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E4_outcome_dependent_optout | s = 0.7 | 100.0% | 2.7% | 0.0% | 0.0% | +1.18 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E4_outcome_dependent_optout | s = 0.9 | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E4_outcome_dependent_optout | s = 1.0 | 100.0% | 0.1% | 0.0% | 0.0% | -0.00 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E4_outcome_dependent_optout | s = 1.2 | 100.0% | 0.0% | 0.0% | 0.0% | -0.76 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E4_outcome_dependent_optout | s = 1.5 | 100.0% | 0.0% | 0.0% | 0.0% | -1.85 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E5_technical_gap | gap 0% | 100.0% | 100.0% | 0.0% | 0.0% | +0.44 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E5_technical_gap | gap 5% | 100.0% | 99.9% | 0.0% | 0.0% | +0.42 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E5_technical_gap | gap 15% | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| E5_technical_gap | gap 30% | 100.0% | 0.0% | 0.0% | 0.0% | +0.33 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| WP4 ablation | with token-list (key) check | 100.0% | 0.0% | 0.0% | 0.0% | — | 0 / 4,000 | 12.01 | 11.4 / 68.8 | 0.0 |
| WP4 ablation | without token-list (key) check | 18.3% | 0.0% | 0.0% | 81.7% | — | 0 / 4,000 | 7.19 | 11.4 / 0.0 | 0.0 |
| WP4 ablation | with consent-state check | 100.0% | 0.0% | 0.0% | 0.0% | — | 0 / 4,000 | 12.01 | 11.4 / 68.8 | 0.0 |
| WP4 ablation | without consent-state check | 100.0% | 0.0% | 0.0% | 0.0% | — | 0 / 4,000 | 11.20 | 0.0 / 68.8 | 0.0 |
| WP4 ablation | with consent-state check, permissive failure (missing opt-out 25%) | 100.0% | 0.1% | 0.0% | 0.0% | — | 0 / 4,000 | 7.24 | 0.0 / 0.0 | 28.3 |
| WP4 ablation | without consent-state check, permissive failure (missing opt-out 25%) | 100.0% | 0.1% | 0.0% | 0.0% | +1.19 | 4,000 / 0 | 7.24 | 0.0 / 0.0 | 0.0 |
| WP4 ablation | with cross-holder deduplication (no injected failure) | 100.0% | 0.1% | 0.0% | 0.0% | +0.38 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |
| WP4 ablation | without cross-holder deduplication (no injected failure) | 100.0% | 0.2% | 0.0% | 0.0% | +0.44 | 4,000 / 0 | 7.99 | 0.0 / 0.0 | 0.0 |

## WP4 ablations: paired differences (with minus without; same replicate worlds)

| Element | Coverage difference (pp) ± Monte Carlo SE | Width difference (pp) ± Monte Carlo SE | Point retained/withheld reps (with; without) | s=1 error with / without (pp) |
|---|---|---|---|---|
| token-list (key) check | +81.67 ± 0.61 | +4.82 ± 0.01 | 0/4000; 0/4000 | — / — |
| consent-state check | +0.00 ± 0.00 | +0.80 ± 0.00 | 0/4000; 0/4000 | — / — |
| consent-state check, permissive failure (missing opt-out 25%) | +0.00 ± 0.00 | +0.00 ± 0.00 | 0/4000; 4000/0 | — / +1.19 |
| cross-holder deduplication (no injected failure) | +0.00 ± 0.00 | -0.00 ± 0.00 | 4000/0; 4000/0 | +0.38 / +0.44 |

Deduplication: no change in connected-source coverage in this simulated world (few episodes have withheld visits at two holders); it shifts the s = 1 point estimate slightly (see last column). Monte Carlo SEs describe simulation precision, not clinical uncertainty.

## Governance metrics (selected)

| Setting | Restricted episodes disclosed (mean) | Disclosed but undetected (mean) | Patients flagged missing (mean) |
|---|---|---|---|
| missing 0%, consent-state check on | 0.0 | 0.0 | 0.0 |
| missing 0%, consent-state check off | 0.0 | 0.0 | 0.0 |
| missing 10%, consent-state check on | 4.2 | 0.0 | 11.4 |
| missing 10%, consent-state check off | 4.2 | 4.2 | 0.0 |
| missing 25%, consent-state check on | 10.5 | 0.0 | 28.3 |
| missing 25%, consent-state check off | 10.5 | 10.5 | 0.0 |
| missing 50%, consent-state check on | 21.1 | 0.0 | 56.5 |
| missing 50%, consent-state check off | 21.1 | 21.1 | 0.0 |

| Identity mismatch | Share of credited episodes attributed to the wrong episode |
|---|---|
| 0% mismatch | 0.0% |
| 1% mismatch | 0.9% |
| 5% mismatch | 4.5% |
| 10% mismatch | 9.0% |

## WP4 comparators (baseline world)

| Method | Mean width (pp) | Coverage of connected truth |
|---|---|---|
| Conventional point (Tier 0) | point; mean error -9.85 pp | 0.0% |
| Registry-only range (Tier 1) | 7.99 | 1.8% |
| Manski, all unobserved episodes treated as missing | 61.87 | 100.0% |
| Manski given the broker's counts (= proposed bounds) | 7.99 | 100.0% |

Same inputs give the same algebra: the contribution is how the counts are obtained (governed, deduplicated, provenance-checked), not a new estimator.

Scope: these results come from the episode-level simulation in pgo/robust.py. Its consent detection models the evidence a broker actually has (consent-state records in holder AuditEvents; absent evidence is treated as unknown and widens). The token-list and consent-state safeguards are also implemented in the executable FHIR pipeline and tested end to end through MeasureReport generation and validation (tests/test_safeguards_pipeline.py). Holder misclassification, identity mismatch, deduplication and technical-gap scenarios are simulated only. Detection is retrospective: it cannot undo a disclosure that already occurred.

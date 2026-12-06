# Independent verification record

Date: 4 December 2026. Run from a clean extraction of
`JAMIA_Open_Verified_Code_and_Manuscript_Final_2026-12-04.zip`.

## Environment

Python 3.13.18, fhir.resources 7.0.0, numpy 2.5.3, matplotlib 3.11.2, pytest 9.1.1.
These differ from the pins in `requirements.txt` (fhir.resources 7.1.0, numpy 2.3.5,
matplotlib 3.10.8, pytest 9.2.0). All numerical outputs below were still byte-identical,
so the results do not depend on those version differences.

## Tests

`python -m pytest -v tests` collected and passed **37 of 37** tests, including the two
threshold regression tests (`test_expected_flip_zone_thresholds`,
`test_no_optout_no_withholding_has_zero_category_flip`).

## Regenerated outputs compared byte for byte with the shipped files

| Output | Result |
|---|---|
| `results/reference_run.json`, `reference_run.md` | identical |
| `results/validation.json` | identical |
| `results/monte_carlo.json` | identical |
| `results/flip_zone.json` | identical |
| `results/flip_zone.csv` | identical (after the script fix below) |
| `walkthrough.md` | identical |
| All 23 FHIR files under `outputs/fhir/` (10,142 resources) | identical |
| PNG/PDF figures | same data; pixel rendering differs slightly under matplotlib 3.11.2 |

## Fix made in this pass

`scripts/flip_zone.py` previously wrote only `flip_zone.json` and `fig_flip_zone.*`. The
shipped `flip_zone.csv` and `supplement_figure_S1_parameter_selected.*` were not produced
by any script in the package. The script now writes the CSV (same grid as the JSON, same
line endings) and publishes Supplementary Figure S1 by copying `fig_band_misclassification.*`,
which `scripts/monte_carlo.py` generates. Run `monte_carlo.py` before `flip_zone.py`.

## Manuscript and response-letter numbers checked against regenerated outputs

Reference run: 553/1,413; K = 98; q = 107; bounds 46.07%–53.64%; connected truth 49.75%;
all-source truth 55.41%; encounter-time 559 / 100 / 87.

Monte Carlo: paired error −4.00 (−5.02 to −2.97) and −10.67 (−12.38 to −9.13); broker
+0.45 (−0.30 to +1.22); sampling range −2.56 to +2.68; coverage 1% / 100% / 0.1%.

Threshold sweep (seed 20261204): 42% 72.90 / 3.08; 47% 0.20 / 0.00; 62% 91.22 / 3.05;
68% 0.90 / 0.00; at the cut points 40% → 12.97 and 60% → 14.57 (broker); below-cut band
36% 0.07 / 0.33, 37% 1.05 / 1.73, 56% 0.20 / 0.25, 57% 1.27 / 2.17, 58% 6.62 / 6.80.
Crossing windows 40.0%–43.13% and 60.0%–64.70% (ratio 0.927419).

All values in both Word documents match. A separate sweep on a different seed (99)
reproduced every reported value within Monte Carlo error.

## Word documents

The manuscript embeds the equation, `fig_bias_vs_noise.png` (Figure 1) and
`fig_flip_zone.png` (Figure 2), each byte-identical to the package files. No
author-confirmation placeholders remain in either document.

## Not verified here

Official HL7 Java R4 profile and terminology validation; a live FHIR server round trip;
legal authority for holder-side counting and aggregate release. The manuscript states
all three as open.

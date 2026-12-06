# Policy-governed observability for FUH: FHIR R4 reference implementation

Reference implementation and evaluation supporting the revised manuscript
*Policy-Governed Observability and Denominator Integrity in Behavioral Health Quality
Measurement: An Executable FHIR R4 Reference Design and Synthetic Evaluation*
(manuscript under review).

All data are synthetic. All prevalence parameters are illustrative, chosen to exercise
every mechanism, not to estimate real-world rates.

## What this demonstrates

A simulated health plan computes a **simplified FUH-AD-inspired 30-day follow-up**
measure from clinical data exchanged through a simulated HIE. The denominator
is fixed from its own claims (Regime B). Follow-up visits sit at four holders, each
behind a Policy Enforcement Point that calls an automated Policy Decision Point:

| Holder | Mechanism exercised |
|---|---|
| Riverside General Hospital | none (inpatient index stays, some outpatient follow-up) |
| Harbor CMHC | HIPAA §164.522(a)(1)(vi) self-pay restriction on some visits (record-level) |
| Northside Integrated Recovery Clinic | 42 CFR Part 2 program: disclosable only with a Part 2 TPO consent (record-level) |
| Lakeview Psychotherapy Group | not exchange-connected (technical, not policy) |
| Granite Regional HIE | consent registry: patient-level opt-outs, incl. mid-period and revoked; honest broker |

Three reporting tiers are computed and compared with the oracle truth:

- **Tier 0, naive.** What the measure engine sees. Under privacy-preserving silent denial,
  a withheld visit is indistinguishable from no visit, so it is booked as a non-event.
- **Tier 1, measurer-side diagnostic range.** Uses only the registry count of
  patient-level restricted episodes. Reported to show that it is *not* a valid bound:
  it misses record-level withholding entirely.
- **Tier 2, honest broker.** Holders evaluate the numerator locally for episodes the
  measurer could not close and return keyed HMAC tokens with the PDP rule that withheld
  them. The broker unions tokens across holders, applies small-cell suppression (1-10),
  and releases counts only. If cause-specific counts require suppression, the
  public output omits exact K and the s=1 point estimate, providing only a
  conservative released range. Record-level withholding is corrected exactly within
  the defined synthetic connected-source universe; patient-level
  opt-outs are bounded (default) or, if policy permits holder evaluation, also exact.
  All Tier 2 results target **exchange-connected** performance and are conditional on
  complete enumeration at connected sources, correct deduplication and truthful counts.
  They are not bounds on all-source performance.

## Results

### Reference run (N = 1,413 entirely synthetic index discharges)

| | Rate |
|---|---|
| True rate, all sources | 55.4% |
| True rate, exchange-connected sources | 49.8% |
| Tier 0 reported (query-time consent) | 39.1% (below an illustrative 40% cut point) |
| Tier 1 diagnostic range | 39.1% to 46.7% (excludes the true connected-source rate) |
| Tier 2 conditional connected-source bounds, K = 98 | 46.1% to 53.6% |
| Tier 2 at s = 1; over s in [0.7, 1.3] | 49.8%; 48.7% to 51.0% |
| Tier 2 with patient-level episodes evaluated by holders | 49.8%, equal to the connected-source truth |

Full table, both consent-evaluation modes: `outputs/results/reference_run.md`.
10,247 local structural validation calls covered 10,142 emitted FHIR JSON
objects (latest consent versions checked twice), with zero errors and zero
unresolved in-memory references. A separate `fhirkit-rs` R4 structural check
also found zero issues across all 10,142 emitted objects. Neither check proves
official R4 StructureDefinition snapshot conformance, terminology correctness,
or authenticated exchange-server interoperability.

### Monte Carlo (4,000 replicates per scenario; `outputs/results/monte_carlo.json`)

Patient-level opt-out 8% of episodes (s = 0.9); record-level withholding swept 0-30%;
no technical gap, so only policy effects are present.

- **Paired policy error, separately from sampling noise.** At N = 1,413,
  patient-level opt-out alone shifts Tier 0 by −4.00 points relative to each
  replicate's realized source-complete outcome (central 95% paired errors:
  −5.02 to −2.97). With 15% record withholding, the mean is −10.67 points
  (−12.38 to −9.13), versus +0.45 (−0.30 to +1.22) for broker-assisted s=1.
  Separately, 95% of sampling-only deviations of realized truth from the 55%
  generating probability fall between −2.56 and +2.68 points at N=1,413.
- **Category errors at illustrative 40% and 60% cut points.** These cut points are not
  verified thresholds of any payment program; confirm the contract in force before
  attaching a program name to them.
  - With a 63% generating probability, N=1,413, and 8% opt-out alone, the
    Tier 0 category disagrees with the **same replicate's realized true category**
    87.85% of the time; the broker-assisted s=1 category disagrees 0.625%.
  - With a 45% generating probability and N=1,413, Tier 0 category disagreement
    is 51.58% at 5% record withholding and 92.78% at 10%; broker assisted
    disagreements are 0.025% and 0%, respectively (4,000 replicates).
  - These are simulated category discrepancies, not payer penalties, verified
    MassHealth bands, or population error probabilities estimated from data.
- **Bounds validity (reference structure incl. 15% of visits at a non-connected practice).**
  Tier 2 bounds contained the connected-source truth in 100% of replicates; the Tier 1
  range in 1%; Tier 2 bounds contained the all-source truth in only 0.1%. Policy-governed
  observability metadata corrects policy restriction only. Network non-participation
  must be reported separately; it is not a consent problem.

Figures: `outputs/figures/fig_bias_vs_noise.(png|pdf)`,
`outputs/figures/fig_band_misclassification.(png|pdf)`.

## The Policy Decision Point

Automated and deterministic, implemented in `pgo/pdp.py`. It never reads clinical
content beyond security labels and dates. First matching rule decides.

```
function PDP(R = (S, A, O, P, D, T), resource, Cst_hie, Cst_part2, J):
    instant ← T                         if J.mode = query-time
              resource.period.start     if J.mode = encounter-time
    if O ∉ J.trusted_organizations:                         return Deny  (J1)
    if A ∉ J.allowed_actors[O] when an allowlist is configured: return Deny (J1)
    if resource.subject ≠ S or resource.type ≠ D:           return Deny  (J1)
    if instant is malformed:                                return Deny  (J0)
    c ← version of Cst_hie in force at instant              # handles revocation (v2)
    if c exists and c.provision.type = deny:                return Deny  (J2, ref c)
    if c history is inconsistent or versions missing:      return Deny (J0)
    if "42CFRPart2" ∈ resource.meta.security:
        # FHIR R4: purposes listed in ONE provision must ALL apply. A TPO consent is
        # a base deny with one nested permit per purpose (TREAT, HPAYMT, HOPERAT).
        permitted ← ∃ nested permit q in Cst_part2 (active, effective,
                     for subject S) such that every
                    listed purpose in q subsumes P   # HQUALIMP is a child of HOPERAT
        if not permitted:                                   return Deny  (J3)
    if a restricted label has no recognized governing basis: return Deny  (J0)
    if "hipaa-selfpay-restriction" ∈ resource.meta.security
       and type(O) = payer and P ∈ {HPAYMT, HOPERAT, HQUALIMP}: return Deny (J4)
    if P ∉ TPO:                                             return Deny  (J5)
    return Permit (J5)

function PEP_search(R, query):           # in pgo/server.py
    candidates ← resources matching query
    for r in candidates: d[r] ← PDP(R, r, ...)
    write AuditEvent: agent.policy = J|version; per-resource entity with
        detail "Permit|Deny:<rule>", securityLabel, and the Consent/_history/v relied on
    return searchset of {r : d[r] = Permit}      # silent mode: denials leave no trace
```

`J.mode` is the dynamic-consent choice. Query-time applies the consent in force when the
measure is computed (an opt-out filed after a visit hides it retroactively; a revoked
opt-out exposes it). Encounter-time applies the consent in force when care occurred.
Both are run; the walkthrough shows a case where each changes the decision.

## FHIR artifacts

| Path | Content |
|---|---|
| `outputs/fhir/holders/*.ndjson` | Encounters (with `meta.security` labels) and Part 2 consents per holder |
| `outputs/fhir/consents_hie_registry_all_versions.ndjson` | HIE opt-out Consents, all versions |
| `outputs/fhir/provenance.ndjson` | Provenance for every Consent version (CREATE/UPDATE) |
| `outputs/fhir/audit/*.ndjson` | One AuditEvent per measurer query, with per-resource PDP decisions |
| `outputs/fhir/broker/*.json` | Holder-to-broker Parameters (HMAC tokens + basis) |
| `outputs/fhir/measurereports/*.json` | Tier 0 and Tier 2 MeasureReports |
| `outputs/fhir/structuredefinitions/*.json` | The two extensions |
| `outputs/walkthrough.md` | Eight worked cases built from the actual run |

**MeasureReport design.** Standard group populations and `measureScore` are left as the
specification computes them from available data. Observability is carried in a
**stratifier on ascertainment status** (observed-met / policy-withheld-met /
policy-restricted-unascertained / no-qualifying-evidence; strata partition the
denominator) and two complex extensions on `MeasureReport.group`:
`policy-governed-observability` (policy-set version, evaluation mode, consent snapshot,
patient-level observability c, K and K by PDP basis with suppression flags, broker, scope
note) and `policy-adjusted-score` (lower/upper bounds, value at s = 1, sensitivity
interval, stated assumption). The formal denominator-exclusion population is never used.

## Reproduce

```bash
pip install -r requirements.txt
python scripts/run_reference.py          # FHIR pipeline, validation, walkthrough (~5 s)
python scripts/monte_carlo.py            # sweeps and figures (~1 min)
python -m pytest -q tests                # 37 test cases (includes two threshold checks)
pip install -r requirements-validate.txt # optional independent R4 structural check
python scripts/validate_r4_independent.py
python scripts/load_to_fhir_server.py --base https://hapi.fhir.org/baseR4   # optional
```

Seeds are fixed; all numbers and FHIR outputs are reproducible exactly.

Tests cover each PDP rule (including modeled R4 multi-purpose semantics and fail-closed consent
history), both consent-evaluation modes and revocation, cross-holder deduplication, the FUH
qualifying-visit logic, exact recovery of the connected-source truth when holders evaluate
all open episodes, containment of truth by Tier 2 bounds, the stratum partition, the
Regime A/B closed forms from the original manuscript, and agreement between the FHIR
pipeline (30 seeds) and the vectorized Monte Carlo model.

## Limitations and open questions

- **Synthetic, illustrative parameters.** Opt-out share, Part 2 consent coverage,
  self-pay restriction share, and location mix are not estimates. Empirical calibration
  needs an HIE, Medicaid agency or health system partner.
- **Simplified FUH logic.** Illustrative value-set subsets; no denominator exclusions;
  follow-up 1-30 days after discharge. Not a certified CQL implementation.
- **Validation.** Structural validation used `fhir.resources` R4B models as a
  local approximation plus selected code and reference checks, **and** independent
  `fhirkit-rs` models for R4 structure. This is not the official HL7 R4 profile,
  terminology, or reference resolver. The official validator could not be
  fetched in the build environment; run it before making a conformance claim:
  `java -jar validator_cli.jar outputs/fhir/measurereports/*.json -version 4.0.1 -ig outputs/fhir/structuredefinitions`.
- **Part 2 purpose coverage.** The prototype models HQUALIMP as covered by
  HOPERAT for its illustrative purpose check. It does not prove that this
  purpose-of-use mapping is correct under a specific implementation guide or
  that a health plan's measure computation is legally authorized. The mapping
  is a configurable table (`pdp.SUBSUMES`) requiring expert review.
- **Dynamic consent.** Encounter-time evaluation is a historical sensitivity analysis,
  not authority for a later disclosure; the controlling time is a governance decision.
- **Broker linkage.** All holders tokenize under one shared key per measurement
  cycle, which is what makes cross-holder deduplication work (tested). Holders learn which
  of their own patients have open episodes; replay, enumeration and membership-inference
  threats need formal threat modeling before use.
- **Self-pay restriction label.** No dedicated HL7 security-label code was assumed; a
  local code is used. Check the current HL7 security-label vocabulary.
- **Legal question the paper must state, not answer.** Whether a holder may evaluate
  restricted records locally to produce an aggregate count is a use of those records.
  For Part 2 records under the 2024 rule and for HIPAA-restricted items this is arguable,
  not settled; for patient-level HIE opt-outs it is the reason holder evaluation is off
  by default.
- **Honest broker key.** The HMAC key in code is a demo constant shared by all
  participating holders. Any production protocol would need secure, authorized
  broker-controlled key distribution and rotation. Distinct per-holder keys
  would not support the current cross-holder deduplication.
- **Small-cell suppression.** The revised simulation suppresses a total when
  the published component counts would permit direct subtraction of a hidden
  small cause-specific cell. No exact K or s=1 point leaks through a parallel
  public report field when suppression applies. Internal synthetic holder-to-broker
  token data are reproducibility artifacts **not public broker release outputs**.
  No protection is proven against differencing across repeated queries or attacks
  using external background information.
- **Not modeled.** Clustering of episodes within patients in the Monte Carlo (the FHIR
  pipeline includes readmissions); consent changes during the measurement period other
  than opt-out timing and revocation; technical missingness beyond one non-connected source.


## Threshold-proximity sensitivity (revision, December 2026)

Run `python scripts/flip_zone.py --out outputs` from the repository root to regenerate
`outputs/results/flip_zone.{json,csv}` and `outputs/figures/fig_flip_zone.{png,pdf}`. Run
`scripts/monte_carlo.py` first: `flip_zone.py` also publishes its withholding-sweep figure
as `supplement_figure_S1_parameter_selected.{png,pdf}`.
The additional sweep covers 33 generating outcome rates (35%-50% and 55%-71% in
1-point increments), each with 4,000 synthetic replicates at N=1,413. It compares
each reported score with the same replicate's realized outcome, not solely with
the generating parameter. With 8% opt-out and outcome ratio s=0.9 and no extra
record-level withholding, the mean score is attenuated by factor
(1-0.08)/(1-0.08+0.08*0.9)=0.927419; the expected downward crossing regions
for hypothetical 40% and 60% thresholds extend to 43.13% and 64.70%,
respectively. These are *expected-rate crossing regions*, not exact finite-sample
probabilities or estimates of actual plans at risk. The previously selected
45%/63% rate-by-withholding plot is retained as Supplementary Figure S1.

The demonstration's static HMAC key is illustrative only. It must not be
repurposed for real patient data or released as a usable secret in a production
workflow. Formal HL7 R4 terminology/profile validation and any real authorization
for local count processing and disclosure remain outside this study.


### Verification status (December 4, 2026)

The previous project version passed 35 tests. Two new threshold regression
tests are present, bringing the expected total to 37 pytest cases. In the
current packaging environment test collection stops before execution because
`fhir.resources==7.1.0` is unavailable; **37/37 has not been demonstrated here**.
The 33-rate sweep completed earlier and the archived JSON and figure are
included. A separate, shorter 2,000-replicate check with an independent seed
confirmed the error direction immediately below each threshold. A complete
run of `pytest`, the historical Monte Carlo command, and official Java R4
validator is a required pre-publication verification step.

The sweep shows that broker-assisted category disagreement can exceed the
conventional measure immediately below either hypothetical cut point
(36–37% and 56–58% under these settings), not only at 57%. The assumed
opt-out ratio s=1 slightly overcorrects when the generator uses s=0.9.
At generating rates 40% and 60%, the archived synthetic broker-assisted
category disagreement is 13.0% and 14.6%, respectively. This is not an
unavoidable statistical floor: an oracle with perfect episode-level outcome
information would not misclassify a replicate.

## Citation and license

Cite the archived release using `CITATION.cff` (GitHub shows a "Cite this repository"
button) or the Zenodo DOI. Code is released under the MIT License; synthetic data,
results and figures under CC BY 4.0. See `LICENSE`.

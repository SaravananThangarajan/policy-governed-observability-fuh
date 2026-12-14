# Reference run: synthetic FUH-AD (30-day), N = 1413 index discharges

All parameters are illustrative. Truth is known because the data are synthetic.

- True rate (all sources): **55.4%**
- True rate reachable at exchange-connected sources: **49.8%** (80 episodes met only at the non-connected practice)

| Evaluation | Tier 0 reported | Tier 1 diagnostic range (not a valid bound) | K released | Tier 2 conditional connected-source bounds | Tier 2 at s = 1 | Tier 2, s in [0.7, 1.3] |
|---|---|---|---|---|---|---|
| query-time\|patient-level-in-K=False | 39.1% | 39.1% - 46.7% | 98 | 46.1% - 53.6% | 49.8% | 48.7% - 51.0% |
| query-time\|patient-level-in-K=True | 39.1% | 39.1% - 46.7% | 150 | 49.8% - 49.8% | 49.8% | n/a |
| encounter-time\|patient-level-in-K=False | 39.6% | 39.6% - 45.7% | 100 | 46.6% - 52.8% | 49.7% | 48.8% - 50.6% |
| encounter-time\|patient-level-in-K=True | 39.6% | 39.6% - 45.7% | 144 | 49.8% - 49.8% | 49.8% | n/a |
| integrity-demo\|query-time\|org-p2-stale-key | 39.1% | 39.1% - 46.7% | 20 | 40.6% - 54.6% | n/a | n/a |

Validation: 10253 structural validation calls, 0 errors, 0 unresolved references.

"""Vectorized stochastic model of the same generative process as cohort.py, for
Monte Carlo at many plan sizes. Validated against the FHIR pipeline in tests.

Per episode: patient-level restriction ~ Bern(pi); follow-up ~ Bern(p * s^pl);
if met, one qualifying visit at a location ~ loc_weights, plus a second visit at
a different location with prob `second`. Each visit at a connected location is
withheld by record-level policy with that location's probability; visits at
non-connected locations are technically unavailable.
"""
from __future__ import annotations

import numpy as np

# Location structure identical to cohort.WorldConfig defaults.
WORLD_LOCS = ("org-hosp", "org-cmhc", "org-p2", "org-priv")
WORLD_WEIGHTS = (0.10, 0.55, 0.20, 0.15)
WORLD_WITHHOLD = (0.0, 0.06, 0.50, 0.0)
WORLD_CONNECTED = (True, True, True, False)


def simulate(N, reps, p, s, pi, weights=WORLD_WEIGHTS, withhold=WORLD_WITHHOLD,
             connected=WORLD_CONNECTED, second=0.15, rng=None, chunk=2000):
    rng = rng or np.random.default_rng()
    w = np.asarray(weights, float) / np.sum(weights)
    wh = np.asarray(withhold, float)
    con = np.asarray(connected, bool)
    L = len(w)
    out = {k: np.empty(reps) for k in ("obs", "K", "n_pl", "met", "met_reach")}
    done = 0
    while done < reps:
        r = min(chunk, reps - done)
        pl = rng.random((r, N)) < pi
        met = rng.random((r, N)) < p * np.where(pl, s, 1.0)
        l1 = rng.choice(L, size=(r, N), p=w)
        has2 = rng.random((r, N)) < second
        off = rng.integers(1, L, size=(r, N))          # uniform over other locations
        l2 = (l1 + off) % L

        def visit(loc, present):
            c = con[loc] & present
            withheld = c & (rng.random((r, N)) < wh[loc])
            return c & ~withheld, withheld          # visible-if-not-pl, withheld

        v1, h1 = visit(l1, met)
        v2, h2 = visit(l2, met & has2)
        reach = met & (con[l1] | (has2 & con[l2]))
        obs = met & ~pl & (v1 | v2)
        K = met & ~pl & ~obs & (h1 | h2)
        sl = slice(done, done + r)
        out["obs"][sl] = obs.sum(1)
        out["K"][sl] = K.sum(1)
        out["n_pl"][sl] = pl.sum(1)
        out["met"][sl] = met.sum(1)
        out["met_reach"][sl] = reach.sum(1)
        done += r
    return out


def estimators(sim, N):
    obs, K, n_pl = sim["obs"], sim["K"], sim["n_pl"]
    tier0 = obs / N
    r_np = (obs + K) / np.maximum(N - n_pl, 1)        # corrected rate, non-restricted
    return {"tier0": tier0, "tier2_s1": r_np,
            "tier2_lo": (obs + K) / N, "tier2_hi": (obs + K + n_pl) / N,
            "truth": sim["met"] / N, "truth_reach": sim["met_reach"] / N}


BANDS = (0.40, 0.60)     # ILLUSTRATIVE cut points; not verified program thresholds


def band(x):
    return np.digitize(x, BANDS)    # 0 below threshold, 1 between, 2 at/above goal

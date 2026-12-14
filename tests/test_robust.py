"""Tests for the v1.1.0 robustness/ablation model (pgo/robust.py)."""
import numpy as np

from pgo import robust, sim


def _mean(x):
    return float(np.mean(x))


def test_no_failure_matches_validated_vectorized_model():
    """With every failure switched off, robust.py reproduces sim.py in distribution."""
    w = robust.World()
    reps = 1500
    a = robust.run(w, robust.Failure(), reps, 1)
    b_raw = sim.simulate(w.N, reps, w.base_p(), w.s, w.pi, rng=np.random.default_rng(2))
    b = sim.estimators(b_raw, w.N)
    for ka, kb in (("tier0", "tier0"), ("lo", "tier2_lo"), ("hi", "tier2_hi"),
                   ("s1", "tier2_s1"), ("truth_reach", "truth_reach")):
        se = np.sqrt(np.var(a[ka]) / reps + np.var(b[kb]) / reps)
        assert abs(_mean(a[ka]) - _mean(b[kb])) < 4 * se, ka


def test_no_failure_bounds_always_contain_connected_truth():
    res = robust.run(robust.World(), robust.Failure(), 400, 3)
    s = robust.summarize(res)
    assert s["cover_connected"] == 1.0
    assert s["share_reps_flagged"] == 0.0


def test_dedup_ablation_never_reduces_K():
    w = robust.World()
    a = robust.run(w, robust.Failure(), 300, 4)
    b = robust.run(w, robust.Failure(dedup=False), 300, 4)
    assert np.all(b["K"] >= a["K"]) and np.any(b["K"] > a["K"])


def test_stale_key_is_flagged_and_bounds_stay_valid_with_key_check():
    f = robust.Failure(stale_key_holder=2)          # Part 2 program
    s = robust.summarize(robust.run(robust.World(), f, 400, 5))
    assert s["mean_flag_unknown_tokens"] > 0
    assert s["cover_connected"] == 1.0


def test_false_positive_holder_counts_can_break_lower_bound():
    f = robust.Failure(holder_fp=0.10)
    s = robust.summarize(robust.run(robust.World(), f, 300, 6))
    assert s["lo_above_truth"] > 0.5


def test_gap_zero_makes_connected_equal_all_source():
    w = robust.with_gap(robust.World(), 0.0)
    res = robust.run(w, robust.Failure(), 200, 7)
    assert np.allclose(res["truth"], res["truth_reach"])


def test_paired_worlds_share_truth_across_settings():
    """Common random numbers: different failure settings see identical worlds."""
    w = robust.World()
    a = robust.run(w, robust.Failure(), 50, 8)
    b = robust.run(w, robust.Failure(holder_fp=0.1, stale_key_holder=2), 50, 8)
    assert np.array_equal(a["truth_reach"], b["truth_reach"])
    assert np.array_equal(a["tier0"], b["tier0"])


def test_point_estimate_withheld_when_flagged_and_bounds_capped():
    f = robust.Failure(stale_key_holder=2, holder_fp=1.0)
    res = robust.run(robust.World(), f, 100, 9)
    assert np.all(np.isnan(res["s1"][res["point_withheld"] == 1]))
    assert np.all(res["hi"] <= 1.0) and np.all(res["lo"] <= res["hi"])


def test_unknown_tokens_add_at_most_one_unit_per_episode():
    w = robust.World()
    base = robust.run(w, robust.Failure(), 200, 10)
    st = robust.run(w, robust.Failure(stale_key_holder=2), 200, 10)
    assert np.all(st["q"] - base["q"] <= st["flag_unknown_tokens"])

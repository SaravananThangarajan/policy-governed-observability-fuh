"""Monte Carlo: paired measurement errors and category disagreement at several
illustrative plan sizes.

Answers Reviewer 2's request for a stochastic analysis in the one place it adds
information: separating systematic, policy-driven shortfall from binomial noise,
and asking when it changes a categorical decision, using ILLUSTRATIVE cut points
at 40% and 60% (not verified payment thresholds of any program).

Usage: python scripts/monte_carlo.py [--out outputs] [--reps 4000]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pgo import sim   # noqa: E402

PI, S = 0.08, 0.90                       # patient-level restriction share, outcome ratio
RHOS = np.round(np.arange(0, 0.301, 0.025), 3)
BLUE, ORANGE = "#2a78d6", "#eb6834"      # validated categorical pair (light mode)
INK, MUTED, GRID = "#1f1f1e", "#6b6a64", "#e4e3de"


def base_p(target):
    return target / (1 - PI + PI * S)


def generic(N, reps, target, rho, rng):
    """Two connected sources, each withholding a qualifying visit with prob rho;
    no technical gap, so every policy effect is isolated."""
    out = sim.simulate(N, reps, base_p(target), S, PI, weights=(0.5, 0.5),
                       withhold=(rho, rho), connected=(True, True), rng=rng)
    return sim.estimators(out, N)


def style(ax):
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--reps", type=int, default=4000)
    a = ap.parse_args()
    out = Path(a.out)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261120)
    results = {"params": {"pi": PI, "s": S, "reps": a.reps, "rhos": RHOS.tolist()}}

    # ---------------------------------------------------------------- Fig 1
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})

    fig1 = {}
    sampling_reference = {}
    for N in (200, 1413):
        rows = []
        for rho in RHOS:
            e = generic(N, a.reps, 0.55, rho, rng)
            row = {"rho": float(rho)}
            if rho == 0:
                s_err = 100 * (e["truth"] - 0.55)
                sampling_reference[N] = [float(np.mean(s_err)),
                                         float(np.percentile(s_err, 2.5)),
                                         float(np.percentile(s_err, 97.5))]
            for k in ("tier0", "tier2_s1"):
                # Pair the report and reference from the SAME simulated sample.
                # Comparing each report to a fixed generating parameter would
                # conflate policy ascertainment error with sampling variation.
                d = 100 * (e[k] - e["truth"])
                row[k] = [float(np.mean(d)), float(np.percentile(d, 2.5)),
                          float(np.percentile(d, 97.5))]
            rows.append(row)
        fig1[N] = rows
    results["paired_reporting_error_target055"] = {str(k): v for k, v in fig1.items()}
    results["sampling_only_truth_minus_generating_target055"] = {
        str(k): v for k, v in sampling_reference.items()}

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, N in zip(axes, (200, 1413)):
        rows = fig1[N]
        x = [100 * r["rho"] for r in rows]
        for k, col, lab in (("tier0", BLUE, "Tier 0 (reported)"),
                            ("tier2_s1", ORANGE, "Tier 2 (broker counts; opt-outs at s = 1)")):
            m = [r[k][0] for r in rows]
            lo = [r[k][1] for r in rows]
            hi = [r[k][2] for r in rows]
            ax.fill_between(x, lo, hi, color=col, alpha=0.16, linewidth=0)
            ax.plot(x, m, color=col, linewidth=2, label=lab)
            ax.text(x[-1] + 0.6, m[-1], "Tier 0" if k == "tier0" else "Tier 2",
                    color=INK, fontsize=8, va="center")
        ax.axhline(0, color=MUTED, linewidth=1)
        ax.set_title(f"Plan size N = {N:,} index discharges", fontsize=10, color=INK,
                     loc="left")
        ax.set_xlabel("Qualifying visits withheld by record-level policy (%)", color=INK)
        ax.set_xlim(0, 34)
        style(ax)
    axes[0].set_ylabel("Reported minus realized source-complete rate (pp)", color=INK)
    axes[0].legend(frameon=False, loc="lower left", fontsize=8)
    fig.suptitle("Policy-driven reporting error (generating rate 55%; "
                 "8% of episodes under patient-level opt-out)", fontsize=10, color=INK,
                 x=0.02, ha="left")
    fig.text(0.02, -0.02, "Paired with each replicate's realized outcome. Lines: means; "
             "bands: central 95% of replicate discrepancies.", fontsize=8, color=MUTED)
    fig.tight_layout()
    fig.savefig(out / "figures" / "fig_bias_vs_noise.png", dpi=200, bbox_inches="tight")
    fig.savefig(out / "figures" / "fig_bias_vs_noise.pdf", bbox_inches="tight")
    plt.close(fig)

    # ---------------------------------------------------------------- Fig 2
    targets = (0.45, 0.63)
    Ns = (200, 1413, 5000)
    fig2, fig2_against_generator = {}, {}
    for t in targets:
        for N in Ns:
            rows = []
            for rho in RHOS:
                e = generic(N, a.reps, t, rho, rng)
                tb = sim.band(e["truth"])
                gb = sim.band(np.array([t]))[0]
                rows.append({"rho": float(rho),
                             "tier0": float(np.mean(sim.band(e["tier0"]) != tb)),
                             "tier2_s1": float(np.mean(sim.band(e["tier2_s1"]) != tb))})
                fig2_against_generator.setdefault((t, N), []).append({
                    "rho": float(rho),
                    "tier0": float(np.mean(sim.band(e["tier0"]) != gb)),
                    "tier2_s1": float(np.mean(sim.band(e["tier2_s1"]) != gb)),
                })
            fig2[(t, N)] = rows
    results["category_disagreement_vs_realized_truth"] = {
        f"{t}|{N}": v for (t, N), v in fig2.items()}
    results["category_disagreement_vs_generating_parameter_diagnostic"] = {
        f"{t}|{N}": v for (t, N), v in fig2_against_generator.items()}

    fig, axes = plt.subplots(2, 3, figsize=(10, 5.6), sharex=True, sharey=True)
    for i, t in enumerate(targets):
        for j, N in enumerate(Ns):
            ax = axes[i, j]
            rows = fig2[(t, N)]
            x = [100 * r["rho"] for r in rows]
            ax.plot(x, [r["tier0"] for r in rows], color=BLUE, linewidth=2,
                    label="Tier 0 (reported)")
            ax.plot(x, [r["tier2_s1"] for r in rows], color=ORANGE, linewidth=2,
                    label="Tier 2 (broker counts; opt-outs at s = 1)")
            ax.set_ylim(-0.02, 1.02)
            ax.set_xlim(0, 30)
            style(ax)
            if i == 0:
                ax.set_title(f"N = {N:,}", fontsize=10, color=INK, loc="left")
            if j == 0:
                band_name = "between cut points" if t < 0.6 else "above upper cut point"
                ax.set_ylabel(f"Generating rate {int(t * 100)}%\n({band_name})\n\n"
                              "P(category differs from realized truth)", color=INK,
                              fontsize=9)
            if i == 1:
                ax.set_xlabel("Withheld by record-level policy (%)", color=INK)
    axes[1, 2].legend(frameon=False, loc="center right", fontsize=8)
    fig.suptitle("Probability reported category differs from each replicate's realized "
                 "outcome category (hypothetical 40% and 60% cut points)", fontsize=10,
                 color=INK, x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(out / "figures" / "fig_band_misclassification.png", dpi=200,
                bbox_inches="tight")
    fig.savefig(out / "figures" / "fig_band_misclassification.pdf", bbox_inches="tight")
    plt.close(fig)

    # ---------------------------------- reference-world structure (with technical gap)
    ref = sim.simulate(1413, a.reps, 0.55, S, 0.0757, rng=rng)
    e = sim.estimators(ref, 1413)
    t1_hi = (ref["obs"] + ref["n_pl"]) / 1413
    results["reference_world_N1413"] = {
        "mean_tier0": float(e["tier0"].mean()),
        "mean_truth": float(e["truth"].mean()),
        "mean_truth_reachable": float(e["truth_reach"].mean()),
        "P_tier0_below_40": float(np.mean(e["tier0"] < 0.40)),
        "P_tier2s1_below_40": float(np.mean(e["tier2_s1"] < 0.40)),
        "coverage_tier1_bounds_reachable_truth": float(np.mean(
            (e["tier0"] <= e["truth_reach"]) & (e["truth_reach"] <= t1_hi))),
        "coverage_tier2_bounds_reachable_truth": float(np.mean(
            (e["tier2_lo"] <= e["truth_reach"]) & (e["truth_reach"] <= e["tier2_hi"]))),
        "coverage_tier2_bounds_full_truth": float(np.mean(
            (e["tier2_lo"] <= e["truth"]) & (e["truth"] <= e["tier2_hi"]))),
        "sampling_se_pp": float(100 * np.sqrt(0.55 * 0.45 / 1413)),
    }
    (out / "results").mkdir(parents=True, exist_ok=True)
    (out / "results" / "monte_carlo.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results["reference_world_N1413"], indent=2))
    for N in (200, 1413):
        r = fig1[N]
        print(N, "rho=0:", [round(v, 2) for v in r[0]["tier0"]],
              "rho=.15:", [round(v, 2) for v in r[6]["tier0"]],
              "tier2 rho=.15:", [round(v, 2) for v in r[6]["tier2_s1"]])


if __name__ == "__main__":
    main()

"""Regenerate manuscript Fig. 2 (bound coverage under injected holder classification
error and nonconnected location weight) from v110_outputs/results/robustness.json.
Reads results only; runs no simulation. The 0% point of the combined-error series is the
shared no-error baseline (identical paired worlds)."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ap = argparse.ArgumentParser()
ap.add_argument("--results", default="v110_outputs/results/robustness.json")
ap.add_argument("--out", default="v110_outputs/figures")
a = ap.parse_args()
ex = json.loads(Path(a.results).read_text())["experiments"]
pct = lambda v: 100 * v

fp = [(pct(r["rate"]), pct(r["cover_connected"])) for r in ex["E2_holder_false_positive"]]
fn = [(pct(r["rate"]), pct(r["cover_connected"])) for r in ex["E2_holder_false_negative"]]
both = [(0.0, pct(ex["E2_holder_false_positive"][0]["cover_connected"]))] + \
       [(pct(r["rate"]), pct(r["cover_connected"])) for r in ex["E2_holder_combined_errors"]]
gap = ex["E5_technical_gap"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 3.2), dpi=300)
for pts, lab, st in ((fp, "False positives", "o-"), (fn, "False negatives", "^--"), (both, "Both", "s:")):
    ax1.plot(*zip(*pts), st, label=lab, lw=1.8, ms=6)
ax1.set(title="A. Holder classification", xlabel="Injected error rate (%)",
        ylabel="Truth coverage (%)", xticks=[0, 1, 5, 10], ylim=(-3, 103))
xs = [pct(r["gap"]) for r in gap]
ax2.plot(xs, [pct(r["cover_connected"]) for r in gap], "o-", lw=1.8, ms=6, label="Connected-source truth")
ax2.plot(xs, [pct(r["cover_all_source"]) for r in gap], "s-", lw=1.8, ms=6, label="All-source truth")
ax2.set(title="B. Technical nonparticipation", xlabel="Nonconnected location weight (%)",
        xticks=xs, ylim=(-3, 103))
for ax in (ax1, ax2):
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8, loc="lower left" if ax is ax1 else "center right")
fig.tight_layout()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
fig.savefig(out / "fig2_robustness_coverage.pdf")
fig.savefig(out / "fig2_robustness_coverage.png", pil_kwargs={})
from PIL import Image
im = Image.open(out / "fig2_robustness_coverage.png").convert("RGB")
im.save(out / "fig2_robustness_coverage.png")
im.save(out / "fig2_robustness_coverage.tif", compression="tiff_lzw", dpi=(300, 300))
print("wrote", out)

"""Plot HDFS comparison results for all predefined seeds."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


SOURCE = Path("results/hdfs_repeats/per_seed_metrics.csv")
OUTPUT = Path("outputs/hdfs_method_comparison.png")

METHODS = [
    "isolation_forest",
    "lof",
    "fixed_warning_error_rule",
]

LABELS = [
    "Isolation Forest",
    "Local Outlier Factor",
    "Fixed rule",
]

METRICS = [
    ("precision", "Precision"),
    ("recall", "Recall"),
    ("f1", "F1-score"),
    ("false_positive_rate", "False-positive rate"),
]

table = pd.read_csv(SOURCE)

if table.duplicated(["seed", "method"]).any():
    raise ValueError("Duplicate seed and method rows")

expected = {
    (seed, method)
    for seed in (42, 7, 2026)
    for method in METHODS
}

actual = set(zip(table["seed"], table["method"]))

if actual != expected:
    raise ValueError("Expected all three methods for seeds 42, 7, and 2026")

fig, axes = plt.subplots(2, 2, figsize=(11, 8))

colors = ["#2563EB", "#7C3AED", "#64748B"]
offsets = [-0.12, 0, 0.12]

for ax, (metric, title) in zip(axes.flat, METRICS):
    for position, method in enumerate(METHODS):
        values = (
            table.loc[table["method"].eq(method)]
            .sort_values("seed")[metric]
            .to_numpy()
        )

        ax.bar(
            position,
            values.mean(),
            color=colors[position],
            alpha=0.65,
            width=0.6,
        )

        ax.scatter(
            [position + offset for offset in offsets],
            values,
            color="#0F172A",
            s=35,
            zorder=3,
        )

    ax.set_title(title)
    ax.set_xticks(range(len(METHODS)), LABELS, rotation=12)
    ax.set_ylabel("Rate")
    ax.set_ylim(0, 0.12 if metric == "false_positive_rate" else 1.05)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

fig.suptitle("Exploratory HDFS Detector Comparison", fontsize=15)

fig.text(
    0.5,
    0.02,
    "Bars: mean across seeds 42, 7, and 2026. "
    "Dots: individual runs. 5,000 sampled blocks per run.\n"
    "Higher is better for precision, recall, and F1; "
    "lower is better for false-positive rate.",
    ha="center",
    fontsize=9,
)

fig.tight_layout(rect=[0, 0.08, 1, 0.95])

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUTPUT, dpi=180)
plt.close(fig)

print(f"Saved: {OUTPUT}")

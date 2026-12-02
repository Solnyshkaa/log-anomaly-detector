import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


normal = pd.read_csv("outputs/vm.csv")
experiment = pd.read_csv("outputs/experiment.csv")

results = pd.concat([normal, experiment], ignore_index=True)

names = [
    "Normal activity 1",
    "Normal activity 2",
    "Synthetic error burst",
]

if len(results) != len(names):
    raise ValueError("This chart requires two normal windows and one experiment window.")

colors = ["steelblue", "steelblue", "tomato"]

fig, axes = plt.subplots(1, 2, figsize=(12, 5))

bars = axes[0].bar(names, results["errors"], color=colors)
axes[0].bar_label(bars, padding=5, fmt="%.0f")
axes[0].set_title("Error-level events in each window")
axes[0].set_ylabel("Number of error-level events")
axes[0].set_ylim(0, max(results["errors"].max() * 1.2, 1))
axes[0].grid(axis="y", alpha=0.2)
axes[0].set_axisbelow(True)

bars = axes[1].bar(names, results["anomaly_score"], color=colors)
axes[1].bar_label(bars, padding=5, fmt="%.3f")

threshold = results["threshold"].iloc[0]

axes[1].axhline(
    threshold,
    color="black",
    linestyle="--",
    label=f"Alert threshold: {threshold:.4f}",
)

axes[1].set_title("Isolation Forest anomaly scores")
axes[1].set_ylabel("Anomaly score")
axes[1].set_ylim(
    0,
    max(results["anomaly_score"].max(), threshold) * 1.3,
)
axes[1].legend(loc="upper left")
axes[1].grid(axis="y", alpha=0.2)
axes[1].set_axisbelow(True)

for axis in axes:
    axis.tick_params(axis="x", labelsize=9)

fig.suptitle("Ubuntu VM: Initial Controlled Experiment")
fig.tight_layout()
fig.savefig("outputs/anomaly_scores.png", dpi=150)
plt.close(fig)

print("Chart saved to outputs/anomaly_scores.png")

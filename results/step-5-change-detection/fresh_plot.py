"""Run after fresh_trials.py on M1. Plot directly from pinned report versions."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent
colors = {"correct": "#168170", "false": "#bf363a", "miss": "#ebad42",
          "unknown": "#aab2bf", "excluded": "#eeeff1"}


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def main():
    trials = read(ROOT / "fresh_recordings.csv")
    windows = read(ROOT / "fresh_intervals.csv")
    fig, ax = plt.subplots(figsize=(12, 10))
    labels = []
    names = dict(baseline="Baseline", move="Move", hand="Hand", pause="Pause",
                 beside="Beside", shadow="Shadow", overlap="Overlap")
    for i, trial in enumerate(t for t in trials if t["mode"] == "updated"):
        key = trial["recording"]
        labels.append(f"{names[trial['test']]} {trial['take']}")
        frames = read(ROOT / "experiments" / key / trial["version"] / "scores.csv")
        times = [float(r["seconds"]) for r in frames] + [30.1]
        truth = {}
        for w in windows:
            if w["recording"] == key and w["mode"] == "updated":
                for j in range(int(w["start"]), int(w["end"]) + 1):
                    truth[j] = w["phase"] != "blocked"
        for gate, offset in [("edge_clear", -.19), ("pilot_clear", .19)]:
            shades = []
            for j, row in enumerate(frames):
                if j not in truth:
                    status = "excluded"
                elif not row[gate]:
                    status = "unknown"
                elif (row[gate] == "True") == truth[j]:
                    status = "correct"
                else:
                    status = "miss" if truth[j] else "false"
                shades.append(colors[status])
            ax.broken_barh([(a, b-a) for a, b in zip(times, times[1:])],
                           (i+offset-.16, .32), facecolors=shades, edgecolor="none")
        if i % 3 == 2:
            ax.axhline(i+.5, color="#d4dbe3", lw=.6)
    ax.set(yticks=range(len(labels)), yticklabels=labels, ylim=(20.5, -.5),
           xlim=(0, 30), xlabel="Seconds from capture start")
    ax.tick_params(length=0, pad=7)
    ax.spines[:].set_visible(False)
    ax.set_title("Board visibility across 21 recordings", loc="left", fontsize=18,
                 weight="bold", pad=36)
    ax.text(0, 1.018, "Each pair shows the edge check above and the fixed-reference check below.",
            transform=ax.transAxes, fontsize=11)
    ax.legend(handles=[Patch(color=c, label=l) for c, l in zip(colors.values(),
              ["Correct", "False clear", "Missed readable", "Unavailable", "Excluded"])],
              loc="upper center", bbox_to_anchor=(.5, -.075), frameon=False, ncol=5)
    fig.tight_layout()
    fig.savefig(ROOT / "fresh_visibility.png", dpi=140)


if __name__ == "__main__":
    main()

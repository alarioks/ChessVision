import csv
from collections import defaultdict
from pathlib import Path
import matplotlib.pyplot as plt

CSV_PATH = "results/step-3-pi-benchmark/pi_speed.csv"
OUTPUT_DIR = Path("results/step-3-pi-benchmark")

groups = defaultdict(list)

with open(CSV_PATH, newline="") as file:
    for row in csv.DictReader(file):
        key = (
            int(row["threads"]),
            int(row["width"]),
            int(row["height"]),
            row["engine"],
            row["model"],
        )
        groups[key].append(row)


if not groups:
    raise SystemExit(f"No benchmark found in {CSV_PATH}")

threads_to_plot = sorted({key[0] for key in groups})
sizes = sorted({(key[1], key[2]) for key in groups})
models = sorted({key[4] for key in groups})

#Use the same vertical scale for all plots
y_max = {}
for width, height in sizes:
    for metric in ("median_ms", "p95_ms"):
        values = [
            float(row[metric])
            for key, rows in groups.items()
            if key[1] == width and key[2] == height
            for row in rows
        ]
        y_max[(width, height, metric)] = max(values) * 1.08


colors = {
    model: plt.get_cmap("tab10")(index) for index, model in enumerate(models)
}

for thread_count in threads_to_plot:
    figure, axes = plt.subplots(
        len(sizes),
        2,
        figsize= (13, 4.5 * len(sizes)),
        squeeze = False,
    )

    for row_index, (width, height) in enumerate(sizes):
        for column, metric in enumerate(("median_ms", "p95_ms")):
            axis = axes[row_index][column]

            for model in models:
                for engine in ("torch", "onnx"):
                    key = (thread_count, width, height, engine, model)
                    rows = groups.get(key)

                    if not rows:
                        continue

                    rows = sorted(rows, key=lambda item: int(item["batch"]))
                    batches = [int(item["batch"]) for item in rows]
                    times = [float(item[metric]) for item in rows]

                    axis.plot(
                        batches,
                        times,
                        color=colors[model],
                        marker="o",
                        linestyle="-" if engine == "torch" else "--",
                        label=f"{model} / ({engine})",
                    )

            metric_label = "Median" if metric == "median_ms" else "95th percentile"
            axis.set_title(
                f"{width}x{height} - {metric_label} batch latency"
            )
            axis.set_xlabel("Batch size (squares processed together)")
            axis.set_ylabel("Inference time (ms) per batch)")
            axis.set_xscale("log", base=2)
            axis.set_ylim(0, y_max[(width, height, metric)])

            axis.grid(True, which="both", alpha=0.3)
            axis.legend(fontsize="small", loc="upper left")

    figure.suptitle(
        f"Raspberry Pi benchmark — {thread_count} CPU thread(s)"
    )
    figure.tight_layout()

    output_path = OUTPUT_DIR / f"pi_speed_latency_threads_{thread_count}.png"
    figure.savefig(output_path, dpi=160)
    print(f"Saved {output_path}")

    plt.show()
    plt.close(figure)

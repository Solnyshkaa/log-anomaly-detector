"""Measure runtime and sampled RSS of the analysis process tree."""

import csv
import subprocess
import sys
import time
from pathlib import Path

import psutil


def tree_rss(process):
    processes = [process]

    try:
        processes.extend(process.children(recursive=True))
    except psutil.NoSuchProcess:
        pass

    total = 0

    for item in processes:
        try:
            total += item.memory_info().rss
        except psutil.NoSuchProcess:
            continue

    return total


def main():
    output = Path("outputs")
    output.mkdir(exist_ok=True)
    measurements = []

    for run in range(1, 4):
        command = [
            sys.executable,
            "main.py",
            "analyze",
            "--reference", "data/vm/reference.jsonl",
            "--input", "data/vm/experiment.jsonl",
            "--output", str(output / f"resource_check_{run}.csv"),
        ]

        peak_rss = 0
        started = time.perf_counter()

        with (output / f"resource_check_{run}.log").open(
            "w", encoding="utf-8"
        ) as log:
            process = subprocess.Popen(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

            monitored = psutil.Process(process.pid)

            try:
                while process.poll() is None:
                    peak_rss = max(
                        peak_rss,
                        tree_rss(monitored),
                    )
                    time.sleep(0.01)

                exit_code = process.wait()
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait()

        elapsed = time.perf_counter() - started

        if exit_code != 0:
            raise RuntimeError(
                f"Run {run} failed. "
                f"See outputs/resource_check_{run}.log"
            )

        row = {
            "run": run,
            "elapsed_seconds": round(elapsed, 3),
            "sampled_peak_tree_rss_mib": round(
                peak_rss / 1024**2, 2
            ),
        }

        measurements.append(row)
        print(row)

    with (output / "sampled_resources.csv").open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(measurements[0]),
        )
        writer.writeheader()
        writer.writerows(measurements)


if __name__ == "__main__":
    main()
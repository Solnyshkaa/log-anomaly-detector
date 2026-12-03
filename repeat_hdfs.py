"""Repeat the exploratory HDFS comparison for predefined seeds."""

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

import benchmark


def file_signature(path):
    path = Path(path).resolve()
    information = path.stat()

    return {
        "path": str(path),
        "size": information.st_size,
        "modified_ns": information.st_mtime_ns,
    }


def cached_features(log_path, labels_path):
    """Cache the existing feature extractor for each sampled dataset."""
    specification = {
        "log": file_signature(log_path),
        "labels": file_signature(labels_path),
        "sample_size": benchmark.MAX_BLOCKS,
        "seed": benchmark.RANDOM_STATE,
        "extractor_sha256": hashlib.sha256(
            Path(benchmark.__file__).read_bytes()
        ).hexdigest(),
    }

    cache_key = hashlib.sha256(
        json.dumps(specification, sort_keys=True).encode("utf-8")
    ).hexdigest()[:20]

    directory = Path("data/hdfs/cache")
    directory.mkdir(parents=True, exist_ok=True)

    csv_path = directory / f"{cache_key}.csv"
    metadata_path = directory / f"{cache_key}.json"

    if csv_path.exists() and metadata_path.exists():
        print("Loading cached block features", flush=True)

        saved = pd.read_csv(csv_path, index_col="block_id")
        metadata = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

        target = saved.pop("target").astype(int)
        return saved[benchmark.FEATURES], target, metadata

    print("Building features for this sample", flush=True)

    features, target, metadata = original_features(
        log_path, labels_path
    )

    saved = features.copy()
    saved["target"] = target
    saved.index.name = "block_id"

    saved.to_csv(csv_path)
    metadata_path.write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    return features, target, metadata


original_features = benchmark.hdfs_features


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--sample-size", type=int, default=5000)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[42, 7, 2026],
    )
    parser.add_argument("--alert-rate", type=float, default=0.05)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/hdfs_repeats"),
    )

    args = parser.parse_args()

    if args.sample_size < 100:
        parser.error("--sample-size must be at least 100")

    if len(set(args.seeds)) != len(args.seeds):
        parser.error("Provide unique seeds")

    if not 0 < args.alert_rate < 0.5:
        parser.error("--alert-rate must be between 0 and 0.5")

    args.output_dir.mkdir(parents=True, exist_ok=True)

    benchmark.MAX_BLOCKS = args.sample_size
    benchmark.hdfs_features = cached_features

    rows = []

    for seed in args.seeds:
        print(f"\nRunning sample and split seed {seed}", flush=True)
        benchmark.RANDOM_STATE = seed

        result = benchmark.evaluate(
            args.log,
            args.labels,
            args.alert_rate,
        )

        result["repetition_notes"] = [
            "The seed controls block sampling and normal-block splitting.",
            "Isolation Forest retains its fixed internal random_state=42.",
            "Samples can overlap; these are not independent datasets.",
            "Cached preparation time measures cache loading when reused.",
            "Results remain exploratory, not a final independent test.",
        ]

        path = args.output_dir / (
            f"methods_{args.sample_size}_seed_{seed}.json"
        )

        path.write_text(
            json.dumps(result, indent=2) + "\n",
            encoding="utf-8",
        )

        for method, metrics in result["models"].items():
            rows.append({
                "seed": seed,
                "method": method,
                "train_normal": result["train_normal"],
                "test_normal": result["test_normal"],
                "test_anomaly": result["test_anomaly"],
                "precision": metrics["precision"],
                "recall": metrics["recall"],
                "f1": metrics["f1"],
                "false_positive_rate": metrics["false_positive_rate"],
                "average_precision": metrics["average_precision"],
            })

        # Save completed runs even if a later run is interrupted.
        pd.DataFrame(rows).to_csv(
            args.output_dir / "per_seed_metrics.csv",
            index=False,
        )

        print(f"Saved: {path}", flush=True)

    table = pd.DataFrame(rows)

    metrics = [
        "precision",
        "recall",
        "f1",
        "false_positive_rate",
        "average_precision",
    ]

    summary = table.groupby("method")[metrics].agg(
        ["mean", "std", "min", "max"]
    )

    summary.to_csv(args.output_dir / "summary.csv")

    print("\nMean metrics across the selected seeds:")
    print(
        table.groupby("method")[metrics]
        .mean()
        .round(4)
        .to_string()
    )


if __name__ == "__main__":
    main()

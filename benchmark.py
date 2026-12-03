"""Exploratory HDFS comparison on a bounded sample of blocks."""

import csv
import random
import re
import time

import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split

from detector import fit, score


BLOCK = re.compile(r"\bblk_-?\d+\b")
LEVEL_INDEX = {"INFO": 1, "WARN": 2, "ERROR": 3, "FATAL": 3}
FEATURES = ["lines", "info", "warnings", "errors"]

RANDOM_STATE = 42
MAX_BLOCKS = 5000
RULE_MIN_COUNT = 3


def hdfs_features(log_path, labels_path):
    labels = {}

    with open(labels_path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            block = row["BlockId"]
            label = row["Label"].strip().lower()

            if block in labels or label not in ("normal", "anomaly"):
                raise ValueError(
                    f"Duplicate block or unexpected label for {block}"
                )

            labels[block] = int(label == "anomaly")

    total_labels = len(labels)

    if total_labels > MAX_BLOCKS:
        generator = random.Random(RANDOM_STATE)
        selected = generator.sample(sorted(labels), MAX_BLOCKS)
        labels = {block: labels[block] for block in selected}

    print(
        f"Selected {len(labels):,} of {total_labels:,} labeled blocks",
        flush=True,
    )

    counts = {}

    with open(log_path, encoding="utf-8", errors="replace") as log:
        for line_number, line in enumerate(log, start=1):
            if line_number % 500_000 == 0:
                print(
                    f"Processed {line_number:,} log lines",
                    flush=True,
                )

            fields = line.split(maxsplit=5)

            if len(fields) < 6:
                continue

            block_ids = set(BLOCK.findall(fields[5]))
            level = LEVEL_INDEX.get(fields[3])

            for block in block_ids:
                if block not in labels:
                    continue

                vector = counts.setdefault(block, [0, 0, 0, 0])
                vector[0] += 1

                if level is not None:
                    vector[level] += 1

    if not counts:
        raise ValueError("No selected block IDs matched the HDFS log")

    frame = pd.DataFrame.from_dict(
        counts,
        orient="index",
        columns=FEATURES,
    ).sort_index()

    target = pd.Series(labels).reindex(frame.index).astype(int)

    print(f"Prepared {len(frame):,} blocks", flush=True)

    metadata = {
        "total_dataset_labels": total_labels,
        "selected_labels": len(labels),
        "selected_labels_without_log_records": len(labels) - len(frame),
    }

    return frame, target, metadata


def calculate_metrics(truth, scores, threshold):
    predictions = scores.gt(threshold)

    precision, recall, f1, _ = precision_recall_fscore_support(
        truth,
        predictions,
        average="binary",
        zero_division=0,
    )

    tn, fp, fn, tp = confusion_matrix(
        truth,
        predictions,
        labels=[0, 1],
    ).ravel()

    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "false_positive_rate": float(fp / (fp + tn)),
        "average_precision": float(
            average_precision_score(truth, scores)
        ),
        "threshold": float(threshold),
        "confusion_matrix_TN_FP_FN_TP": [
            int(tn), int(fp), int(fn), int(tp)
        ],
    }


def evaluate(log_path, labels_path, alert_rate):
    if not 0 < alert_rate < 0.5:
        raise ValueError("Alert rate must be between 0 and 0.5")

    preparation_start = time.perf_counter()
    features, labels, metadata = hdfs_features(log_path, labels_path)
    preparation_seconds = time.perf_counter() - preparation_start

    normal = features.loc[labels.eq(0)]
    anomalies = features.loc[labels.eq(1)]

    if len(normal) < 50 or anomalies.empty:
        raise ValueError(
            "The sample requires at least 50 normal blocks "
            "and one anomalous block"
        )

    train, remaining = train_test_split(
        normal,
        test_size=0.4,
        random_state=RANDOM_STATE,
    )

    validation, test_normal = train_test_split(
        remaining,
        test_size=0.5,
        random_state=RANDOM_STATE,
    )

    test = pd.concat([test_normal, anomalies])
    truth = labels.reindex(test.index)

    results = {}

    for method in ("isolation_forest", "lof"):
        print(f"Training {method}", flush=True)

        started = time.perf_counter()
        model = fit(train, method=method)
        fit_seconds = time.perf_counter() - started

        started = time.perf_counter()
        valid_scores = score(model, validation)
        calibration_seconds = time.perf_counter() - started

        threshold = float(valid_scores.quantile(1 - alert_rate))

        started = time.perf_counter()
        test_scores = score(model, test)
        test_score_seconds = time.perf_counter() - started

        metrics = calculate_metrics(truth, test_scores, threshold)

        metrics.update({
            "validation_alert_rate": float(
                valid_scores.gt(threshold).mean()
            ),
            "fit_seconds": fit_seconds,
            "calibration_score_seconds": calibration_seconds,
            "test_score_seconds": test_score_seconds,
        })

        results[method] = metrics

    print("Evaluating fixed warning/error rule", flush=True)

    started = time.perf_counter()
    rule_scores = test["warnings"] + test["errors"]
    rule_predictions = rule_scores.ge(RULE_MIN_COUNT)
    rule_seconds = time.perf_counter() - started

    # Integer counts >= 3 are equivalent to scores > 2.
    rule_metrics = calculate_metrics(
        truth,
        rule_scores,
        RULE_MIN_COUNT - 1,
    )

    rule_metrics.update({
        "rule": "warnings + errors >= 3 per block",
        "minimum_count": RULE_MIN_COUNT,
        "threshold_selection": "Fixed before this comparison",
        "rule_evaluation_seconds": rule_seconds,
        "alert_count": int(rule_predictions.sum()),
    })

    results["fixed_warning_error_rule"] = rule_metrics

    return {
        "experiment": "Exploratory bounded HDFS method comparison",
        "random_state": RANDOM_STATE,
        "maximum_selected_blocks": MAX_BLOCKS,
        "features": FEATURES,
        "sampling": "Uniform random sample of labeled block IDs",
        "split": (
            "Normal blocks: 60% training, 20% validation, 20% test. "
            "All matched sampled anomalous blocks are used for testing."
        ),
        "limitations": [
            "Exploratory results; this is not an untouched final test.",
            "Random block splitting does not evaluate future periods.",
            "A log line can mention blocks assigned to different splits.",
            "Test anomaly prevalence differs from the sampled dataset.",
            "Method timing excludes shared log feature preparation.",
            "Memory is not measured by this script.",
        ],
        "target_validation_alert_rate": alert_rate,
        "feature_preparation_seconds": preparation_seconds,
        **metadata,
        "train_normal": len(train),
        "validation_normal": len(validation),
        "test_normal": len(test_normal),
        "test_anomaly": len(anomalies),
        "test_anomaly_fraction": float(truth.mean()),
        "models": results,
    }

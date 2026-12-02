import csv
import re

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

BASIC_FEATURES = ["lines", "info", "warnings", "errors"]

MESSAGE_PATTERNS = {
    "exception_messages": re.compile(r"\bexception\b", re.IGNORECASE),
    "failure_messages": re.compile(r"\b(?:failed|failure)\b", re.IGNORECASE),
    "timeout_messages": re.compile(r"\b(?:timeout|timed out)\b", re.IGNORECASE),
    "received_messages": re.compile(r"\breceived\b", re.IGNORECASE),
    "deleted_messages": re.compile(r"\b(?:deleted|deleting)\b", re.IGNORECASE),
}

COUNT_FEATURES = BASIC_FEATURES + list(MESSAGE_PATTERNS)
EXTENDED_FEATURES = COUNT_FEATURES + ["unique_components"]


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

    counts = {}
    components = {}

    with open(log_path, encoding="utf-8", errors="replace") as log:
        for line_number, line in enumerate(log, start=1):
            if line_number % 500_000 == 0:
                print(f"Processed {line_number:,} log lines", flush=True)

            fields = line.split(maxsplit=5)
            if len(fields) < 6:
                continue

            block_ids = set(BLOCK.findall(fields[5]))
            if not block_ids:
                continue

            level = LEVEL_INDEX.get(fields[3])
            component = fields[4].rstrip(":")
            message = fields[5]

            message_flags = [
                int(pattern.search(message) is not None)
                for pattern in MESSAGE_PATTERNS.values()
            ]

            for block in block_ids:
                if block not in labels:
                    continue

                if block not in counts:
                    counts[block] = [0] * len(COUNT_FEATURES)
                    components[block] = set()

                vector = counts[block]
                vector[0] += 1

                if level is not None:
                    vector[level] += 1

                for position, flag in enumerate(message_flags, start=4):
                    vector[position] += flag

                components[block].add(component)

    if not counts:
        raise ValueError("No labeled block IDs matched the HDFS log")

    for block, vector in counts.items():
        vector.append(len(components[block]))

    frame = pd.DataFrame.from_dict(
        counts,
        orient="index",
        columns=EXTENDED_FEATURES,
    ).sort_index()

    target = pd.Series(labels).reindex(frame.index)

    print(f"Prepared {len(frame):,} labeled blocks", flush=True)
    return frame, target, len(labels) - len(counts)


def evaluate(log_path, labels_path, alert_rate):
    features, labels, unmatched = hdfs_features(log_path, labels_path)

    normal = features.loc[labels.eq(0)]
    anomalies = features.loc[labels.eq(1)]

    if len(normal) < 30 or anomalies.empty:
        raise ValueError(
            "Benchmark requires at least 30 normal blocks and one anomaly"
        )

    train, remaining = train_test_split(
        normal, test_size=0.4, random_state=42
    )
    validation, test_normal = train_test_split(
        remaining, test_size=0.5, random_state=42
    )

    test = pd.concat([test_normal, anomalies])
    truth = labels.reindex(test.index)

    score_sets = []

    for name, columns in [
        ("isolation_forest_basic", BASIC_FEATURES),
        ("isolation_forest_extended", EXTENDED_FEATURES),
    ]:
        print(f"Training {name}", flush=True)
        model = fit(train[columns])

        score_sets.append(
            (
                name,
                score(model, validation[columns]),
                score(model, test[columns]),
            )
        )

    score_sets.append(
        (
            "warning_error_count",
            validation["warnings"] + validation["errors"],
            test["warnings"] + test["errors"],
        )
    )

    results = {}

    for name, valid_scores, test_scores in score_sets:
        threshold = float(valid_scores.quantile(1 - alert_rate))
        predictions = test_scores.gt(threshold)

        precision, recall, f1, _ = precision_recall_fscore_support(
            truth,
            predictions,
            average="binary",
            zero_division=0,
        )

        results[name] = {
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
            "average_precision": float(
                average_precision_score(truth, test_scores)
            ),
            "threshold": threshold,
            "validation_alert_rate": float(
                valid_scores.gt(threshold).mean()
            ),
            "confusion_matrix_TN_FP_FN_TP": confusion_matrix(
                truth, predictions, labels=[0, 1]
            ).ravel().tolist(),
        }

    return {
        "experiment": "Exploratory feature comparison",
        "random_state": 42,
        "target_validation_alert_rate": alert_rate,
        "basic_features": BASIC_FEATURES,
        "extended_features": EXTENDED_FEATURES,
        "train_normal": len(train),
        "validation_normal": len(validation),
        "test_normal": len(test_normal),
        "test_anomaly": len(anomalies),
        "labels_without_log_records": unmatched,
        "models": results,
    }

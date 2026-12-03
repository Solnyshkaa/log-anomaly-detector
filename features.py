"""Read Ubuntu journal entries and build five-minute features."""

from collections import Counter
import json

import pandas as pd


COLUMNS = ["events", "warnings", "errors", "failed_auth"]
WINDOW_US = 300_000_000

LEVEL_NAMES = {
    0: "EMERGENCY",
    1: "ALERT",
    2: "CRITICAL",
    3: "ERROR",
    4: "WARNING",
    5: "NOTICE",
    6: "INFO",
    7: "DEBUG",
}


def read_entries(path):
    """Yield entries using the same validation for all views."""
    with open(path, encoding="utf-8") as journal:
        for line in journal:
            try:
                record = json.loads(line)

                if not isinstance(record, dict):
                    raise ValueError("Expected an object")

                timestamp = int(record["__REALTIME_TIMESTAMP"])
                priority = int(record.get("PRIORITY", 6))

                if timestamp < 0 or not 0 <= priority <= 7:
                    raise ValueError("Invalid timestamp or priority")

            except (ValueError, TypeError, KeyError, OverflowError):
                yield None
                continue

            yield record, timestamp, priority


def journal_features(path):
    windows = {}
    skipped = 0

    for entry in read_entries(path):
        if entry is None:
            skipped += 1
            continue

        record, timestamp, priority = entry
        window = windows.setdefault(timestamp // WINDOW_US, Counter())

        window["events"] += 1
        window["warnings"] += priority == 4
        window["errors"] += priority <= 3

        message = str(record.get("MESSAGE", "")).lower()
        service = record.get("SYSLOG_IDENTIFIER", "")

        window["failed_auth"] += service in ("sshd", "sshd-session") and (
            "failed password" in message
            or "authentication failure" in message
        )

    if not windows:
        raise ValueError(f"No valid journal entries in {path}")

    keys = sorted(windows)
    index = pd.to_datetime(
        [key * 300 for key in keys],
        unit="s",
        utc=True,
    )

    frame = pd.DataFrame(
        [windows[key] for key in keys],
        index=index,
        columns=COLUMNS,
    )
    frame.index.name = "window_utc"

    return frame, skipped


def journal_records(path):
    """Return display fields for valid monitoring entries."""
    rows = []

    for entry in read_entries(path):
        if entry is None:
            continue

        record, timestamp, priority = entry

        rows.append({
            "timestamp_utc": pd.to_datetime(
                timestamp, unit="us", utc=True
            ),
            "window_utc": pd.to_datetime(
                (timestamp // WINDOW_US) * 300,
                unit="s",
                utc=True,
            ),
            "service": str(record.get("SYSLOG_IDENTIFIER", "")),
            "priority": priority,
            "level": LEVEL_NAMES[priority],
            "message": str(record.get("MESSAGE", "")),
        })

    frame = pd.DataFrame(rows)

    if not frame.empty:
        frame = frame.sort_values(
            "timestamp_utc", kind="stable"
        ).reset_index(drop=True)

    return frame
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


DATABASE = Path(__file__).resolve().parent / "data" / "analysis_history.db"


def save_analysis(reference_name, monitoring_name, report):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DATABASE) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                reference_file TEXT NOT NULL,
                monitoring_file TEXT NOT NULL,
                windows INTEGER NOT NULL,
                alerts INTEGER NOT NULL
            )
        """)

        connection.execute("""
            INSERT INTO analyses (
                created_at, reference_file, monitoring_file,
                windows, alerts
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            reference_name,
            monitoring_name,
            len(report),
            int(report["is_anomaly"].sum()),
        ))


def load_history():
    if not DATABASE.exists():
        return pd.DataFrame()

    with sqlite3.connect(DATABASE) as connection:
        return pd.read_sql_query("""
            SELECT
                created_at AS analysis_time_utc,
                reference_file,
                monitoring_file,
                windows,
                alerts
            FROM analyses
            ORDER BY id DESC
            LIMIT 100
        """, connection)

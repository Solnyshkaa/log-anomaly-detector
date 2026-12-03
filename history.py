"""Store analysis summaries and complete CSV reports."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


DATABASE = Path(__file__).resolve().parent / "data" / "analysis_history.db"


def create_tables(connection):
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
        CREATE TABLE IF NOT EXISTS reports (
            analysis_id INTEGER PRIMARY KEY,
            csv_text TEXT NOT NULL,
            FOREIGN KEY (analysis_id) REFERENCES analyses(id)
        )
    """)


def save_analysis(reference_name, monitoring_name, report):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DATABASE) as connection:
        create_tables(connection)

        cursor = connection.execute("""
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

        analysis_id = cursor.lastrowid

        connection.execute("""
            INSERT INTO reports (analysis_id, csv_text)
            VALUES (?, ?)
        """, (
            analysis_id,
            report.to_csv(),
        ))

    return analysis_id


def load_history():
    if not DATABASE.exists():
        return pd.DataFrame()

    with sqlite3.connect(DATABASE) as connection:
        create_tables(connection)

        return pd.read_sql_query("""
            SELECT
                a.id,
                a.created_at AS analysis_time_utc,
                a.reference_file,
                a.monitoring_file,
                a.windows,
                a.alerts,
                CASE WHEN r.analysis_id IS NULL
                    THEN 0 ELSE 1
                END AS report_available
            FROM analyses AS a
            LEFT JOIN reports AS r ON r.analysis_id = a.id
            ORDER BY a.id DESC
            LIMIT 100
        """, connection)


def load_report(analysis_id):
    if not DATABASE.exists():
        raise ValueError("The history database does not exist.")

    with sqlite3.connect(DATABASE) as connection:
        create_tables(connection)

        row = connection.execute("""
            SELECT csv_text
            FROM reports
            WHERE analysis_id = ?
        """, (int(analysis_id),)).fetchone()

    if row is None:
        raise ValueError(
            "This entry contains a summary only. "
            "Full reports are available for new analyses."
        )

    return row[0]

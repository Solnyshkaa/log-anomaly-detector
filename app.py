"""Dashboard for journal anomaly detection and log investigation."""

import sqlite3
from datetime import timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from features import journal_records
from history import (
    load_history,
    load_records,
    load_report,
    save_analysis,
)
from main import analyze


def parse_records(csv_text):
    if csv_text is None:
        return None

    records = pd.read_csv(
        StringIO(csv_text),
        keep_default_na=False,
    )

    for column in ("timestamp_utc", "window_utc"):
        records[column] = pd.to_datetime(records[column], utc=True)

    return records


def display_timeline(report):
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=report.index,
        y=report["anomaly_score"],
        mode="lines+markers",
        name="Anomaly score",
        line=dict(color="#2563EB", width=3),
        marker=dict(size=8),
        hovertemplate=(
            "%{x|%d %b %Y, %H:%M} UTC"
            "<br>Score: %{y:.6f}<extra></extra>"
        ),
    ))

    threshold = float(report["threshold"].iloc[0])

    fig.add_hline(
        y=threshold,
        line_dash="dash",
        line_color="#F59E0B",
        annotation_text=f"Alert threshold: {threshold:.4f}",
        annotation_position="top left",
    )

    for column, name, color, symbol in [
        ("ml_alert", "ML alert", "#E11D48", "circle"),
        (
            "auth_alert",
            "Authentication alert",
            "#7C3AED",
            "diamond-open",
        ),
    ]:
        selected = report.loc[report[column]]

        fig.add_trace(go.Scatter(
            x=selected.index,
            y=selected["anomaly_score"],
            mode="markers",
            name=name,
            marker=dict(
                color=color,
                symbol=symbol,
                size=14,
                line=dict(width=2),
            ),
            hovertemplate=(
                "%{x|%d %b %Y, %H:%M} UTC"
                "<br>Score: %{y:.6f}<extra>%{fullData.name}</extra>"
            ),
        ))

    upper = max(float(report["anomaly_score"].max()), threshold)

    fig.update_layout(
        height=420,
        margin=dict(l=20, r=20, t=45, b=20),
        legend=dict(orientation="h", y=1.15, x=0),
        xaxis_title="Window start (UTC)",
        yaxis_title="Anomaly score",
        yaxis_range=[0, upper + 0.08],
    )
    fig.update_xaxes(tickformat="%H:%M", showgrid=False)

    if len(report) == 1:
        moment = report.index[0]
        fig.update_xaxes(range=[
            moment - timedelta(minutes=5),
            moment + timedelta(minutes=5),
        ])

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displaylogo": False, "scrollZoom": True},
    )

    st.caption(
        "Red circles indicate model alerts. Purple diamonds indicate "
        "authentication rule alerts, plotted at the model score. "
        "The dashed threshold applies only to model alerts."
    )


def display_report(report, records):
    method = (
        report["method"].iloc[0]
        if "method" in report.columns
        else "isolation_forest"
    )

    method_name = {
        "isolation_forest": "Isolation Forest",
        "lof": "Local Outlier Factor",
    }.get(method, method)

    st.caption(f"Detection method: {method_name}")
    first, second, third = st.columns(3)
    first.metric("Analyzed windows", len(report))
    second.metric("Windows with alerts", int(report["is_anomaly"].sum()))
    third.metric(
        "Recorded failed authentications",
        int(report["failed_auth"].sum()),
    )

    st.caption(
        "An alert indicates unusual activity, not a confirmed attack."
    )
    st.subheader("Activity overview")

    activity = go.Figure()

    for column, label, color in [
        ("errors", "Error-level events", "#EF4444"),
        ("failed_auth", "Failed authentication events", "#7C3AED"),
    ]:
        activity.add_trace(go.Bar(
            x=report.index,
            y=report[column],
            name=label,
            marker_color=color,
            hovertemplate=(
                "%{x|%d %b %Y, %H:%M} UTC"
                "<br>Events: %{y}<extra>%{fullData.name}</extra>"
            ),
        ))

    activity.update_layout(
        height=360,
        barmode="group",
        margin=dict(l=20, r=20, t=45, b=20),
        legend=dict(orientation="h", y=1.15, x=0),
        xaxis_title="Five-minute window start (UTC)",
        yaxis_title="Number of events",
    )

    activity.update_xaxes(
        tickformat="%H:%M",
        type="date",
    )

    activity.update_yaxes(
        rangemode="tozero",
        dtick=1 if report[["errors", "failed_auth"]].max().max() < 10 else None,
    )

    if len(report) == 1:
        moment = report.index[0]
        activity.update_xaxes(range=[
            moment - timedelta(minutes=5),
            moment + timedelta(minutes=5),
        ])

    st.plotly_chart(
        activity,
        use_container_width=True,
        config={"displaylogo": False},
    )

    st.caption(
        "Counts describe recorded activity, not confirmed attacks. "
        "A message may count as both an error and a failed authentication."
    )

    with st.expander("Model details", expanded=False):
        display_timeline(report)
    st.subheader("Window details")
    alerts_only = st.checkbox("Show only windows with alerts")

    visible = report.loc[report["is_anomaly"]] if alerts_only else report
    st.dataframe(visible, use_container_width=True)

    st.download_button(
        "Download full CSV report",
        data=report.to_csv().encode("utf-8"),
        file_name="log_analysis_report.csv",
        mime="text/csv",
    )

    st.subheader("Investigate a window")

    if records is None:
        st.info(
            "Source messages were not saved for this older report. "
            "Run a new analysis to enable investigation."
        )
        return

    if visible.empty:
        st.info(
            "No windows match the filter. "
            "Clear the alert filter to inspect ordinary activity."
        )
        return

    selected_window = st.selectbox(
        "Window start (UTC)",
        options=list(visible.index),
        format_func=lambda value: value.strftime(
            "%Y-%m-%d %H:%M UTC"
        ),
    )

    window_report = report.loc[selected_window]

    st.write(f"Alert reason: {window_report['alert_reason']}")

    related = records.loc[
        records["window_utc"].eq(selected_window)
    ].copy()

    st.caption(
        f"{len(related)} valid source records in this five-minute window. "
        "These are related records, not an explanation of individual "
        "feature contributions to the model score."
    )

    errors_only = st.checkbox("Show only error-level messages")
    search = st.text_input("Search service or message")

    filtered = related

    if errors_only:
        filtered = filtered.loc[filtered["priority"].le(3)]

    if search:
        matches = (
            filtered["service"].str.contains(
                search, case=False, regex=False, na=False
            )
            | filtered["message"].str.contains(
                search, case=False, regex=False, na=False
            )
        )
        filtered = filtered.loc[matches]

    columns = ["timestamp_utc", "service", "level", "message"]

    st.dataframe(
        filtered[columns],
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download filtered window records",
        data=filtered[columns].to_csv(index=False).encode("utf-8"),
        file_name="window_records.csv",
        mime="text/csv",
    )


st.set_page_config(
    page_title="Log Anomaly Detector",
    page_icon="📊",
    layout="wide",
)

st.title("Log Anomaly Detector")
st.write(
    "Analyze Ubuntu journal logs and investigate related events."
)

with st.expander("File requirements"):
    st.write(
        "Upload two journalctl JSONL exports from the same host. "
        "Reference logs should represent ordinary activity and contain "
        "at least 30 populated five-minute windows. Monitoring windows "
        "must occur after the reference windows."
    )
    st.write(
        "Valid monitoring messages are stored locally with the report "
        "for later investigation. HDFS files are not supported here."
    )

with st.form("analysis_form"):
    left, right = st.columns(2)

    with left:
        reference_file = st.file_uploader(
            "Reference logs", type=["jsonl"]
        )

    with right:
        monitoring_file = st.file_uploader(
            "Monitoring logs", type=["jsonl"]
        )

    selected_method = st.selectbox(
        "Detection method",
        options=["isolation_forest", "lof"],
        format_func=lambda value: {
            "isolation_forest": "Isolation Forest",
            "lof": "Local Outlier Factor",
        }[value],
    )

    submitted = st.form_submit_button(
        "Analyze logs",
        type="primary",
        use_container_width=True,
    )

if submitted:
    for key in ("analysis_result", "source_records", "report_title"):
        st.session_state.pop(key, None)

    if reference_file is None or monitoring_file is None:
        st.warning("Please upload both files.")
    else:
        try:
            with st.spinner("Analyzing logs..."):
                with TemporaryDirectory() as directory:
                    reference_path = Path(directory) / "reference.jsonl"
                    monitoring_path = Path(directory) / "monitoring.jsonl"

                    reference_path.write_bytes(reference_file.getvalue())
                    monitoring_path.write_bytes(monitoring_file.getvalue())

                    args = SimpleNamespace(
                        reference=reference_path,
                        input=monitoring_path,
                        alert_rate=0.05,
                        method=selected_method,
                    )

                    report = analyze(args)
                    records = journal_records(monitoring_path)

                reasons = []

                for ml, auth in zip(
                    report["ml_alert"], report["auth_alert"]
                ):
                    if ml and auth:
                        reason = (
                            "Unusual activity; "
                            "repeated authentication failures"
                        )
                    elif ml:
                        reason = "Unusual activity"
                    elif auth:
                        reason = "Repeated authentication failures"
                    else:
                        reason = "No alert"

                    reasons.append(reason)

                report["alert_reason"] = reasons

                st.session_state["analysis_result"] = report
                st.session_state["source_records"] = records
                st.session_state["report_title"] = (
                    f"Current analysis: {monitoring_file.name}"
                )

        except (OSError, ValueError, KeyError) as error:
            st.error(f"Analysis failed: {error}")

        else:
            try:
                save_analysis(
                    reference_file.name,
                    monitoring_file.name,
                    report,
                    records,
                )
            except (OSError, sqlite3.Error):
                st.warning(
                    "Analysis completed, but could not be saved to history."
                )

st.divider()

with st.expander("Analysis history", expanded=False):
    st.caption(
        "The latest 100 analyses. Older reports may not contain "
        "source messages. Times are shown in UTC."
    )

    try:
        history = load_history()

        if history.empty:
            st.info("No saved analyses yet.")
        else:
            st.dataframe(
                history,
                use_container_width=True,
                hide_index=True,
            )

            available = history.loc[history["report_available"].eq(1)]

            if not available.empty:
                labels = {
                    int(row["id"]): (
                        f"#{row['id']} | {row['analysis_time_utc']} | "
                        f"{row['monitoring_file']}"
                    )
                    for _, row in available.iterrows()
                }

                selected_id = st.selectbox(
                    "Choose a saved report",
                    options=list(labels),
                    format_func=lambda value: labels[value],
                )

                if st.button("Open saved report"):
                    saved = pd.read_csv(
                        StringIO(load_report(selected_id)),
                        index_col="window_utc",
                        dtype={
                            "ml_alert": bool,
                            "auth_alert": bool,
                            "is_anomaly": bool,
                        },
                    )
                    saved.index = pd.to_datetime(saved.index, utc=True)

                    records = parse_records(load_records(selected_id))

                    st.session_state["analysis_result"] = saved
                    st.session_state["source_records"] = records
                    st.session_state["report_title"] = (
                        f"Saved analysis #{selected_id}"
                    )

    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        st.error(f"Could not open analysis history: {error}")

if "analysis_result" in st.session_state:
    st.subheader(
        st.session_state.get("report_title", "Analysis results")
    )

    display_report(
        st.session_state["analysis_result"],
        st.session_state.get("source_records"),
    )

with st.expander("How the analysis works"):
    st.write(
        "The selected model learns from the first 80% of reference "
        "windows. The remaining 20% select a threshold with a target "
        "calibration alert rate of 5%. The actual rate can differ. "
        "LOF uses feature scaling fitted only on the training windows. "
        "Scores from different methods are not directly comparable."
    )
    st.write(
        "A window triggers an alert when its score exceeds the threshold "
        "or it contains at least five recorded failed SSH "
        "authentication events."
    )
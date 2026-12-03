"""Web dashboard for analyzing Ubuntu journal logs."""

import sqlite3
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import plotly.graph_objects as go
import streamlit as st

from history import load_history, save_analysis
from main import analyze

st.set_page_config(
    page_title="Log Anomaly Detector",
    page_icon="📊",
    layout="wide",
)

st.title("Log Anomaly Detector")
st.write(
    "Analyze Ubuntu journal logs to identify unusual activity "
    "and repeated authentication failures."
)

with st.expander("File requirements"):
    st.write(
        "Upload two journalctl JSONL exports from the same Ubuntu host. "
        "The reference should represent ordinary activity and contain "
        "at least 30 populated five-minute windows."
    )
    st.write(
        "Monitoring windows must occur after all reference windows. "
        "HDFS benchmark files are not supported by this page."
    )

with st.form("analysis_form"):
    st.subheader("Upload logs")

    left, right = st.columns(2)

    with left:
        reference_file = st.file_uploader(
            "Reference logs",
            type=["jsonl"],
            help="Earlier logs representing ordinary system activity.",
        )

    with right:
        monitoring_file = st.file_uploader(
            "Monitoring logs",
            type=["jsonl"],
            help="Later logs that you want to check for anomalies.",
        )

    submitted = st.form_submit_button(
        "Analyze logs",
        type="primary",
        use_container_width=True,
    )

if submitted:
    st.session_state.pop("analysis_result", None)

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
                    )

                    report = analyze(args)

                if report.empty:
                    raise ValueError(
                        "No monitoring windows are available for analysis."
                    )

                reasons = []

                for ml, auth in zip(
                    report["ml_alert"],
                    report["auth_alert"],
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

        except (OSError, ValueError, KeyError) as error:
            st.error(f"Analysis failed: {error}")

        else:
            try:
                save_analysis(
                    reference_file.name,
                    monitoring_file.name,
                    report,
                )
            except (OSError, sqlite3.Error):
                st.warning(
                    "Analysis completed, but its summary could not "
                    "be saved to history. You can still download the report."
                )

if "analysis_result" in st.session_state:
    report = st.session_state["analysis_result"]

    st.subheader("Analysis results")

    first, second, third = st.columns(3)

    first.metric(
        "Analyzed windows",
        len(report),
    )
    second.metric(
        "Windows with alerts",
        int(report["is_anomaly"].sum()),
    )
    third.metric(
        "Recorded failed authentications",
        int(report["failed_auth"].sum()),
    )

    st.caption(
        "Each row represents one populated five-minute interval. "
        "An alert indicates unusual activity, not a confirmed attack."
    )

    st.subheader("Activity timeline")

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=report.index,
        y=report["anomaly_score"],
        mode="lines+markers",
        name="Anomaly score",
        line=dict(color="#2563EB", width=3),
        marker=dict(size=9),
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

    unusual = report.loc[report["ml_alert"]]

    fig.add_trace(go.Scatter(
        x=unusual.index,
        y=unusual["anomaly_score"],
        mode="markers",
        name="ML alert",
        marker=dict(
            color="#E11D48",
            size=13,
            line=dict(color="white", width=2),
        ),
        hovertemplate=(
            "%{x|%d %b %Y, %H:%M} UTC"
            "<br>ML alert"
            "<br>Score: %{y:.6f}<extra></extra>"
        ),
    ))

    upper = max(
        float(report["anomaly_score"].max()),
        threshold,
    )

    fig.update_layout(
        height=420,
        margin=dict(l=20, r=20, t=45, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.08,
            x=0,
        ),
        xaxis_title="Window start (UTC)",
        yaxis_title="Anomaly score",
        yaxis_range=[0, upper + 0.08],
        hovermode="closest",
    )

    fig.update_xaxes(
        tickformat="%H:%M",
        showgrid=False,
    )
    fig.update_yaxes(
        gridcolor="rgba(148,163,184,0.2)",
    )

    if len(report) == 1:
        moment = report.index[0]

        fig.update_xaxes(range=[
            moment - timedelta(minutes=5),
            moment + timedelta(minutes=5),
        ])

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "displaylogo": False,
            "scrollZoom": True,
        },
    )

    st.caption(
        "Red markers indicate scores above the model threshold. "
        "Authentication alerts are listed separately in the table."
    )

    st.subheader("Window details")

    show_alerts_only = st.checkbox(
        "Show only windows with alerts"
    )

    if show_alerts_only:
        visible = report.loc[report["is_anomaly"]]
    else:
        visible = report

    st.dataframe(
        visible,
        use_container_width=True,
    )

    st.download_button(
        "Download full CSV report",
        data=report.to_csv().encode("utf-8"),
        file_name="log_analysis_report.csv",
        mime="text/csv",
    )

    with st.expander("How the analysis works"):
        st.write(
            "Isolation Forest learns from the first 80% of reference "
            "windows. The remaining 20% are used to select a threshold "
            "with a target calibration alert rate of 5%. "
            "The actual alert rate can differ."
        )
        st.write(
            "A window triggers an alert when its anomaly score exceeds "
            "the threshold or it contains at least five recorded failed "
            "SSH authentication events."
        )

st.divider()

with st.expander("Analysis history", expanded=False):
    st.caption(
        "The latest 100 successful analyses. Times are shown in UTC."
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

    except (OSError, sqlite3.Error):
        st.error("Could not load analysis history.")

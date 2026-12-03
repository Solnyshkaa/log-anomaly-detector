"""Web interface for analyzing Ubuntu journal exports."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import streamlit as st

from main import analyze
from history import save_analysis, load_history

st.set_page_config(
    page_title="Log Anomaly Detector",
    layout="wide",
)

st.title("Log Anomaly Detector")
st.write(
    "Analyze Ubuntu journal logs to identify unusual activity "
    "and repeated authentication failures."
)

st.info(
    "Upload two journalctl JSONL exports. "
    "The reference should represent ordinary activity and contain "
    "at least 30 populated five-minute windows. "
    "Monitoring windows must occur after all reference windows."
)

with st.form("analysis_form"):
    reference_file = st.file_uploader(
        "Reference logs",
        type=["jsonl"],
        help="Earlier logs representing ordinary system activity.",
    )

    monitoring_file = st.file_uploader(
        "Monitoring logs",
        type=["jsonl"],
        help="Later logs that you want to check for anomalies.",
    )

    submitted = st.form_submit_button("Analyze logs")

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

                report["alert_reason"] = [
                    "Unusual activity; repeated authentication failures"
                    if ml and auth
                    else "Unusual activity"
                    if ml
                    else "Repeated authentication failures"
                    if auth
                    else "No alert"
                    for ml, auth in zip(
                        report["ml_alert"], report["auth_alert"]
                    )
                ]

                st.session_state["analysis_result"] = report
                save_analysis(
                    reference_file.name,
                    monitoring_file.name,
                    report,
                )

        except (OSError, ValueError, KeyError) as error:
            st.error(f"Analysis failed: {error}")

if "analysis_result" in st.session_state:
    report = st.session_state["analysis_result"]

    st.subheader("Analysis results")

    first, second, third = st.columns(3)
    first.metric("Analyzed windows", len(report))
    second.metric("Windows with alerts", int(report["is_anomaly"].sum()))
    third.metric(
        "Recorded failed authentications",
        int(report["failed_auth"].sum()),
    )

    st.caption(
        "Each row represents one populated five-minute interval. "
        "An alert indicates unusual activity, not a confirmed attack."
    )

    st.subheader("Anomaly scores")
    st.line_chart(report[["anomaly_score", "threshold"]])

    show_alerts_only = st.checkbox("Show only windows with alerts")
    visible = report.loc[report["is_anomaly"]] if show_alerts_only else report

    st.dataframe(visible, use_container_width=True)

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
st.subheader("Analysis history")
st.caption("The latest 100 successful analyses. Times are shown in UTC.")

try:
    history = load_history()

    if history.empty:
        st.info("No saved analyses yet.")
    else:
        st.dataframe(history, use_container_width=True)
except Exception:
    st.error("Could not load analysis history.")

\# Prospective Ubuntu Validation Plan



\## Purpose



Evaluate the current detectors on newly collected Ubuntu journal

logs after fixing the implementation and experiment procedure.



This is a controlled single-VM study, not a production deployment.



\## Methods



\- Isolation Forest

\- Local Outlier Factor with training-only feature scaling

\- Authentication rule: at least five recognized failed SSH

&#x20; authentication events in a five-minute window



Both models use the same reference and monitoring files.



\## Reference period



Collect ordinary Ubuntu activity without deliberate error bursts

or synthetic authentication messages.



Use at least 30 populated five-minute windows.

Record the actual duration and number of populated windows.



Do not remove ordinary warnings or errors merely because they

increase anomaly scores.



\## Monitoring periods



Monitoring must start in a later five-minute window than the

last reference window.



1\. Ordinary activity:

&#x20;  Collect at least 30 minutes without deliberate injections.

&#x20;  Record the activities performed.



2\. Controlled error burst:

&#x20;  Generate 100 clearly tagged synthetic error messages within

&#x20;  one five-minute window.



3\. Synthetic authentication messages:

&#x20;  Use a separate JSONL test file containing clearly marked

&#x20;  synthetic authentication failures.

&#x20;  Do not describe this as a real SSH attack.



Record scenario times and counts before running the detectors.



\## Fixed settings



\- Five-minute populated windows

\- First 80% of reference windows for training

\- Last 20% for threshold calibration

\- Target calibration alert rate: 0.05

\- Existing model parameters remain unchanged



Do not tune parameters after inspecting monitoring results.

Any later changes require a separately reported experiment.



\## Measurements



For each method, record:



\- Number of monitoring windows

\- Number of model alerts

\- Number of authentication rule alerts

\- Alerts overlapping controlled scenarios

\- Alerts outside controlled scenarios

\- Source messages associated with each alert



Investigate alerts during ordinary activity manually.

Do not automatically label all of them as false positives.



\## Interpretation



Controlled scenarios test whether the implemented mechanisms

respond to known injected events.



Without complete ground-truth labels, ordinary monitoring logs

do not support a reliable overall precision, recall, or

false-positive-rate estimate.



HDFS block-level metrics and Ubuntu window-level observations

must be reported separately.



\## Reproducibility



Record the Git commit, package versions, VM configuration,

collection boundaries, and commands used.



Keep raw logs local. Commit the procedure and aggregate results.


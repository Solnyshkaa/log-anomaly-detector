# Synthetic error burst experiment

## Procedure
Used logger to add 100 synthetic error-level messages
to the Ubuntu VM journal with the tag thesis-demo.
Analyzed the exported journal using the existing reference data.

## Observed result
- Window start: 2026-11-30 07:30 UTC.
- Total events: 103.
- Error-level events: 100.
- Failed authentication events: 0.
- Anomaly score: 0.6549663506262603.
- Threshold: 0.6533680847889902.
- ML alert: true.
- Authentication rule alert: false.

## Interpretation
Isolation Forest flagged this window.
The score was slightly above the threshold.
This single controlled experiment does not establish
overall detection accuracy.

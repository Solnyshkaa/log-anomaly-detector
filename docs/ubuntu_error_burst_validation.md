# Prospective Ubuntu Error Burst Validation

## Procedure

The previously frozen reference dataset was used without changing
model parameters or calibration settings.

A controlled burst submitted 100 synthetic user.err messages
tagged thesis-validation-error.

The exported five-minute window started at
2026-12-03 19:10 UTC and contained:
- 115 valid records
- 100 error-level records
- 100 records with the experiment tag
- 0 recognized failed authentication events

## Results

| Method | Score | Threshold | Model alert |
|---|---:|---:|---|
| Isolation Forest | 0.7824 | 0.7297 | Yes |
| LOF | 125.4812 | 21.9374 | Yes |

The authentication rule did not trigger.

## Interpretation

Both models flagged the window containing the injected error burst.
Scores use different scales and must not be compared numerically
between methods.

This is one successful controlled functional test, not an estimate
of overall precision or recall. The messages were synthetic and
do not demonstrate a real attack or service failure.

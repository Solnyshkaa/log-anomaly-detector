# Synthetic Authentication Failure Experiment

## Purpose

Check whether the authentication rule detects repeated failed
SSH authentication messages when Isolation Forest does not.

## Procedure

Generate synthetic journal exports:

    .venv/bin/python main.py demo --output data/auth_demo

Upload reference.jsonl and monitor.jsonl from data/auth_demo
to the web application and select Analyze logs.

## Observed results

- Monitoring windows: 12
- Windows with alerts: 3
- Recorded failed authentication events: 16
- Model threshold: approximately 0.6417

At 07:15 UTC, the synthetic window contained 24 events,
including 16 failed authentication messages.

Its anomaly score was approximately 0.5317, below the threshold.
Isolation Forest did not flag this window.

The authentication rule flagged it because the number of failed
authentication events exceeded the rule threshold of five.

Isolation Forest also flagged the ordinary synthetic windows
at 06:40 and 07:10 UTC. These were false positives relative
to the intended synthetic scenario.

## Conclusion and limitations

The authentication rule detected the injected scenario that
Isolation Forest missed. The experiment also exposed false
positives from the model.

This was a functional test using generated messages.
It was not a real SSH attack or a measurement of performance
on production authentication logs.

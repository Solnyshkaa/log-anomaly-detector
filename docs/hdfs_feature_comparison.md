# HDFS Feature Comparison

## Goal

Compare Isolation Forest with basic and extended log features,
and compare both versions with a warning/error count baseline.

## Dataset and split

The HDFS dataset contains logs labeled by block ID.
Each observation represents one block, not one log line.

- Normal training blocks: 334,933
- Normal validation blocks: 111,645
- Normal test blocks: 111,645
- Anomalous test blocks: 16,838
- Labels without matching log records: 0
- Random state: 42

Both Isolation Forest models were trained only on normal blocks.
Thresholds were selected using normal validation data, with a
target alert rate of 5%. Actual rates differ because predictions
use a strict comparison and some scores are tied.

## Features

Basic features:
- Number of log lines
- Number of INFO messages
- Number of WARN messages
- Number of ERROR or FATAL messages

Extended features also include:
- Counts of messages matching selected exception, failure,
  timeout, received, and deletion terms
- Number of unique logging components

## Results

| Method | Precision | Recall | F1 | Average precision |
|---|---:|---:|---:|---:|
| Basic Isolation Forest | 0.5441 | 0.2763 | 0.3665 | 0.3836 |
| Extended Isolation Forest | 0.5343 | 0.2947 | 0.3799 | 0.4188 |
| Warning/error count | 0.1434 | 0.0415 | 0.0644 | 0.1683 |

The extended model detected 4,963 anomalous blocks, compared
with 4,653 for the basic model. False positives increased
from 3,899 to 4,325.

## Interpretation and limitations

The additional features produced a modest improvement in recall,
F1, and average precision, while precision decreased slightly.
The extended model still missed approximately 70.5% of anomalies.

This is an exploratory comparison because test results were
inspected before the additional features were selected.
An independent evaluation is needed for final performance claims.

Blocks were split randomly. This experiment does not measure
performance on future time periods or on other systems.
HDFS block-level results do not directly establish performance
on Ubuntu journal time windows.

## Saved results

results/hdfs_feature_comparison.json

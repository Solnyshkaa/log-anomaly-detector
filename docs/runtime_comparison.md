# Preliminary Runtime Comparison

## Procedure

The same Ubuntu journal reference and monitoring files were
processed on a physical Windows host and an Ubuntu virtual machine.

Each environment performed three sequential command-line runs.
Elapsed time included Python startup, imports, log processing,
model training, scoring, and CSV/HTML report writing.

## Environments

Windows:
- Physical host with approximately 32 GB RAM
- Python 3.12.10

Ubuntu:
- VirtualBox VM configured with 4 vCPUs and 8 GB RAM
- Python 3.12.3

Both environments:
- NumPy 2.5.5
- pandas 2.3.3
- scikit-learn 1.9.1

## Input files

- Reference: data/vm/reference.jsonl, 5,823,150 bytes
- Monitoring: data/vm/experiment.jsonl, 125,574 bytes

## Results

| Run | Windows elapsed seconds | Ubuntu VM elapsed seconds |
|---|---:|---:|
| 1 | 2.489 | 2.908 |
| 2 | 2.768 | 1.573 |
| 3 | 2.592 | 1.754 |
| Mean | 2.616 | 2.078 |

## Limitations

These are preliminary measurements on a small input.
The host and VM have different resource allocations.
Background activity and caching were not controlled.
The measurements do not isolate operating-system performance.

Memory consumption was not measured. Larger-input experiments
are required before making scalability or lightweight-operation
claims.

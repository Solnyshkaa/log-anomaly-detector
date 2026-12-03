\# System Architecture



\## Purpose and scope



The prototype helps a user review Ubuntu system logs, identify

unusual five-minute intervals, and inspect related messages.



The application can run on Windows or Ubuntu. Its current input

format is an Ubuntu journalctl JSONL export. Running the application

on Windows does not provide support for Windows Event Logs.



The current workflow is file-based. Collection, analysis, and

investigation are started manually. Continuous monitoring and

automatic incident response are not implemented.



\## Components



| File | Responsibility |

|---|---|

| collect.sh | Export a selected period from the Ubuntu journal |

| features.py | Validate records, calculate features, and prepare message details |

| detector.py | Train and score Isolation Forest or LOF |

| main.py | Run command-line analysis and coordinate detection |

| app.py | Upload files, display results, and investigate intervals |

| history.py | Store summaries, reports, and monitoring messages in SQLite |

| benchmark.py | Compare detectors on labeled HDFS blocks |

| repeat\_hdfs.py | Repeat HDFS experiments with predefined seeds and cached features |

| measure\_resources.py | Measure command runtime and sampled process-tree RSS |



\## Journal analysis workflow



1\. Export reference and monitoring logs from the same Ubuntu host.

2\. Upload both JSONL files and select a detection method.

3\. Validate records and aggregate them into five-minute UTC windows.

4\. Train the selected model on the first 80% of reference windows.

5\. Select a threshold using the remaining 20% of reference windows.

6\. Score the later monitoring windows.

7\. Apply the authentication detection rule independently.

8\. Display alerts and allow inspection of related source messages.

9\. Save the report and monitoring message details in local SQLite.



Only populated windows are included. Empty intervals are not

filled with zeros.



\## Journal features



| Feature | Definition |

|---|---|

| events | Number of valid records in the window |

| warnings | Number of records with priority 4 |

| errors | Number of records with priority 0 through 3 |

| failed\_auth | Recognized failed authentication messages from sshd or sshd-session |



The authentication feature recognizes messages containing

"failed password" or "authentication failure", ignoring case.

It does not cover every possible authentication failure format.



\## Detection methods



Isolation Forest uses 100 estimators and random\_state=42.



LOF uses novelty detection. StandardScaler is fitted only on

training windows. The number of neighbors is the smaller of

20 and the training sample count minus one.



For both methods, higher reported scores indicate more unusual

observations. Scores are not probabilities, and their numerical

scales must not be compared directly between methods.



The model threshold is the 95th percentile of calibration scores

when the target alert rate is 0.05. A model alert requires a score

strictly above this threshold. Tied scores can make the actual

calibration alert rate differ from the target.



The authentication rule triggers when a window contains at least

five recognized failed authentication events.



The combined alert is:



&#x20;   model\_alert OR authentication\_alert



\## Investigation and storage



The user can select a window and inspect its timestamp, service,

severity level, and message text. Search and error-level filters

help narrow the displayed records.



Related messages provide context for investigation. They do not

constitute an explanation of individual model feature contributions.



SQLite stores analysis summaries, full CSV reports, and extracted

monitoring message details. Reference log contents are not saved

by this history workflow.



Older history entries may lack reports or message details.

Opening a saved report does not retrain the model.



\## Separate HDFS evaluation



HDFS evaluation uses labeled block IDs as observations, rather

than Ubuntu five-minute windows.



The bounded method comparison uses four block-level features:

line count, INFO count, warning count, and error count.



HDFS metrics must be reported separately from Ubuntu functional

tests. They do not directly establish security detection quality

on Ubuntu hosts.



\## Current limitations



\- Manual file export and analysis

\- No automatic collection from multiple hosts

\- No Windows Event Log parser

\- No user authentication or access roles

\- No storage retention policy

\- No confirmed production deployment

\- Preliminary resource measurements on small journal inputs

\- Exploratory HDFS evaluation with random block splits


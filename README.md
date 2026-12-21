# IOHBenchmark

An Event-Aware Benchmark for Standardized Intraoperative Hypotension Prediction Across Heterogeneous Internet of Medical Things Monitoring Streams

![img](fig/图1_01.png)

## ABSTRACT

Intraoperative hypotension (IOH) prediction from continuous physiological streams is a core early-warning function of Internet of Medical Things (IoMT) systems. However, existing IoMT-based IOH prediction systems perform suboptimally and inconsistently across heterogeneous monitoring environments, because differences in monitoring devices and inconsistencies in preprocessing, temporal alignment, and sampling protocols undermine model generalizability and deployment reliability. Conventional point-wise error metrics also poorly characterize clinically meaningful sustained hypotensive events. To address these gaps, we first developed a unified event-aware benchmark that standardizes cohort construction, signal processing, task definition, and evaluation for IOH prediction across heterogeneous IoMT settings. The benchmark includes two complementary cohorts: VitalDB-IOH, with 1,810 surgical cases from public high-resolution monitoring data, and the Perioperative Database (PODB), a real-world cohort of 22,562 surgical cases with broad clinical coverage collected from routine hospital IoMT systems. Building on this benchmark pipeline, we further designed a joint evaluation framework that quantifies mean arterial pressure (MAP) forecasting accuracy, hypotension episode detection, onset localization, and interval consistency. Experiments across representative architectures, sampling resolutions, and prediction horizons revealed substantial discordance between point-wise numerical accuracy and event-level clinical performance. Lower MAP errors did not reliably translate into better event detection or interval reconstruction. In a blinded assessment by five senior anesthesiologists, 65.0% of judgments favored the event-level F1-score over the mean absolute error. This work provides a standardized, reproducible testbed for developing and evaluating IOH prediction algorithms in heterogeneous IoMT environments.

![img](fig/图2_01.png)


VitalDB-IOH is derived from the public VitalDB database. The original data are publicly available under VitalDB's official data use terms.

[vitaldb.net/dataset/?query=overview](https://vitaldb.net/dataset/?query=overview)

- [X] Add initial VitalDB-IOH cohort construction and preprocessing scripts, including JSONL export.
- [ ] Complete configuration examples and usage instructions for cohort construction and preprocessing.
- [ ] Release code implementing event-level evaluation metrics for intraoperative hypotension prediction.

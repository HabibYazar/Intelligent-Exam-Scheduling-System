# Verified synthetic benchmark results

Source: [CI run 49546470564](https://github.com/HabibYazar/Intelligent-Exam-Scheduling-System/actions/runs/49546470564), commit `07e21e70418970bc32af5a1d9afcc1a5b0067a51`, seed 42, 15 days, two slots per day, one-day instructor availability. All solver results independently validated.

| People | Exams | Solver status | Wall seconds | Peak RSS MiB | Room utilization | Student overlaps |
|---:|---:|---|---:|---:|---:|---:|
| 500 | 60 | OPTIMAL | 0.053 | 118.76 | 81.32% | 0 |
| 2500 | 200 | OPTIMAL | 0.468 | 159.56 | 85.25% | 0 |
| 10000 | 600 | OPTIMAL | 8.011 | 430.94 | 88.45% | 0 |

The 50,000-person / 2,000-exam constructed witness was independently validated in 0.725 seconds, with zero student overlaps. This is not a solver timing. These controlled synthetic workloads do not establish real institutional performance or production readiness.

Backend and frontend checks passed; Docker browser E2E failed during Playwright installation on unsupported Ubuntu 26.04, before executing the browser scenario. Release remains gated on a successful E2E run.

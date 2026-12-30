# V6 Results — 29 Dec 2026
**ARA champion unchanged (V5), V6 economic layer research only.**
## ARA ranker test (20 days, 60 Top3 picks per checkpoint)
| WITA | V5 hits | New ranker hits | Selected |
|---|---:|---:|---|
| 10:10 | 5 | 4 | V5 |
| 10:20 | 6 | 5 | V5 |
| 10:35 | 7 | 6 | V5 |
Candidate ranker did not improve calibration objective; retained V5 at all checkpoints. No claim of improved ARA hit rate.
## Economic model, same selection size and gate
| WITA | V5 mean net per modeled fill | V6 EV mean net per modeled fill | V5/V6 modeled fills |
|---|---:|---:|---:|
| 10:10 | -1.70% | -0.41% | 38/21 |
| 10:20 | -1.55% | -0.76% | 30/13 |
| 10:35 | -1.91% | -1.55% | 32/20 |
60 candidates per model each checkpoint. Net per pick with -3% hypothetical penalty for unverified outcomes:
| WITA | V5 | V6 | V6 additional fee/tick stress |
|---|---:|---:|---:|
| 10:10 | -1.18% | -0.39% | -0.78% |
| 10:20 | -0.78% | -0.32% | -0.57% |
| 10:35 | -1.12% | -0.62% | -0.93% |
V6 filled/no-fill/unverified: 21/34/5, 13/44/3, 20/38/2. Positive filled results 9,3,1. Lower loss partly reflects fewer modeled fills, and fills aren't actual broker executions. 20 retrospective test dates reused from V5. 
Fill classifier test ROC-AUC 65.39% / 67.35% / 67.45%; only a simulated label. Calibration gate failed all 3; no positive economically validated trading strategy. Order book feature ingestion synthetic tests passed; no real depth or fitted depth model.
## Quality
20 software unit tests passed; stale snapshot rejected; synthetic valid snapshot scoring tested. V3/V4 forecasts for Dec29 preserved, no real EOD or intraday outcome yet. No new market data. 

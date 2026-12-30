# V5 — Backtest & status 29 December 2026
**V5 adds intraday evidence; V4 pre-open preserved. No 29 Dec intraday data yet.**

## Coverage
313 stocks, 59 sessions, 48,811 stock-checkpoint rows. Daily inventory 946, scored 698 (V4). No fresh expansion (Yahoo HTTP429). Test 20 later sessions, 24 Nov–21 Dec; model designs/test period previously inspected, not independent prospective evaluation.

## Same-checkpoint ranking, Top 3 (60 picks each)
| WITA | Prior daily (V3+V4) | Opening-only V5 | Fusion V5 |
|---|---:|---:|---:|
| 10:10 | 2/60 | 3/60 | 5/60 |
| 10:20 | 2/60 | 5/60 | 6/60 |
| 10:35 | 2/60 | 8/60 | 7/60 |
10:35 opening-only wins Top 3; fusion improves average precision slightly. No claim selecting best checkpoint with benefit of hindsight. Actual positive counts at 10:10/20/35: 25/24/20.

## Paired with old V3 intraday 10:20, same sample
5,422 candidates; 5,414 verified; 24 ARA after opening.
| Metrik | V3 opening | V5 fusion |
|---|---:|---:|
| ROC-AUC | 70.64% | 86.51% |
| Average precision | 14.11% | 12.21% |
| Top 1 | 3/20 | 4/20 |
| Top 3 | 6/60 | 6/60 |
| Top 5 | 7/100 | 6/100 |
| Top 10 | 8/200 | 8/200 |
No clear consistent win vs V3. Daily prior alone Top3 2/60, so opening evidence helpful. Top3 V5 10:20 Wilson descriptive interval 4.66–20.15%; small sample, correlated observations. Headroom≥5%, MID/LIQUID at 10:20: V5 6/60 vs daily 2/60. ARA hit≠tradability.

## Time Machine, V5 fusion, 3 picks/day after fixed risk gate
| WITA | Selected | Hypothetical fills | No fill | Unverified | TP | Mean net per fill |
|---|---:|---:|---:|---:|---:|---:|
| 10:10 | 60 | 38 | 20 | 2 | 7 | -1.70% |
| 10:20 | 60 | 30 | 30 | 0 | 7 | -1.55% |
| 10:35 | 60 | 32 | 26 | 2 | 5 | -1.91% |
Fee 0.40% combined; one tick each side; next-bar simulation, no actual observed queue/spread. No strategy passes profitability gate. Do not enable entry.

## Verification
16 unit tests pass; synthetic valid snapshot scores, stale archive rejected; future bars cannot modify fixed-checkpoint feature. V3/V4 daily forecasts preserved, V5 opening ledger only freezes actual fresh supplied snapshots. All prospective counts at zero. No live orderbook/Kronos inference.

## Decision
V5 adds a separate opening confirmation layer (paper research); no promotion as automatic or independent trade signal. Compare against prior and V3 opening over at least 30 independent trading sessions on identical universe and verified source. Data breadth, event history and live/orderbook feed matter more than further feature accumulation; no probability when data are absent.

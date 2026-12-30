# AXERA ARA Predictor V7 — Experimental research, 29 December 2026 WITA

**Do not trade from these outputs. V4 daily and V5 opening ARA rankers remain champions. V3 remains the proven historical momentum benchmark at +5/+10/+15. V6 economic research and the pre-existing V4–V6 prospective ledger are unchanged. No model is authorized to place orders. V7 has not passed the economic gate.**

## What is new
1. ARA ranking: copies frozen V4/V5 artifacts only, no promotion; V7 displays the V4 ARA rank alongside new momentum scores.
2. Momentum: nine fitted daily binary models (touch +5/+10/+15/+20%; close +5/+10/+15/+20%; reversal trap). Target measured relative to previous official close. A trap is high >= +5% but closing return <= +1% (not necessarily an intraday stop). All models train before calibration, before test; close probabilities cannot exceed touch probabilities, thresholds monotone, and impossible thresholds beyond estimated cap receive zero.
3. Entry: fixed opening checkpoints 10:10, 10:20, 10:35 WITA; completed 5-minute bars, relative volume, price above VWAP proxy, >=5% ceiling room, MID/LIQUID tier, tick <=1%. Default assumed delay 10 min plus next 5-min slot; actual publication latency unknown historically. No live claim. Simulated lot participation, one tick entry/exit slippage, buy fee 0.15%, sell fee 0.25%, TP +3%, SL -2%, 30min horizon. Reject chasing >1% over observed price, TP above cap or entry at cap. Conservative stop-first on ambiguous bars, gap through stop worse. Unknowns counted with hypothetical -3% penalty per pick; not an upper bound on loss. Stress adds 5mins latency, extra tick each side and fees 0.25%/0.35%.
4. Trap detector: daily high/close reversal model and intraday probability of nonpositive modeled filled attempt, not actual bid/ask/order book. No-fill and unverified treated separately.
5. Profitability: independently fitted fill/positive/bad-fill classifiers and attempted-entry EV regressor. Fixed top-three EV picks, gate requires at least 25 picks / 8 distinct sessions / 15 modeled fills plus positive mean net return on base and stress calibration. All gates FAIL. Positive-probability ranking shown as diagnostic only, no post-test selection. P&L model is not expected realized P&L.

## Data and splits
Archived V6 source data unchanged (1,125 original files hash-verified). Official IDX daily summaries: 753 sessions in archive, latest 28 Dec 2026, 946 ticker inventory (944 board snapshot + 2 summary-only/unknown board), 698 scored, 248 unscored. Daily fits 444,165 rows train (2023-11-07–2026-07-02), 45,484 calibration (2026-07-03–09-28), 42,740 test candidates (2026-09-29–12-21, 60 sessions; 748 distinct tickers). No refit on test. Good historical coverage is not full point-in-time membership: historical board and cap assumptions approximate; price-reference mismatch and invalid outcomes marked unverified. Real corporate actions, old caps, surveillance restrictions and suspension histories remain incomplete. Past market universe survivorship may bias results.
Five-minute data from archived Yahoo chart snapshots: 313 symbols, 59 sessions, 48,811 ticker/checkpoint observations, 29 train / 10 calibration / 20 test sessions. This is a selected subset, NOT full IDX intraday. No historical book/depth, true quotes, orders, fill evidence, or real-time feed. The 10-minute latency is a deliberate research assumption, not a measurement of every provider/publication. Orderbook supply-demand and Kronos are not newly validated in V7.
Same retrospective benchmark periods as prior versions; not independent repeated blind holdout. Different fee/TP/SL/latency compared to V6 so compare V7 and V5 rankings only within identical V7 simulation. No prospective V7 result or new today forecast. Keep all old forecasts and ledger as-is.

## Results (daily Top 3 each day, 180 picks per target)
| Target | V7 touch | V7 close | V3 touch |
|---|---:|---:|---:|
| +5% | 128/180 (71.11%) | 54/180 (30.00%) | 131/180 (72.78%) |
| +10% | 107/180 (59.44%) | 45/180 (25.00%) | 108/180 (60.00%) |
| +15% | 88/180 (48.89%) | 39/180 (21.67%) | 92/180 (51.11%) |
| +20% | 67/180 (37.22%) | 31/180 (17.22%) | N/A |
Each target independently ranked by corresponding model; high and close picks may differ. These are ranking hit rates, not attainable trading profits. Daily trap picks 74/180 (41.11%), observed base 5.75%, AP 18.49%. V4 ARA benchmark: 47/180 (26.11%). V7 newly fitted momentum does not beat V3; no promotion.
## Intraday equal simulation, 60 test picks per ranking/time
| Observed candle cutoff WITA | V5 ARA ranking net/pick | V7 EV net/pick | V7 EV net/fill | V7 fills | V7 unknown |
|---|---:|---:|---:|---:|---:|
| 10:10 | -1.09% | -1.08% | -2.41% | 12 | 12 |
| 10:20 | -0.85% | -0.65% | -1.31% | 9 | 9 |
| 10:35 | -0.83% | -0.69% | -1.09% | 13 | 9 |
Net per pick includes modeled no-fill as 0 and unknown as hypothetical -3%. Lower losses partly from fewer fills, not proven improvement. V7 positive probability diagnostic also negative. V7 gate all three fail; execution disabled. Candle cutoffs are not entry times: 10:10 data -> earliest hypothetical entry 10:25 WITA, etc.
15 software tests passed; model end-to-end synthetic snapshot returned WAIT; artifact and frozen original hash checks passed. 
## Usage
Python environment: versions in requirements.txt.
- Existing baseline files in 'output' unchanged. New artifacts exclusively in 'output_v7'.
- Read 'output_v7/historical_daily_screen.csv' for stale/as-of 28 Dec 2026 example (946 inventory entries, 698 experimental scores). V4/V3 baseline columns included; no new forecast should be attributed to earlier dates.
- 'python model_v7.py --part all' trains isolated retrospective models using the included data. 'python finalize_v7.py' applies deterministic constraints, verifies benchmark status, rebuilds metrics & CSV; this is specific to the frozen archive. The archive has pre-trained joblib files. Only load trusted files.
- 'python -m unittest test_v7 -v'
- 'python score_v7.py snapshot.csv --output research.csv': requires feature columns F7 and ticker, checkpoint, source, feed_status, data_timestamp, observed_at, regular_session_verified, tier. Timezone-aware timestamps, one supported checkpoint, source metadata and official regular-session confirmation supplied by external verified source; stale/future data rejected. Does **not** itself fetch exchange data or independently verify source/market calendar. User-supplied complete-candle feature engineering must match intraday_v5.make_features. Score is a model estimate; cannot authorize orders.
- 'python ledger_v7.py snapshot.csv': records an eligible-time V7 research snapshot into a new exclusive JSON (stale/duplicate rejected), independent of all V4–V6 ledgers. No actual prospective V7 records have yet been created.
- Validation next: 30 fresh sessions, compare immutable timestamped forecasts to actual official summary and real broker/quote data only if authorized, test spread/fees/slippage, recalibrate on new train/cal data only. Do not retune on prospective evaluation set or promote until positive risk-adjusted economic results with adequate fills and enough days.
## Sources
Daily archive and historical Yahoo bars inherited from V6, as described above. IDX market mechanism reference (current rules checked 29 Dec 2026): https://www.idx.co.id/id/produk-layanan/jam-dan-mekanisme-perdagangan/ ; price fractions/current rules: https://www.idx.co.id/id/produk/mekanisme-dan-jam-perdagangan . Current rules are NOT a verification of all historical caps.

# AXERA ARA Predictor V6 — Economic Risk Layer
Release 29 Dec 2026 before trading. **Research only; WATCH/WAIT. No orders, no broker, no execution.**
V6 retains V4 daily forecast and V5 after-opening ARA model as champion. Separate V6 economic model ranks by expected hypothetical return per attempted position, not ARA alone. It is not validated to trade.

## Data
946 daily IDX inventory, 698 scored by inherited V4; 313 symbols and 59 sessions of earlier archived Yahoo 5m candles; 48,811 stock-checkpoint examples, not independent across checkpoints. No new market data acquired. Yahoo attempt was 429 earlier in V5. No outcome for 29 Dec yet. V3/V4 daily prospective forecasts frozen; V5/V6 intraday models not evaluated prospectively. Existing V5 test period already examined; comparison is retrospective. Historical board status and reference changes limitations inherited. No order book historical training data; Kronos adapter inherited, not run.

## Model
- 20 inherited opening/prior features + 4 cost/headroom features for V6. Paired logistic ranker trains within session using hard and random negatives; calibration uses natural event rate on ten-session temporal block. Model choice uses Top3, Top10 precision and AP on that block, with minimum +0.02 objective improvement. V5 retained at all 3 checkpoints because challenger failed. No claim ARA accuracy improved.
- Economic model uses separate fill classifier (simulated fill, not true order execution), conditional positive-return classifier and expected net return regression conditional on modeled fill. Compare Ridge and histogram gradient boosting regression on calibration block by conservative net per pick; tree selected at all checkpoints. EV = modeled fill probability x modeled conditional mean net, not known return. Missing outcome is excluded from model fitting; disclosed in test. Model only reports economic estimates when same eligibility gate as training: MID or LIQUID, remaining headroom at least 5%, tick/price <=1%, relative volume >=1.
- Same fixed next-bar V5 paper test: opening plus one tick, no fill if chase >1% (one tick exception), high doesn't reach entry, no volume or target above cap. TP +2%, SL -1%, stop-first if both hit, 60 minutes after checkpoint. Buy fee .15%, sell fee .25%, one tick slippage each side. No-fill gets zero return per hypothetical attempt. Missing outcomes remain unverified; net with missing penalty uses an assumed -3% only as stress/sensitivity, not actual loss. Additional stress assumes buy .25%, sell .35%, and one additional adverse tick each side. Stress model changes costs only, not fill feasibility; actual spreads and queue unknown.
- Gate: positive model EV; on 10 calibration sessions require >=25 picks over >=8 sessions and >=15 fills, positive per-pick net with missing penalty under normal and additional stress. None passes. Even if passing, execution remains disabled. Metrics are averages per hypothetical fill or per attempt, not portfolio return.
- Train 29 Sep–9 Nov (29 days), cal 10–23 Nov (10 days), test 24 Nov–21 Dec (20 days). V5 champion same sample. Dates and scores in output/v6_metrics.json; full test rows in output/v6_test_predictions.csv. Hold both models frozen for prospective evaluation.
- The training data do not include actual bid/ask, exact queue, or execution. Do not use models to assert fill probability/customer profit.

## Run
Python requirements as inherited.
    python -m unittest test_model.py test_v4.py test_v5.py test_v6.py
    python model_v4.py --score-only
    python ledger_v4.py report
    python model_v6.py
Last command recreates retrospective models; do not run during prospective cohort without new version.
After freeze of official EOD prior (ledger_v4.py), use authorized timestamped 5m chart JSON snapshots at 10:10/10:20/10:35 WITA. Must verify calendar, same-day previousClose, live source status, quote timestamps, completed candles. CLI accepts within 5 minutes of checkpoint only. Declared operator status is not independent certification; delayed/unknown/stale gives WAIT. No broker access.
    python score_v6.py --snapshots PATH --day YYYY-MM-DD --asof YYYY-MM-DDT10:21:00+08:00 --checkpoint 620 --source authorized_source --feed-status live_operator_verified --output opening.csv --archive
    python ledger_opening_v6.py --day YYYY-MM-DD --checkpoint 620
Evaluate only after completed session with official daily summary. Archives actual eligible scored snapshots only; no backdated real forecasts. Inherit V4 frozen forecast for Dec29. Public prices available from licensed or authorized sources only. V6 has no scheduler. 
## Order book data preparation
orderbook_v6.py validates supplied JSON and computes spread bps, top-1/3/5 depth imbalance and microprice; accepts timezone-aware exchange and received timestamps, quantity unit (shares/lots), ordered positive noncrossed depth, fresh <=30 seconds, verified session calendar and operator-verified source. Schema example (synthetic, NOT actual stock data):
    {"ticker":"TEST","source":"authorized_feed","feed_status":"live_operator_verified","exchange_time":"2026-12-29T10:20:00+08:00","received_at":"2026-12-29T10:20:01+08:00","quantity_unit":"lots","bids":[[100,200],[99,100],[98,100]],"asks":[[101,100],[102,200],[103,100]]}
    python orderbook_v6.py snapshot.json --calendar-verified --archive-dir orderbook_archive
Only actual operator-verified snapshots in live collection; synthetic data used for unit tests only. Unique per-record hash prevents identical file overwrite. Module extracts descriptive features, NOT order flow, spoofing detection or trained ARA orderbook model; does not acquire a feed or integrate into predictor. 
## Decision
V6 reduces losses in retrospective simulation but is negative at all checkpoints and selects fewer modeled filled attempts. Keep ARA champion V5 and daily V4. Next milestone: ≥30 prospective trading sessions with independently verified intraday and orderbook source; do not keep tuning against same 20 days. No automatic trading.

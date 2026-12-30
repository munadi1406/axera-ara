# AXERA ARA Predictor V5 — Intraday Fusion
Release: 29 December 2026, before trading. **Research-only, WATCH/WAIT. No broker access, no orders, no live feed integration.**

## Scope
V5 is a new intraday conditional ARA module layered on frozen V3/V4 EOD priors. V4 still provides the pre-open ranking for 946 IDX inventory rows (698 scored), and V5 DOES NOT change that ranking. V3/V4 daily prospective ledger remains intact; no result yet from 29 Dec. Intraday archive: 313 symbols, 59 sessions beginning 29 Sep and ending 21 Dec, 48,811 stock-checkpoint observations. Repeated checkpoints on the same stock/day are NOT independent. Yahoo Finance archive from earlier development, no actual order book. Attempted fresh 5m fetch returned HTTP 429; no live price supplied. Do not use old data as live.
- Three checkpoints: 10:10, 10:20, 10:35 WITA. Starts based on completed 5m candles and IDX regular opening at 10:00 WITA. No future bar/quote used in features.
- First 10:00 bar included for high, low and cap-touch checks, but excluded from volume/VWAP proxy due auction/feed artifacts. VWAP is a typical-price approximation, not official tick VWAP.
- 18 candle/daily-history features, two features from mean logit of V3/V4 out-of-sample daily scores and disagreement. Logistic classifier with regularization, impute missing rvol, calibration intercept fitted on separate 10-session block.
- Target: remaining-session touch of indicative ARA after checkpoint; stock that already touched cap excluded from ranking; verify daily reference, range, volume and actual high after close, not used as signal inputs.
- Fixed risk subset for paper trading: MID/LIQUID, headroom ≥5%, tick/price ≤1%, relative volume ≥1. Thin and other risks only WATCH. This is a research filter, not a signal.
- Historical point-in-time board status not available; inherited V3 limitations on labels, low price regime, corporate actions and snapshot board. V4 prior training cutoffs precede historical scored test dates, but model designs and the 20-session test period have already been reviewed during prior development; V5 retrospective is not a pristine independent holdout.
- Kronos optional adapter inherited, not run (no weights or model runtime). No orderbook features claimed; need authorized timestamped feed and historical depth.
- Current mechanics checked from official IDX: https://www.idx.id/id/produk-layanan/jam-dan-mekanisme-perdagangan . Sources V3/V4 daily summaries: https://www.idx.id/primary/TradingSummary/GetStockSummary?date=20261228&start=0&length=2000 ; archive Yahoo source chart API ticker-specific. Data may differ, validation guards report unverified.

## Run
Python and dependencies as requirements.txt. 
    python -m unittest test_model.py test_v4.py test_v5.py
    python model_v4.py --score-only
    python ledger_v4.py report
    python intraday_v5.py
The last command reproduces retrospective only; do not rerun in frozen prospective cohort.
After officially verified previous session ingested and pre-open daily ledger frozen, import user-authorized, timestamped chart JSON snapshots in Yahoo chart schema. No data acquisition through broker. Snapshots must include true same-day previousClose or regularMarketPreviousClose, regularMarketTime, symbol, timestamp start-aligned 5m OHLCV. Do not use chartPreviousClose (range reference). Actual feed status must be independently checked by operator. CLI refuses unknown/delayed or timestamp >5min, wrong session/checkpoint, missing required historical prior, missing complete opening candle, prior ARA. Operator must verify official trading calendar; ledger_v4 prior freeze requires that verification.
    python score_v5.py --snapshots /path/to/snapshots --day YYYY-MM-DD --asof YYYY-MM-DDT10:21:00+08:00 --checkpoint 620 --source authorized_feed_name --feed-status live_operator_verified --output opening.csv --archive
After session completion at/after 17:00 WITA and daily target summary ingested:
    python ledger_opening_v5.py --day YYYY-MM-DD --checkpoint 620
610/620/635 means minutes since midnight WITA. Only 5-min window following checkpoint accepted. Source status is operator-supplied, not a certified real-time feed. If feed-status delayed or unknown, WAIT no score. No claim of actual spread, bid/ask, broker flows, execution or fill. Missing/stale price is not an alert. Forecast ledger time and hash freeze scores for evaluation; not an externally trusted timestamp. No background scheduler or monitoring is created.

## Testing methodology and results
Train 29 Sep–9 Nov (29 sessions), calibrate 10–23 Nov (10), test 24 Nov–21 Dec (20). All 3 checkpoints evaluated separately, not selecting best checkpoint after test. Benchmark compares identical candidate rows; 10:20 match with prior V3 opening predictions. See REPORT.md, output/intraday_v5_metrics.json, full output/intraday_v5_test.csv. Scores are research estimates, not verified per-ticker probabilities. 20 test days/24 positives at 10:20 only, repeated checkpoints overlap.

Paper test: simulated next candle open plus one tick, no fill if price chases above signal close 1% (one-tick exception), high doesn't reach entry, target above cap or no volume; TP +2%, SL -1%, up/down tick rounding; stop-first conservatively if both hit; one tick exit slippage, buy fee 0.15% and sell fee 0.25%, time exit 60 min after checkpoint; missing needed future bars -> unverified. No bid/ask queue evidence. Mean net conditional simulated fill, not portfolio return or actual transaction. No profitable checkpoint in test. The model and execution are research-only. Do not promote from 20 retrospective days.

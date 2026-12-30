# AXERA ARA Predictor V3 — research release, 28 December 2026

**Status: DAILY SCREENER / PAPER RESEARCH. NOT AN EXECUTION SIGNAL.**  
As-of: IDX completed daily summary 2026-12-28. Next session forecast: 2026-12-29, subject to IDX calendar. The model and calibration are frozen using target outcomes no later than 2026-12-21. No broker access, orders, live tick monitoring or profit guarantees.

## Quick start
Python 3.12; install requirements from this release. From package root:
```
python -m pip install -r requirements.txt
python -m unittest test_model.py
python model.py --score-only
```
Open `output/screen_latest.csv` for full market inventory, `shortlist_broad.csv` and `shortlist_liquid.csv` for separate rankings. All probabilities are decimal fractions (0.05 = 5%). The standalone 29 December CSV has percentages explicitly named *_pct.

`model.py` without --score-only reproduces the fixed development/retrospective protocol; it overwrites metrics and the saved model. It is not an automatically refitting model and does not move the 21 Dec cutoff. To use a future session, ingest **every missed completed trading session**, in order, after verifying the official calendar:
```
python refresh.py --date YYYY-MM-DD
python model.py --score-only
python ledger.py freeze --target YYYY-MM-DD
# after target closing and ingestion:
python ledger.py evaluate --target YYYY-MM-DD
```
Do not freeze while the target market is open, or after outcome is known. Ledger stores immutable-by-script forecast files and hashes (not a cryptographic external timestamp). Refresh fetches the current company-profile board snapshot, checks response count/date and rejects replacement of existing summary. The column date is the feature date, not target date.

## Daily model
753 complete daily summaries (750 through Dec 21, plus three through Dec 28). Expanded candidate universe: all stocks represented in latest summary or company profile, producing one status per ticker. Three liquidity tiers differentiate ranking quality and execution risk:
- LIQUID: trailing median daily value >=250 million IDR and at least 15 active sessions of 20. 
- MID: >=50 million IDR and 10/20 active.
- THIN: remaining eligible stock, potentially difficult to transact. ARA queues and inability to enter/exit are not modeled.

The regular-board probability model can score active stocks with reference/close >=50, sufficient history (>=6 observations) and plausible daily OHLC/cap. Missing pre-opening print (open=0) is encoded as missing gap instead of treating it as zero price or excluding active stocks. Other stocks remain explicit WATCH or WAIT, with current indicative cap if board known. No fabricated probabilities for low-priced regime, acceleration/special monitoring boards, or board changes not validated in the training snapshot. Current 28 Dec profile has 944 entries, summary 946. Papan snapshot from Dec 21 used for historical labels; not proof of each past board status. Eight profile entries differ between snapshots. Historical survivorship and board-change bias remain. Historical ARA for regular >=50 uses cap from exchange reference, rounded to permitted price grid; only matching reference and plausible high are verified. Future reference changes/corporate actions must be revalidated; invalid outcomes are retained in the candidate list and counted conservatively as unverified instead of silently removed before ranking.

HistGradientBoosting with 52 causal features, temporal train/calibration/test splits; logistic calibration uses logit and liquidity tier. Separate targets +5%, +10%, +15%, ARA, based on next-session high relative to previous close/reference, not returns achievable from an entry. Probabilities are made monotonic by clipping nested targets. Use these as ranking scores, not exact guarantees. Model outputs p for broad, mid and thin; never treat higher illiquid rank as a more executable trade. No confirmed historical bid-ask snapshots or broker summaries.

## Results and validation
See `REPORT.md`, `output/metrics.json`, `output/paired_common.json` and full prediction files. The 60-session development test (29 Sep–21 Dec) was already inspected during V2 development. V3 was iterated on it, so not a pristine holdout. The broader universe has a different base rate and should NOT be compared as a same-universe algorithm improvement; compare shared rows separately. The 22 Dec outcome was inspected during V2 audit and used as a diagnostic for coverage. The 23 and 28 Dec figures are retrospective scoring, not predictions published on those dates. They are only two sessions and were reviewed during development. Prospective evaluation begins with the saved 29 Dec forecast. New tests need many independent sessions and enough ARA hits.

## Intraday and Time Machine
`python intraday.py` reproduces independent historical opening-window research using Yahoo Finance 5m snapshots, 313 symbols, 59 sessions. Inputs at 10.20 WITA are completed bars 10.00–10.20, with volume features from 10.05–10.20 and historical relative volume from prior windows. Subsequent day high comes from IDX summary and label is considered valid only if the Yahoo opening candles fit the reported daily range and ARA had not been touched before the cutoff. The post-opening ARA model is exploratory; raw logistic output is not separately calibrated. TP-first model measures hypothetical trade at next bar open plus one tick, target +2% rounded up, SL −1% rounded down, conservative stop-first if both hit, one tick exit slippage, buy 0.15%/sell 0.25%; time exit by 11.20 WITA. Missing outcomes and non-fills are disclosed. No-fill if assumed entry not reached or target above cap. No additional live cost/queue guarantees. Selection threshold was considered on a separate calibration window, **no positive qualifying threshold**; module blocks execution and remains RESEARCH_ONLY.

Optional `score_opening.py --snapshots DIR --day YYYY-MM-DD --asof 'YYYY-MM-DDT10:22:00+08:00' --output FILE.csv` accepts user-supplied 5m snapshot files in Yahoo chart JSON format. Rejects incorrect/stale timestamp, incomplete opening window, non-regular board, price-reference mismatch or prior cap hit. Default maximum quote age 5 minutes, requiring completed 10.20 WITA candle; does not treat source as licensed live feed or support other entry windows. Its scores are experimental only; it never issues entry or sends orders. Historical opening model is NOT the daily ARA score.

## Kronos and order book
`kronos_adapter.py --help` is an optional independent connector to locally installed Kronos repo and weights. It follows the earlier batch interface but inference was not run in this release because the weights/repo are absent. It rejects insufficient/reference-discontinuous history; no Kronos score is fused with V3 without prospective ablation against base model. No order book/broker data provided; no bid-ask feature was trained or simulated. Obtain authorized timestamped snapshots before integrating. Do not infer order flow from volume alone.

## Data sources
- IDX official daily summaries: https://www.idx.id/primary/TradingSummary/GetStockSummary?date=20261228&start=0&length=2000
- Current board/profile: https://www.idx.id/primary/ListedCompany/GetCompanyProfiles?start=0&length=2000
- Rules: https://www.idx.id/id/produk-layanan/jam-dan-mekanisme-perdagangan ; low price regime effective 28 Sep 2026, so not pooled with older regimes.
- Calendar: https://www.idx.id/id/berita/jadwal-libur-bursa
- Historical 5m: https://query1.finance.yahoo.com/v8/finance/chart/BMRI.JK?interval=5m&range=60d (ticker-specific; archive frozen Dec 21). Delayed/variable candle coverage; do not use archive as current quotes.
- Prior V2 artefacts included only for historical comparison, not treated as a model upgrade by renaming.

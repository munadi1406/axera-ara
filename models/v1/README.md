# AXERA ARA Predictor v1.0 (IDX)

Research only: predict whether an eligible standard-board stock will trade at its estimated upper auto-rejection price (ARA) at least once in the next exchange session. ARA hit does not imply an executable order, profitable trade, or ARA close. No brokerage access or automated orders.

## Reproduction
Python 3 with numpy, pandas, scikit-learn, joblib. Install dependencies from requirements.txt. Files in idx_300 are archived official IDX stock trading summaries (12 fields per row, see COLS in ara_model.py), compressed in this package. The included board_snapshot.json is a current IDX company/board snapshot.

From this directory:
```
python ara_model.py --data-dir idx_300 --board-file board_snapshot.json --output .
python ara_model.py --data-dir idx_300 --board-file board_snapshot.json --output . --predict-only
```
The first command retrains and evaluates the time-separated model; the second reuses the included fitted model and calibrator. To update after the close, download a complete official session summary as YYYY-MM-DD.json into idx_300. The script also accepts the original API response object with a data array. Validate session, freshness, row count, reference prices and board changes first. Do not add an incomplete or holiday summary. Reproduce the original evaluation before adding new sessions. Check applicable IDX rules and corporate actions before acting on estimates.
Source: https://www.idx.id/primary/TradingSummary/GetStockSummary?date=20261221&start=0&length=2000
Official trading rules: https://www.idx.id/en/products-services/trading/trading-hours-and-mechanism/

## Methods and limits
Gradient boosting + logistic probability calibration. Features are based only on information available through prior session close. Predicts a price touch in the next session, not tradable fill. Training, calibration, and test are separate chronologically; no random split. Final 60 sessions form the held-out test. Liquidity filter: at least 15 traded sessions in last 20, median prior 20-session traded value >= IDR 250 million; previous-session close and reference >= 50. Main, development and new-economy boards only. Current board snapshot applied to all historical sessions: historical changes and survivorship may bias results. Changed next-session references excluded from labeled history: corporate actions can affect today's estimates. No news, intraday candle, order book, queue, slippage, fee, or profit simulation.
ARA prices estimated using 35% (reference up to 200), 25% (above 200 up to 5000), and 20% (above 5000), rounded down to valid price fraction at the upper limit; official session-specific reference and exceptional rules take precedence. Do not use for special monitoring/acceleration boards or rights/other securities. Predictions are model probabilities, not guarantees; examine calibration bins and test hit rates in metrics.json.

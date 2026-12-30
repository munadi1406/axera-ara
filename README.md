# AXERA — IDX ARA Predictor & Swing Research

Versioned research snapshots for Indonesian equities. This is a research and paper-trading project, not a validated live trading system or financial advice. No automatic orders or broker integration.

## Repository guide

| Path | Status |
|---|---|
| `models/v1`–`models/v2` | Early daily ARA predictor experiments |
| `models/v3`–`models/v4` | Frozen daily ARA research; 30-session prospective validation is separate and ongoing |
| `models/v5`–`models/v6` | Experimental opening/intraday research, not validated with EOD-only data |
| `models/v7`–`models/v13` | Subsequent research variants and evaluations |
| `models/v14` | Intraday scalping research stopped; no further TP/SL grid optimization |
| `swing/v15` | Locked swing paper-trading infrastructure; historical backtest suspended after data-quality gate failure |
| `swing/v15-audit` | Data-quality gate implementation and report |
| `validation` | Frozen prospective runner, protocol, configuration and calendar (not active state) |

## Reproducibility and limitations

Source code, archived model artifacts, selected aggregate evaluation metrics and documentation are copied from the original versioned archives without refitting or modifying strategy rules. See each version's README and requirements for its environment. `PUBLIC_MANIFEST.json` records SHA-256 hashes, archive paths, and sizes of the published originals.

Raw licensed/vendor OHLCV and order-book data, training datasets, detailed forecast ledgers, active validation state, and changing paper-trading observations are not included. Some scripts require those original inputs and cannot be run directly from this public snapshot alone. This publication is not a new backtest, and no results have been regenerated. No new license is implied. Saved model binaries use joblib/pickle-style formats; load only from a trusted source and verify hashes.

The prospective ARA and V15 paper-trading protocols are unchanged. The repository is not connected to automated execution or a broker.


## Data recovery update — 30 December 2026 (WITA)

See [the Saham ID audit](research/data-quality/2026-12-30/SAHAM-ID-AUDIT.md), [aggregate results](research/data-quality/2026-12-30/summary.json), and [Stockbit feasibility report](research/data-quality/2026-12-30/STOCKBIT-FEASIBILITY.md).

- 991 registry entries audited, 983 with observations; 753 sessions and 712,849 matched rows.
- On 629,565 traded observations, 331,763 IDX Open values are missing/zero (52.70%). Yahoo contains 329,788 potential replacements, not independent verification.
- Quality Gate remains FAILED: lower OHLC coverage and per-symbol coverage, >2-tick discrepancies, and price consistency. Independent source, corporate actions and point-in-time boards remain unverified.
- A limited Stockbit inspection demonstrates historical daily data and recent first-trade verification feasibility; permissions for extraction/integration are not established. No broker data or raw Stockbit observations are published.
- No new model, refit, backtest, changes to locked V15 rules or active prospective validation. Historical V15 is still suspended.

The update includes aggregate audit statistics and reproduction code only. Raw provider datasets, ticker-date audit rows, credentials, and active research state remain excluded. Existing archived model files and their manifest are unchanged; see the supplementary manifest under the audit directory.

## Restore original daily data locally

Use [the local import guide](tools/README.md) and `tools/prepare_daily_data.py` with the authorized original V6 ZIP. The verified import creates lossless daily JSON, a flat CSV, session dates and a checksum manifest, without changing the models or publishing source records.

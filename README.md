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

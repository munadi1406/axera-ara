# Local daily data — AXERA V6

The public repository does not redistribute third-party market data. Obtain the
original authorized private archive `Axera-ARA-Predictor-v6.zip` separately.
Access to an archive does not grant publication or redistribution rights.

From the repository root (Python 3.11+; no additional packages needed):

```sh
python tools/prepare_daily_data.py --archive /path/to/Axera-ARA-Predictor-v6.zip --output models/v6/data
```

The importer verifies the original archive SHA-256 and exact session inventory,
preserves original JSON bytes, and refuses to overwrite existing data. It creates:

- `daily/YYYY-MM-DD.json`: original IDX daily records, 753 sessions, 2023-10-30 through 2026-12-28.
- `sessions.json`: original session list.
- `daily.csv`: flattened daily records, one ticker/date per row.
- `IMPORT_MANIFEST.json`: data inventory, counts, SHA-256 checksums.

CSV fields: date, ticker, previous, open, high, low, close, volume, value,
frequency, foreign_sell, foreign_buy, remarks. Zero and missing opening prices
are preserved, not imputed. JSON is the lossless source. Example research access
(with pandas installed separately):

```python
import pandas as pd
daily = pd.read_csv("models/v6/data/daily.csv", dtype={"ticker": str})
print(daily.shape)
```

Do not commit imported data; `**/data/` is ignored by Git. This is a data
reproduction utility, not a full reproduction of all V1–V15 experiments.
Board snapshots, intraday feeds, verified execution prices, corporate-action
adjustments and other original model dependencies are not created by this
utility. The historical V15 data quality gate remains failed; no reserved
holdout period is imported, no model is refitted, and prospective validation
is unaffected.

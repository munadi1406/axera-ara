"""Materialize authorized local AXERA V6 daily data; does not train or trade."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from zipfile import ZipFile

SHA256 = "c38d44e66243833eed41beb2aecfb0407ab8b16635c62b64defba1617e6f12e2"
PREFIX = "v6/data/"
COLUMNS = ("ticker", "previous", "open", "high", "low", "close", "volume",
           "value", "frequency", "foreign_sell", "foreign_buy", "remarks")


def prepare(archive, output):
    archive, output = Path(archive), Path(output)
    if output.exists():
        raise ValueError(f"Refusing to overwrite existing directory: {output}")
    with archive.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != SHA256:
        raise ValueError("Archive SHA256 mismatch; expected original V6 archive")
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=".axera-import-", dir=output.parent))
    try:
        with ZipFile(archive) as z, (temp / "daily.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(("date", *COLUMNS))
            sessions_raw = z.read(PREFIX + "sessions.json")
            dates = json.loads(sessions_raw)
            files = sorted(n for n in z.namelist() if re.fullmatch(
                re.escape(PREFIX) + r"daily/\d{4}-\d{2}-\d{2}\.json", n))
            if [Path(n).stem for n in files] != dates or len(dates) != 753 or dates[0] != "2023-10-30" or dates[-1] != "2026-12-28":
                raise ValueError("Unexpected session inventory")
            (temp / "daily").mkdir()
            (temp / "sessions.json").write_bytes(sessions_raw)
            manifest = {"archive_sha256": digest, "sessions": len(dates),
                        "start": dates[0], "end": dates[-1], "rows": 0,
                        "traded_rows": 0, "traded_missing_open": 0, "files": {}}
            tickers = set()
            for date, name in zip(dates, files):
                raw = z.read(name)
                rows = json.loads(raw)
                seen = set()
                for row in rows:
                    if not isinstance(row, list) or len(row) != len(COLUMNS) or not isinstance(row[0], str) or row[0] in seen:
                        raise ValueError(f"Malformed or duplicate row on {date}")
                    seen.add(row[0])
                    tickers.add(row[0])
                    manifest["rows"] += 1
                    if row[6] is not None and row[6] > 0:
                        manifest["traded_rows"] += 1
                        if row[2] is None or row[2] <= 0:
                            manifest["traded_missing_open"] += 1
                    writer.writerow((date, *row))
                rel = f"daily/{date}.json"
                (temp / rel).write_bytes(raw)
                manifest["files"][rel] = hashlib.sha256(raw).hexdigest()
            manifest["unique_tickers"] = len(tickers)
            if manifest["rows"] != 712849:
                raise ValueError("Unexpected row count")
            manifest["files"]["sessions.json"] = hashlib.sha256(sessions_raw).hexdigest()
        with (temp / "daily.csv").open("rb") as f:
            manifest["files"]["daily.csv"] = hashlib.file_digest(f, "sha256").hexdigest()
        (temp / "IMPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if output.exists():
            raise ValueError(f"Output appeared during import: {output}")
        temp.rename(output)
        print(json.dumps({k: v for k, v in manifest.items() if k != "files"}, indent=2))
    finally:
        if temp.exists():
            shutil.rmtree(temp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--output", default="models/v6/data")
    args = parser.parse_args()
    prepare(args.archive, args.output)

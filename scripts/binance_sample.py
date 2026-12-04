"""Pinned public Binance Spot archive sample for reproducible validation."""
import concurrent.futures
import csv
import gzip
import hashlib
import io
import json
import pathlib
import sys
import time
import urllib.request
import zipfile

BASE = "https://data.binance.vision/data/spot/monthly/klines"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT")
HOURS = tuple(f"2025-{i:02}" for i in range(1, 9))
DAYS = tuple(f"2024-{i:02}" for i in range(1, 13)) + HOURS


def download(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def fetch(key):
    symbol, interval, month = key
    url = f"{BASE}/{symbol}/{interval}/{symbol}-{interval}-{month}.zip"
    data = download(url)
    digest = hashlib.sha256(data).hexdigest()
    if digest != download(url + ".CHECKSUM").decode().split()[0]:
        raise ValueError(f"checksum mismatch: {url}")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        rows = list(csv.reader(archive.read(archive.namelist()[0]).decode().splitlines()))
    for row in rows:
        for i in (0, 6):
            # Spot archives starting January 2025 use microseconds.
            if int(row[i]) >= 10**15:
                row[i] = str(int(row[i]) // 1000)
    return key, rows, digest


def main(path):
    output = {"symbols": {}, "sha256": {}, "source": BASE}
    keys = [(s, interval, month) for s in SYMBOLS for interval, months in
            (("1h", HOURS), ("1d", DAYS)) for month in months]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for (symbol, interval, month), rows, digest in pool.map(fetch, keys):
            output["symbols"].setdefault(symbol, {}).setdefault(interval, []).extend(rows)
            output["sha256"][f"{symbol}/{interval}/{month}"] = digest
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(output, separators=(",", ":")).encode(), mtime=0))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))

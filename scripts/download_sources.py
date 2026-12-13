"""Download helpers shared by the hourly panel and wind instrument."""
import os
import time
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("GB_RAW", BASE / "raw"))
RAW.mkdir(parents=True, exist_ok=True)
NESO = "https://api.neso.energy/api/3/action/package_show"
ELEXON = "https://data.elexon.co.uk/bmrs/api/v1/datasets/"


def get(url, *, request_headers=None, **params):
    headers = {"Accept-Encoding": "gzip, deflate"}
    headers.update(request_headers or {})
    for attempt in range(5):
        try:
            response = requests.get(url, params=params or None, timeout=120,
                                    headers=headers)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def download_file(url, name, raw=RAW):
    path = raw / name
    if not path.exists():
        data = get(url).content
        path.write_bytes(data)


def fetch_neso(slug, filenames, raw=RAW):
    filenames = {name: file for name, file in filenames.items() if not (raw / f"{file}.csv").exists()}
    if not filenames:
        return
    raw.mkdir(parents=True, exist_ok=True)
    resources = get(NESO, id=slug).json()["result"]["resources"]
    by_name = {r["name"]: r["url"] for r in resources}
    for name, filename in filenames.items():
        download_file(by_name[name], filename + ".csv", raw)

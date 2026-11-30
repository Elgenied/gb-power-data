"""Download 2023–24 observations for build_hourly.py.
Cached files live in raw/ at the repository root. Set GB_RAW to choose another directory.
"""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

BASE = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("GB_RAW", BASE / "raw"))
RAW.mkdir(parents=True, exist_ok=True)
NESO = "https://api.neso.energy/api/3/action/package_show"
ELEXON = "https://data.elexon.co.uk/bmrs/api/v1/datasets/"
FYS = ["2022-2023", "2023-2024", "2024-2025"]


def get(url, **params):
    for attempt in range(5):
        try:
            response = requests.get(url, params=params or None, timeout=120)
            response.raise_for_status()
            return response
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def download_file(url, name):
    path = RAW / name
    if not path.exists():
        data = get(url).content
        path.write_bytes(data)


def fetch_neso(slug, filenames):
    resources = get(NESO, id=slug).json()["result"]["resources"]
    by_name = {r["name"]: r["url"] for r in resources}
    for name, filename in filenames.items():
        download_file(by_name[name], filename + ".csv")


def elexon_week(task):
    dataset, start, until = task
    path = RAW / f"{dataset}_{start:%Y%m%d}.csv.gz"
    if path.exists():
        return
    left = start.strftime("%Y-%m-%d")
    right = until.strftime("%Y-%m-%d")
    if dataset == "NDF":
        params = {"publishDateTimeFrom": left, "publishDateTimeTo": right}
    elif dataset == "FUELHH":
        params = {"settlementDateFrom": left,
                  "settlementDateTo": (until - pd.Timedelta(days=1)).strftime("%Y-%m-%d")}
    else:
        params = {"from": left, "to": right}
    rows = pd.DataFrame(get(ELEXON + dataset + "/stream", **params).json())
    if rows.empty:
        raise ValueError(f"Empty API response for {dataset} on {left}")
    if dataset == "NDF":
        # Keep the latest forecast available by 23:59 on the preceding GB calendar day.
        published = pd.to_datetime(rows.publishTime, utc=True).dt.tz_convert("Europe/London").dt.date
        delivery = pd.to_datetime(rows.startTime, utc=True).dt.tz_convert("Europe/London").dt.date
        rows = rows.loc[(published + pd.Timedelta(days=1) == delivery) & (rows.boundary == "N")]
        rows = rows.sort_values("publishTime").drop_duplicates("startTime", keep="last")
    rows.to_csv(path, index=False)


if __name__ == "__main__":
    fetch_neso("historic-demand-data", {f"Historic Demand Data {y}": f"demand{y}" for y in [2023, 2024]})
    fetch_neso("day-ahead-wind-forecast", {"Historic Day Ahead Wind Forecasts": "wind_forecast"})
    fetch_neso("daily-balancing-costs-balancing-services-use-of-system",
               {"Daily Balancing Costs " + fy: "cost" + fy[:4] for fy in FYS})
    fetch_neso("monthly-operational-metered-wind-output",
               {"Monthly Operational Metered Wind Output " + fy: "wind" + fy[:4] for fy in FYS})
    last = pd.Timestamp("2025-01-01")
    tasks = []
    for dataset in ["MID", "FUELHH", "NDF"]:
        first = "2022-12-31" if dataset == "NDF" else "2023-01-01"
        for start in pd.date_range(first, last - pd.Timedelta(days=1), freq="7D"):
            tasks.append((dataset, start, min(start + pd.Timedelta(days=7), last)))
    with ThreadPoolExecutor(max_workers=5) as pool:
        for _ in pool.map(elexon_week, tasks):
            pass
    print("Sources ready in", RAW)

"""Supplementary weather and capacity inputs for Appendix A.3, column 4."""
import json
from pathlib import Path

import pandas as pd

from download_sources import RAW, fetch_neso, get

CACHE = RAW / "coverage"
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "wind_instrument_201804_202512.csv"
NASA = "https://power.larc.nasa.gov/api/temporal/hourly/point"
# Same four locations used for the temperature and dew point controls in Notebook 1.
SITES = {"heathrow": (51.47, -0.46), "manchester": (53.35, -2.28),
         "glasgow": (55.87, -4.43), "cardiff": (51.40, -3.34)}


def site_speed(site, year):
    suffix = "_full" if year == 2021 else ""
    path = CACHE / f"nasa_{site}_{year}{suffix}.json"
    if not path.exists():
        lat, lon = SITES[site]
        response = get(NASA, parameters="WS50M", community="RE", longitude=lon, latitude=lat,
                       start=max(20180331, year * 10000 + 101), end=year * 10000 + 1231,
                       format="JSON", **{"time-standard": "UTC"})
        response.json()["properties"]["parameter"]["WS50M"]
        path.write_bytes(response.content)
    data = json.loads(path.read_bytes())
    assert data["header"]["time_standard"] == "UTC"
    values = pd.Series(data["properties"]["parameter"]["WS50M"], dtype=float)
    values.index = pd.to_datetime(values.index, format="%Y%m%d%H", utc=True)
    return values.replace(data["header"]["fill_value"], float("nan"))


def build_instrument_inputs():
    CACHE.mkdir(parents=True, exist_ok=True)
    fetch_neso("day-ahead-wind-forecast", {"Historic Day Ahead Wind Forecasts": "wind_forecast"}, CACHE)
    start = pd.Timestamp("2018-04-01", tz="Europe/London").tz_convert("UTC")
    half = pd.date_range(start, "2026-01-01 00:00:00+00:00", freq="30min", inclusive="left")
    frame = pd.read_csv(CACHE / "wind_forecast.csv", usecols=["Datetime_GMT", "Capacity"])
    frame.index = pd.to_datetime(frame.Datetime_GMT, utc=True)
    capacity = frame.loc[frame.index.isin(half), "Capacity"].reindex(half)
    groups = capacity.where(capacity > 0).resample("h")
    inputs = groups.mean().where(groups.count() == 2).to_frame("capacity_mw")
    for site in SITES:
        inputs[site] = pd.concat([site_speed(site, year) for year in range(2018, 2026)])
    inputs.index.name = "time_utc"
    inputs.to_csv(OUTPUT)
    return inputs


if __name__ == "__main__":
    print(build_instrument_inputs().describe())

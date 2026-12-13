"""Cache the public inputs for the GB wind and balancing-cost panel."""
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from download_sources import ELEXON, RAW, download_file, fetch_neso, get

LOCAL = "Europe/London"
START = pd.Timestamp("2018-04-01", tz=LOCAL).tz_convert("UTC")
STOP = pd.Timestamp("2026-01-01", tz=LOCAL).tz_convert("UTC")  # exclusive
YEARS = range(START.year, STOP.year)
CACHE = RAW / "coverage"
OF_GEM = "https://www.ofgem.gov.uk/sites/default/files/docs/2021/05/metric_1b_benchmark_data_21-22_0.xlsx"
NESO_1B = "https://api.neso.energy/dataset/5281b494-5566-42dd-bf1a-9ce38642fabf/resource/08e41551-80f8-4e28-a416-ea473a695db9/download/1b-incentive.csv"
IMRP_API = "https://dp.lowcarboncontracts.uk/api/3/action/datastore_search"
IMRP_RESOURCE = "d0e58993-d8b2-4ab5-90e0-518b1e7b2f1e"
WEATHER_API = "https://archive-api.open-meteo.com/v1/archive"
GAS_XLSX = "https://www.ons.gov.uk/file?uri=/economy/economicoutputandproductivity/output/datasets/systemaveragepricesapofgas/2026/systemaveragepriceofgasdataset101226.xlsx"

NESO_INPUTS = {
    "historic-demand-data": {f"Historic Demand Data {y}": f"demand{y}" for y in YEARS},
    "day-ahead-wind-forecast": {"Historic Day Ahead Wind Forecasts": "wind_forecast"},
    "daily-balancing-costs-balancing-services-use-of-system": {
        f"Daily Balancing Costs {y}-{y+1}": f"cost{y}" for y in YEARS
    },
    "monthly-operational-metered-wind-output": {
        f"Monthly Operational Metered Wind Output {y}-{y+1}": f"wind{y}" for y in YEARS
    },
}
ELEXON_FIELDS = {
    "NDF": ["publishTime", "startTime", "demand"],
    "FUELHH": ["publishTime", "startTime", "fuelType", "generation"],
    "WINDFOR": ["publishTime", "startTime", "generation"],
}


def fetch_imrp():
    path = CACHE / "imrp.csv"
    if path.exists():
        return
    rows = []
    while True:
        batch = get(IMRP_API, resource_id=IMRP_RESOURCE, offset=len(rows), limit=10000,
                    sort="_id asc").json()["result"]["records"]
        if not batch:
            break
        rows.extend(batch)
    frame = pd.DataFrame(rows)
    assert frame._id.is_unique and len(frame) > 0
    frame.to_csv(path, index=False)


def fetch_weather():
    path = CACHE / "weather_era5.json"
    if not path.exists():
        response = get(WEATHER_API, latitude="51.47,53.35,55.87,51.40",
                       longitude="-0.46,-2.28,-4.43,-3.34", models="era5", timezone="GMT",
                       start_date=str(START.date()), end_date=str((STOP - pd.Timedelta(days=1)).date()),
                       hourly="temperature_2m,dew_point_2m")
        path.write_bytes(response.content)


def select_day_ahead(rows, field, *, anchor_hour=10):
    """Select the prior-day issue closest to the replication's fixed publication time."""
    published = pd.to_datetime(rows.publishTime, utc=True).dt.tz_convert("Europe/London")
    delivery = pd.to_datetime(rows.startTime, utc=True).dt.tz_convert("Europe/London")
    previous_day = published.dt.date + pd.Timedelta(days=1) == delivery.dt.date
    rows = rows.loc[previous_day].copy()
    issue_clock = published.dt.hour * 60 + published.dt.minute + published.dt.second / 60
    rows["distance"] = (issue_clock - anchor_hour * 60).abs()
    closest = rows.groupby("startTime").distance.transform("min")
    return rows.loc[rows.distance.eq(closest)].groupby("startTime")[field].mean()


def elexon_month(task):
    dataset, start, stop = task
    prefix = "NDF10" if dataset == "NDF" else dataset
    path = CACHE / f"{prefix}_{start:%Y%m%d}.csv.gz"
    if path.exists():
        return path
    if dataset == "FUELHH":
        params = {
            "settlementDateFrom": start.strftime("%Y-%m-%d"),
            "settlementDateTo": (stop - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
        }
    else:
        params = {"publishDateTimeFrom": start.strftime("%Y-%m-%d"),
                  "publishDateTimeTo": stop.strftime("%Y-%m-%d")}
    rows = pd.DataFrame(get(ELEXON + dataset + "/stream", **params).json())
    fields = ELEXON_FIELDS[dataset]
    if rows.empty:
        rows = pd.DataFrame(columns=fields)
    elif dataset == "NDF":
        eligible = rows.loc[rows.boundary.eq("N"), fields].drop_duplicates()
        # Keep all issues from the preceding local date so files can overlap safely.
        published = pd.to_datetime(eligible.publishTime, utc=True).dt.tz_convert("Europe/London")
        delivery = pd.to_datetime(eligible.startTime, utc=True).dt.tz_convert("Europe/London")
        rows = eligible.loc[published.dt.date + pd.Timedelta(days=1) == delivery.dt.date]
    elif dataset == "FUELHH":
        rows = rows.loc[rows.fuelType.isin(["CCGT", "OCGT", "COAL", "OIL", "WIND"]), fields]
        rows = rows.sort_values("publishTime").drop_duplicates(["startTime", "fuelType"], keep="last")
    else:
        lead = pd.to_datetime(rows.startTime, utc=True) - pd.to_datetime(rows.publishTime, utc=True)
        rows = rows.loc[(lead > pd.Timedelta(0)) & (lead <= pd.Timedelta(hours=48)), fields]
    temporary = path.with_suffix(".tmp")
    rows[fields].to_csv(temporary, index=False, compression="gzip")
    temporary.replace(path)
    return path


def monthly_tasks():
    # Include March for the first day's wind history and prior forecast issues.
    first = (START - pd.Timedelta(hours=48)).normalize().replace(day=1)
    edges = pd.date_range(first, STOP, freq="MS")
    for dataset in ELEXON_FIELDS:
        for left, right in zip(edges, edges[1:]):
            yield dataset, left, right
        if dataset == "FUELHH":
            # The settlement-date filter can place the last UTC interval in the next query.
            yield dataset, STOP, STOP + pd.Timedelta(days=1)


def fetch_panel_sources():
    CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        bulk = [pool.submit(fetch_neso, slug, files, CACHE) for slug, files in NESO_INPUTS.items()]
        bulk.extend(pool.submit(task) for task in [fetch_imrp, fetch_weather])
        bulk.append(pool.submit(download_file, GAS_XLSX, "gas_sap.xlsx", CACHE))
        bulk.append(pool.submit(download_file, OF_GEM, "ofgem_1b.xlsx", CACHE))
        bulk.append(pool.submit(download_file, NESO_1B, "neso_1b.csv", CACHE))
        monthly = pool.map(elexon_month, monthly_tasks())
        for job in bulk:
            job.result()
        for i, _ in enumerate(monthly, 1):
            if i % 60 == 0:
                print(f"Checked {i} Elexon monthly files.", flush=True)


if __name__ == "__main__":
    fetch_panel_sources()

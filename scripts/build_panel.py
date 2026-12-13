"""Build and audit the hourly GB adaptation of the Spanish data preparation."""
import hashlib
import json

import pandas as pd

from build_hourly import COST_FIELDS, DATA, by_period, eligible_wind_forecast, strict_hour
from panel_sources import (
    CACHE, GAS_XLSX, IMRP_API, LOCAL, NESO_INPUTS, OF_GEM, NESO_1B,
    START, STOP, WEATHER_API, YEARS, monthly_tasks, select_day_ahead,
)
from download_sources import ELEXON

COMPONENTS = [f"{name.lower().replace(' ', '_')}_gbp" for name in COST_FIELDS]
FACTORS = pd.Series({"CCGT": .394, "OCGT": .651, "COAL": .937, "OIL": .935})
VARIABILITY_HOURS = (6, 12, 24)
UNCERTAINTY_HOURS = (6, 12, 24, 36)
PANEL = DATA / "gb_hourly_201804_202512.csv"


def settlement_series(prefix, years, dates, periods, fields, half, formats=None):
    frames = []
    for year in years:
        frame = pd.read_csv(CACHE / f"{prefix}{year}.csv", usecols=[dates, periods, *fields])
        fmt = (formats or {}).get(year, "%Y-%m-%d")
        frame[dates] = pd.to_datetime(frame[dates], format=fmt)
        frames.append(frame)
    return by_period(pd.concat(frames, ignore_index=True), dates, periods, "%Y-%m-%d", half=half)[fields]


def elexon_paths():
    for dataset, start, _ in monthly_tasks():
        prefix = "NDF10" if dataset == "NDF" else dataset
        yield dataset, CACHE / f"{prefix}_{start:%Y%m%d}.csv.gz"


def elexon_rows(dataset):
    frames = [pd.read_csv(path) for source, path in elexon_paths() if source == dataset]
    frame = pd.concat([part for part in frames if not part.empty], ignore_index=True)
    for col in ("publishTime", "startTime"):
        frame[col] = pd.to_datetime(frame[col], format="ISO8601", utc=True)
    return frame.drop_duplicates()


def day_ahead_price():
    frame = pd.read_csv(CACHE / "imrp.csv")
    midnight = pd.to_datetime(frame.IMRP_Date.str[:10], format="%Y-%m-%d").dt.tz_localize(LOCAL)
    duration = midnight + pd.DateOffset(days=1) - midnight
    offset = pd.to_timedelta(frame.Settlement_Period - 1, unit="h")
    assert ((offset >= pd.Timedelta(0)) & (offset < duration)).all()
    key = midnight.dt.tz_convert("UTC") + offset
    assert key.is_unique
    return pd.Series(frame.IMRP_Amount.to_numpy(), index=key, name="day_ahead_gbp_mwh")


def forecast_uncertainty(runs, wind):
    """One SD per delivery hour across issues within each horizon (sample SD)."""
    lead = runs.startTime - runs.publishTime
    error = runs.generation / 1000 - runs.startTime.map(wind)
    values = {}
    for hours in UNCERTAINTY_HOURS:
        in_window = (lead > pd.Timedelta(0)) & (lead <= pd.Timedelta(hours=hours))
        grouped = error.loc[in_window].groupby(runs.loc[in_window, "startTime"])
        values[f"uncertainty_{hours}h_gwh"] = grouped.std()
        if hours == 24:
            values["forecast_issues_24h"] = grouped.count()
    return pd.DataFrame(values).reindex(wind.index)


def weather():
    sites = json.loads((CACHE / "weather_era5.json").read_bytes())
    assert len(sites) == 4
    frames = []
    for site in sites:
        frame = pd.DataFrame(site["hourly"]).set_index("time")
        frame.index = pd.to_datetime(frame.index, utc=True)
        frames.append(frame)
    stack = pd.concat(frames, keys=range(len(frames)))
    mean = stack.groupby(level=1).mean().where(stack.groupby(level=1).count().eq(len(frames)))
    return mean.rename(columns={"temperature_2m": "temperature_c", "dew_point_2m": "dew_point_c"})


def build_hourly_panel():
    # Compute all wind lags before restricting the exported delivery hours.
    history = START - pd.Timedelta(hours=max(VARIABILITY_HOURS))
    half = pd.date_range(history, STOP, freq="30min", inclusive="left")
    demand_formats = dict.fromkeys(range(2018, 2025), "%d-%b-%Y")
    demand_formats[2023] = "%d-%b-%y"
    demand = settlement_series("demand", YEARS, "SETTLEMENT_DATE", "SETTLEMENT_PERIOD",
                               ["ND", "EMBEDDED_SOLAR_GENERATION"], half, demand_formats)
    costs = settlement_series("cost", YEARS, "SETT_DATE", "SETT_PERIOD", COST_FIELDS, half,
                              {2019: "%d/%m/%Y", 2020: "%d/%m/%Y"})
    wind_neso = settlement_series("wind", YEARS, "Sett_Date", "Sett_Period", ["Total"], half)
    neso_forecast = eligible_wind_forecast(pd.read_csv(CACHE / "wind_forecast.csv"), half)

    fuel = elexon_rows("FUELHH").sort_values("publishTime").drop_duplicates(["startTime", "fuelType"], keep="last")
    fuel = fuel.pivot(index="startTime", columns="fuelType", values="generation")
    demand_forecast = select_day_ahead(elexon_rows("NDF"), "demand").reindex(half)
    power = pd.DataFrame({
        "demand_gwh": demand.ND.where(demand.ND > 0) / 1000,
        "solar_gwh": demand.EMBEDDED_SOLAR_GENERATION / 1000,
        "wind_gwh": fuel.WIND / 1000,
        "wind_neso_gwh": wind_neso.Total / 1000,
        "wind_forecast_neso_gwh": neso_forecast / 1000,
        "demand_forecast_gwh": demand_forecast / 1000,
        "emissions_tco2": fuel.reindex(columns=FACTORS.index).mul(FACTORS).sum(axis=1, min_count=len(FACTORS)),
    }, index=half)
    # The mean of two half-hour MW readings gives MWh for a full hour. Each
    # cost reading is already pounds per half-hour, so double the hourly mean.
    costs.columns = COMPONENTS
    hour = strict_hour(power.join(2 * costs))
    hour["cost_subtotal_gbp"] = hour[COMPONENTS].sum(axis=1, min_count=len(COMPONENTS))
    hour["cost_subtotal_gbp_mwh"] = hour.cost_subtotal_gbp / (1000 * hour.demand_gwh)
    for component in COMPONENTS:
        hour[f"{component}_mwh"] = hour[component] / (1000 * hour.demand_gwh)

    runs = elexon_rows("WINDFOR")
    assert not runs.duplicated(["startTime", "publishTime"]).any()
    assert runs.startTime.eq(runs.startTime.dt.floor("h")).all()
    hour["wind_forecast_gwh"] = select_day_ahead(runs, "generation") / 1000
    for hours in VARIABILITY_HOURS:
        lags = hour.wind_gwh.shift(1).rolling(hours, min_periods=hours)
        hour[f"variability_{hours}h_gwh"] = lags.std().where(hour.wind_gwh.notna())
    hour = hour.loc[START:].copy()
    hour = hour.join(forecast_uncertainty(runs, hour.wind_gwh))
    hour = hour.join(day_ahead_price()).join(weather())
    hour["temperature_c_squared"] = hour.temperature_c.pow(2)
    gas = pd.read_excel(CACHE / "gas_sap.xlsx", sheet_name="1.Daily SAP Gas", header=4)
    gas_price = pd.to_numeric(gas["SAP actual day"].replace("[x]", pd.NA)) * 10  # p/kWh to GBP/MWh
    gas_by_date = pd.Series(gas_price.to_numpy(), index=pd.to_datetime(gas.Date).dt.date)
    local = hour.index.tz_convert(LOCAL)
    hour["gas_sap_gbp_mwh"] = gas_by_date.reindex(local.date).to_numpy()
    hour["local_date"] = local.strftime("%Y-%m-%d")
    hour["local_hour"] = local.hour
    hour["month_of_sample"] = local.strftime("%Y-%m")
    hour["weekday"] = (local.dayofweek + 1) % 7
    hour.index.name = "time_utc"
    assert hour.index.is_unique and hour.index.equals(pd.date_range(START, STOP, freq="h", inclusive="left", tz="UTC"))
    return hour


def sample_flags(hour):
    controls = ["wind_forecast_gwh", "solar_gwh", "temperature_c", "dew_point_c", "gas_sap_gbp_mwh"]
    standard = hour[controls + ["demand_forecast_gwh"]].notna().all(axis=1)
    cost = standard & hour.cost_subtotal_gbp_mwh.notna()
    return pd.DataFrame({
        "calendar_hours": True,
        "cost_observed": hour.cost_subtotal_gbp_mwh.notna(),
        "wind_forecast_observed": hour.wind_forecast_gwh.notna(),
        "demand_forecast_observed": hour.demand_forecast_gwh.notna(),
        "cost_sample": cost,
        "full_years": cost & hour.local_date.ge("2019-01-01"),
        "previous_cost_sample": cost & hour.local_date.ge("2021-07-01") & hour.elexon_previous_gwh.notna(),
        "metric_1b_cost_sample": cost & hour.metric_1b_gwh.notna(),
        "archive_first_cost_sample": cost & hour.archive_first_gwh.notna(),
        "price_sample": standard & hour.day_ahead_gbp_mwh.notna(),
        "emissions_sample": standard & hour.emissions_tco2.notna(),
        "intermittency_sample": cost & hour[["variability_24h_gwh", "uncertainty_24h_gwh"]].notna().all(axis=1),
    })


def source_manifest():
    files = {
        CACHE / f"{name}.csv": f"https://www.neso.energy/data-portal/{slug}"
        for slug, resources in NESO_INPUTS.items() for name in resources.values()
    }
    files.update({path: f"{ELEXON}{dataset}/stream" for dataset, path in elexon_paths()})
    files.update({CACHE / "ofgem_1b.xlsx": OF_GEM, CACHE / "neso_1b.csv": NESO_1B,
                  CACHE / "imrp.csv": IMRP_API, CACHE / "gas_sap.xlsx": GAS_XLSX,
                  CACHE / "weather_era5.json": WEATHER_API})
    return pd.DataFrame([
        {"cache_file": path.name, "source": url, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path, url in sorted(files.items())
    ])

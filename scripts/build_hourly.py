"""Build the hourly GB electricity dataset from cached public source files."""
import os
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("GB_RAW", BASE / "raw"))
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
HALF = pd.date_range("2023-01-01", "2025-01-01", freq="30min", inclusive="left", tz="UTC")


def read_stack(pattern):
    return pd.concat([pd.read_csv(p) for p in sorted(RAW.glob(pattern))], ignore_index=True)


def by_period(frame, dates, periods, date_format):
    # Settlement periods count half-hours from *local* midnight on 46/48/50-period days.
    local_midnight = pd.to_datetime(frame[dates], format=date_format).dt.tz_localize("Europe/London")
    frame.index = local_midnight.dt.tz_convert("UTC") + pd.to_timedelta((frame[periods] - 1) * 30, unit="min")
    assert frame.index.is_unique
    return frame.reindex(HALF)


def strict_hour(frame):
    groups = frame.resample("h")
    return groups.mean().where(groups.count() == 2)


def calendar(table):
    # Match the workshop's 1–24 convention. UTC provides a unique join key all year.
    return pd.DataFrame(dict(year=table.index.year, month=table.index.month, day=table.index.day,
                             hour=table.index.hour + 1, dayofweek=(table.index.dayofweek + 1) % 7),
                        index=table.index)


def build():
    load = []
    for year, fmt in [(2023, "%d-%b-%y"), (2024, "%d-%b-%Y")]:
        d = pd.read_csv(RAW / f"demand{year}.csv")
        load.append(by_period(d, "SETTLEMENT_DATE", "SETTLEMENT_PERIOD", fmt).dropna(how="all"))
    load = pd.concat(load).reindex(HALF)
    wind = by_period(read_stack("wind20*.csv"), "Sett_Date", "Sett_Period", "%Y-%m-%d")
    cost = by_period(read_stack("cost20*.csv"), "SETT_DATE", "SETT_PERIOD", "%Y-%m-%d")
    wind_da = pd.read_csv(RAW / "wind_forecast.csv")
    wind_da.index = pd.to_datetime(wind_da.Datetime_GMT, utc=True)
    wind_da = wind_da.loc[wind_da.index.isin(HALF)]
    assert wind_da.index.is_unique
    wind_da = wind_da.reindex(HALF)
    issued = pd.to_datetime(wind_da.Forecast_Timestamp, utc=True).dt.tz_convert("Europe/London")
    before_day = issued.dt.date < HALF.tz_convert("Europe/London").date
    valid = before_day & (wind_da.Incentive_forecast >= 0) & (wind_da.Capacity > 0)
    demand_da = read_stack("NDF_*.gz").sort_values("publishTime").drop_duplicates("startTime", keep="last")
    demand_da.index = pd.to_datetime(demand_da.startTime, utc=True)
    prices = read_stack("MID_*.gz").drop_duplicates()
    assert not prices.duplicated(["startTime", "dataProvider"]).any()
    prices = prices[prices.volume > 0].copy()
    prices["turnover"] = prices.price * prices.volume
    totals = prices.groupby("startTime")[["turnover", "volume"]].sum()
    spot = totals.turnover / totals.volume
    spot.index = pd.to_datetime(spot.index, utc=True)
    fuel = read_stack("FUELHH_*.gz").sort_values("publishTime").drop_duplicates(["startTime", "fuelType"], keep="last")
    fuel = fuel.pivot(index="startTime", columns="fuelType", values="generation")
    fuel.index = pd.to_datetime(fuel.index, utc=True)
    # NESO Carbon Intensity API factors, converted from g/kWh to t/MWh.
    factors = pd.Series({"CCGT": .394, "OCGT": .651, "COAL": .937, "OIL": .935})
    cost_fields = ["Energy Imbalance", "Frequency Control", "Positive Reserve",
                   "Constraints", "Negative Reserve", "Other"]
    half = pd.DataFrame(index=HALF)
    half["demand"] = load.ND / 1000
    half["demand_forecast"] = demand_da.demand / 1000
    half["wind"] = wind.Total / 1000
    half["solar"] = load.EMBEDDED_SOLAR_GENERATION / 1000
    half["wind_forecast"] = wind_da.Incentive_forecast.where(valid) / 1000
    half["wholesale_price"] = spot
    half["cost_gbp_per_hour"] = 2 * cost[cost_fields].sum(axis=1, min_count=6)
    component_names = ["energy_imbalance", "frequency_control", "positive_reserve",
                       "constraints", "negative_reserve", "other"]
    for source, name in zip(cost_fields, component_names):
        half[name + "_gbp"] = 2 * cost[source]
    half["emis_tCO2"] = fuel[factors.index].mul(factors).sum(axis=1, min_count=4)
    hour = strict_hour(half)
    hour["system_costs"] = hour.cost_gbp_per_hour / (hour.demand * 1000)
    for name in component_names:
        hour[name] = hour[name + "_gbp"] / (hour.demand * 1000)
    # Paper equation (5): subtracting a common current value does not change SD.
    # Do this on the full calendar BEFORE restricting the regression sample.
    hour["volatility_24h"] = hour.wind.shift(1).rolling(24, min_periods=24).std(ddof=1)
    hour.index.name = "time_utc"
    local = hour.index.tz_convert("Europe/London")
    hour["local_hour"] = local.hour
    hour["local_date"] = local.strftime("%Y-%m-%d")
    hour["month_of_sample"] = local.strftime("%Y-%m")
    hour["week"] = local.strftime("%G-%V")
    hour.to_csv(DATA / "gb_hourly.csv", float_format="%.10f")
    date = calendar(hour)
    columns = ["demand", "demand_forecast", "wind", "wind_forecast", "wholesale_price", "system_costs", "emis_tCO2"]
    market = date.join(hour[columns])
    assert len(market) == 17544 and market.index.is_unique
    market.to_csv(DATA / "data_gb.csv", index=False, float_format="%.8f")

    print(market.groupby("year")[columns].apply(lambda g: g.isna().sum()).to_string())

if __name__ == "__main__":
    build()

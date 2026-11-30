"""Build the hourly supply-model inputs from the cached public datasets."""
import numpy as np
import pandas as pd

from build_hourly import RAW, DATA, HALF, read_stack, by_period, strict_hour, calendar
from download_sources import download_file


def fetch_supplementary_inputs():
    profile_url = ("https://ukpowernetworks.opendatasoft.com/api/explore/v2.1/catalog/"
                   "datasets/ukpn-standard-profiles-electricity-demand/exports/csv")
    balance_url = "https://assets.publishing.service.gov.uk/media/6a6a35d80ddb7e4831c629ef/DUKES_5.1.xlsx"
    download_file(profile_url, "profiles.csv")
    download_file(balance_url, "dukes.xlsx")


def build():
    load = []
    for year, fmt in [(2023, "%d-%b-%y"), (2024, "%d-%b-%Y")]:
        d = pd.read_csv(RAW / f"demand{year}.csv")
        load.append(by_period(d, "SETTLEMENT_DATE", "SETTLEMENT_PERIOD", fmt).dropna(how="all"))
    load = pd.concat(load).reindex(HALF)
    wind_da = pd.read_csv(RAW / "wind_forecast.csv")
    wind_da.index = pd.to_datetime(wind_da.Datetime_GMT, utc=True)
    wind_da = wind_da.loc[wind_da.index.isin(HALF)]
    assert wind_da.index.is_unique
    wind_da = wind_da.reindex(HALF)
    issued = pd.to_datetime(wind_da.Forecast_Timestamp, utc=True).dt.tz_convert("Europe/London")
    before_day = issued.dt.date < HALF.tz_convert("Europe/London").date
    valid = before_day & (wind_da.Incentive_forecast >= 0) & (wind_da.Capacity > 0)
    fuel = read_stack("FUELHH_*.gz").sort_values("publishTime").drop_duplicates(["startTime", "fuelType"], keep="last")
    fuel = fuel.pivot(index="startTime", columns="fuelType", values="generation")
    fuel.index = pd.to_datetime(fuel.index, utc=True)
    market = pd.read_csv(DATA / "data_gb.csv")
    price_key = ["year", "month", "day", "hour"]
    market_price = market.set_index(price_key)["wholesale_price"]
    assert market_price.index.is_unique

    half = pd.DataFrame(index=HALF)
    half["nuclear"] = fuel.NUCLEAR
    half["hydro"] = fuel.NPSHYD
    flows = load.filter(regex="_FLOW$")
    half["imports"] = flows.sum(axis=1, min_count=len(flows.columns))
    half["load_mw"] = load.ND + load.EMBEDDED_WIND_GENERATION + load.EMBEDDED_SOLAR_GENERATION
    half["wind_cap"] = wind_da.Incentive_forecast.where(valid) / wind_da.Capacity
    half["solar_cap"] = load.EMBEDDED_SOLAR_GENERATION / load.EMBEDDED_SOLAR_CAPACITY
    hour = strict_hour(half)
    date = calendar(hour)
    keys = pd.MultiIndex.from_frame(date[price_key])
    hour["wholesale_price"] = market_price.reindex(keys).to_numpy()

    # Allocate hourly GB load across three teaching sectors using characteristic UKPN shapes.
    # Monthly and weekday/weekend profiles are aligned to the British local clock.
    profile = pd.read_csv(RAW / "profiles.csv", sep=";")
    sectors = ["commercial", "industrial", "domestic"]
    def keys(index):
        local = index.tz_convert("Europe/London")
        return [local.month, local.dayofweek >= 5, local.hour]
    profile.index = pd.to_datetime(profile.timestamp, utc=True)
    shapes = profile[sectors].groupby(keys(profile.index)).mean()
    mapped = shapes.reindex(pd.MultiIndex.from_arrays(keys(hour.index)))
    mapped.index = hour.index
    dukes = pd.read_excel(RAW / "dukes.xlsx", sheet_name="5.1", header=4, index_col=0)
    sector_load = pd.DataFrame(index=hour.index, columns=sectors, dtype=float)
    for year in (2023, 2024):
        sample = mapped.loc[str(year)]
        shares = dukes.loc[["Commercial", "Industry", "Domestic"], str(year)].to_numpy(dtype=float, copy=True)
        shares /= shares.sum()
        hourly_total = hour.loc[str(year), "load_mw"]
        assert hourly_total.notna().all() and sample.notna().all().all()
        target = shares * hourly_total.sum()
        allocation = sample.to_numpy(copy=True)
        # Iterative proportional fitting preserves each hour's total and each annual sector share.
        for _ in range(100):
            allocation *= target / allocation.sum(axis=0)
            allocation *= (hourly_total.to_numpy() / allocation.sum(axis=1))[:, None]
            if np.allclose(allocation.sum(axis=0), target, rtol=1e-10):
                break
        assert np.allclose(allocation.sum(axis=0), target) and np.allclose(allocation.sum(axis=1),hourly_total)
        sector_load.loc[sample.index, :] = allocation
    sector_load.columns = ["q_commercial", "q_industrial", "q_residential"]
    supply = date.drop(columns="dayofweek").join(hour[["wholesale_price", "nuclear", "imports", "hydro"]])
    supply = supply.rename(columns={"wholesale_price": "price"}).join(sector_load).join(hour[["wind_cap", "solar_cap"]])
    assert len(supply) == len(market) == 17544 and supply.index.is_unique
    assert supply[["wind_cap","solar_cap"]].stack().dropna().between(0, 1).all()
    supply.to_csv(DATA / "data_gb_supply.csv", index=False, float_format="%.8f")
    print(supply.isna().sum().rename("Missing hours").to_string())


if __name__ == "__main__":
    fetch_supplementary_inputs()
    build()

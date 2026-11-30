"""Prepare the historical regional states from the local NESO cache and hourly GB price."""
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from threadpoolctl import threadpool_limits
from build_hourly import DATA, RAW

demand = pd.read_csv(RAW / "demand2024.csv")
demand["date"] = pd.to_datetime(demand.SETTLEMENT_DATE, format="%d-%b-%Y").dt.strftime("%Y-%m-%d")
demand["period"] = demand.SETTLEMENT_PERIOD
demand["scot_demand_mw"] = demand.ND - demand.ENGLAND_WALES_DEMAND
demand["ew_demand_mw"] = demand.ENGLAND_WALES_DEMAND
flows = demand.filter(regex="_FLOW$")
demand["scot_import_mw"] = demand.MOYLE_FLOW
demand["ew_import_mw"] = flows.sum(axis=1, min_count=len(flows.columns)) - demand.MOYLE_FLOW

wind = pd.concat([pd.read_csv(RAW / f"wind{year}.csv") for year in (2023, 2024)])
wind = wind.rename(columns={"Sett_Date": "date", "Sett_Period": "period",
                            "Scottish Wind Output": "scot_wind_mw",
                            "England Wales Wind Output": "ew_wind_mw",
                            "England/Wales Wind Output": "ew_wind_mw"})
keys = ["date", "period"]
columns = keys + ["scot_demand_mw", "ew_demand_mw", "scot_import_mw", "ew_import_mw",
                  "scot_wind_mw", "ew_wind_mw", "SCOTTISH_TRANSFER"]
raw = demand.merge(wind, on=keys, validate="one_to_one")[columns]
midnight = pd.to_datetime(raw.date).dt.tz_localize("Europe/London").dt.tz_convert("UTC")
raw.index = midnight + pd.to_timedelta((raw.period-1)*30,unit="min")
assert raw.index.is_unique and len(raw)==17568 and raw.notna().all().all()
hour = raw.drop(columns=["date","period"]).resample("h").mean()/1000
assert hour.notna().all().all()
p = pd.read_csv(DATA / "data_gb.csv").query("year == 2024").copy()
p.index = pd.to_datetime(p[["year","month","day"]],utc=True)+pd.to_timedelta(p.hour-1,unit="h")
hour["price"]=p.wholesale_price
features=["scot_demand_mw","ew_demand_mw","scot_import_mw","ew_import_mw","scot_wind_mw","ew_wind_mw","price"]
sample=hour.dropna(subset=features).copy()
with threadpool_limits(limits=1):
    sample["cluster"]=KMeans(n_clusters=100,n_init=10,random_state=2020).fit_predict(StandardScaler().fit_transform(sample[features]))
groups=sample.groupby("cluster")
states=groups.mean().rename(columns=lambda col:col.replace("_mw","_gw")).rename(columns={"SCOTTISH_TRANSFER":"observed_transfer_gw"})
states["hours"]=groups.size()
assert states.hours.sum() == len(sample) and len(sample) <= 8784
states.to_csv(DATA/"regional_states.csv",index_label="cluster")
print(f"{len(sample):,} eligible hours in {len(states)} regional states.")

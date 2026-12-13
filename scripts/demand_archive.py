"""Combine observed forecast releases with the hourly project inputs, never interpolating."""
import numpy as np
import pandas as pd
from build_panel import CACHE, START, STOP, LOCAL, PANEL


def archive_half_hours():
    grid = pd.date_range(START, STOP, freq="30min", inclusive="left", name="time_utc")
    local = grid.tz_convert(LOCAL)
    half = pd.DataFrame({"date": local.strftime("%Y-%m-%d")}, index=grid)
    half["period"] = half.groupby("date").cumcount() + 1
    a = pd.read_excel(CACHE / "ofgem_1b.xlsx", sheet_name="21_22_Benchmarking", header=2, usecols="A:D")
    assert list(a) == ["Settlement Date", "Settlement Period", "Forecast Publication Time", "NDF"]
    a.columns = ["date", "period", "publication_reported", "ndf_mw"]
    a["date"] = a.date.dt.strftime("%Y-%m-%d")
    a["publication_reported"] = a.publication_reported.dt.strftime("%Y-%m-%d %H:%M:%S")
    a["source"] = "Ofgem_1B"
    n = pd.read_csv(CACHE / "neso_1b.csv",
                    usecols=["Date", "Settlement_Period", "Demand_Forecast", "Publish_Datetime"])
    n = n.rename(columns={"Date":"date", "Settlement_Period":"period",
                          "Demand_Forecast":"ndf_mw", "Publish_Datetime":"publication_reported"})
    n["source"] = "NESO_1B"
    r = pd.concat([a[a.date < "2021-04-01"], n[n.date >= "2021-04-01"]], ignore_index=True)
    r = r.loc[r.date.between(half.date.iloc[0], half.date.iloc[-1])].copy()
    assert (r.ndf_mw.dropna() > 0).all()
    prior = (pd.to_datetime(r.date) - pd.to_datetime(r.publication_reported.str[:10])).dt.days.eq(1)
    assert prior[r.ndf_mw.notna()].all()
    expected = half.groupby("date").size()
    check = r.groupby("date").period.agg(["size", "min", "max", "nunique"]).reindex(expected.index)
    ok = check["size"].eq(expected) & check["nunique"].eq(expected) & check["min"].eq(1) & check["max"].eq(expected)
    bad = ok.index[~ok]
    r.loc[r.date.isin(bad)].to_csv(PANEL.with_stem(PANEL.stem + "_quarantined"), index=False)
    half = half.join(r.loc[~r.date.isin(bad)].set_index(["date","period"]),
                     on=["date","period"], validate="one_to_one")
    # The strict 1B column stays empty throughout a day with ambiguous period identifiers.
    half["strict_1b_mw"] = half.ndf_mw
    for day in bad:
        if day not in ("2021-10-31","2022-10-30"):
            raise ValueError(f"Unexpected archive grid on {day}. Review the original keys.")
        stamp = (pd.Timestamp(day) - pd.Timedelta(days=1)).strftime("%Y%m01")
        dst = pd.read_csv(CACHE / f"NDF10_{stamp}.csv.gz", parse_dates=["startTime", "publishTime"])
        target = half.index[half.date.eq(day)]
        dst = dst.loc[dst.startTime.isin(target)].copy()
        issue = dst.publishTime.dt.tz_convert(LOCAL).dt.tz_localize(None)
        assert (issue.dt.normalize() + pd.Timedelta(days=1) == pd.Timestamp(day)).all()
        dst["distance"] = (issue - issue.dt.normalize() - pd.Timedelta(hours=10)).abs()
        chosen = dst.sort_values(["distance","publishTime"]).drop_duplicates("startTime").set_index("startTime")
        assert set(chosen.index) == set(target)
        half.loc[chosen.index,"ndf_mw"] = chosen.demand.astype(float)
        half.loc[chosen.index,"publication_reported"] = chosen.publishTime.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        half.loc[chosen.index,"source"] = "Elexon_DST"
    return half


def attach_forecasts(panel, half):
    assert half.index.equals(pd.date_range(START, STOP, freq="30min", inclusive="left"))
    frame = panel.copy()
    frame["elexon_previous_gwh"] = frame.demand_forecast_gwh
    frame["metric_1b_gwh"] = half.strict_1b_mw.resample("h").sum(min_count=2) / 2000
    frame["archive_first_gwh"] = half.ndf_mw.resample("h").sum(min_count=2) / 2000
    # Select a complete hour from one source, never patch an individual half-hour.
    frame["demand_forecast_gwh"] = frame.elexon_previous_gwh.combine_first(frame.metric_1b_gwh)
    frame["ndf_source"] = np.select(
        [frame.elexon_previous_gwh.notna(), frame.metric_1b_gwh.isna(), frame.local_date.lt("2021-04-01")],
        ["Elexon_NDF", "missing", "Ofgem_1B"], default="NESO_1B")
    return frame

"""Check the released panel, executed notebooks and regression tables offline."""
import nbformat
import numpy as np
import pandas as pd
from check_effects import check_effects
from linear import (ROOT, RESULTS, load_sample, WIND, METERED, Y, CLUSTER,
                    HOUR_FE, CONTROLS, DEMAND, SOLAR, TEMP, SQUARED, DEW, GAS)


def read(name):
    return pd.read_csv(RESULTS / f"{name}.csv", index_col=[0, 1])


def partial_slope(frame, outcome, regressor, controls, group):
    """Independent Frisch-Waugh-Lovell slope and one-way clustered standard error."""
    terms = [regressor, outcome, *controls]
    within = frame[terms] - frame.groupby(group)[terms].transform("mean")
    xy, c = within.to_numpy()[:, :2], within.to_numpy()[:, 2:]
    u, v = (xy - c @ np.linalg.lstsq(c, xy, rcond=None)[0]).T
    slope = (u @ v) / (u @ u)
    g = pd.Series(u * (v - slope * u), index=frame.index).groupby(frame[CLUSTER]).sum()
    m, n = len(g), len(frame)
    factor = m / (m - 1) * (n - 1) / (n - len(controls) - 2)
    return slope, np.sqrt(factor * (g ** 2).sum()) / (u @ u)


d = load_sample()
calendar = pd.read_csv(ROOT / "data/gb_hourly_201804_202512.csv", parse_dates=["time_utc"])
assert len(calendar) == 67969 and calendar.time_utc.is_unique
assert (calendar.local_date.iloc[0],calendar.local_date.iloc[-1]) == ("2018-04-01","2025-12-31")
half = pd.read_csv(ROOT / "data/gb_hourly_201804_202512_forecast_half_hours.csv",parse_dates=["time_utc"])
assert half.time_utc.diff().dropna().eq(pd.Timedelta(minutes=30)).all()
assert len(half) == 2 * len(calendar) and half.ndf_mw.isna().sum() == 585
assert half.time_utc.iloc[::2].reset_index(drop=True).equals(calendar.time_utc)
assert (pd.to_datetime(half.date) - pd.to_datetime(half.publication_reported.str[:10])).loc[half.ndf_mw.notna()].eq(pd.Timedelta(days=1)).all()
for field, col in [("ndf_mw","archive_first_gwh"),("strict_1b_mw","metric_1b_gwh")]:
    expected = half[field].to_numpy().reshape(-1,2).sum(axis=1) / 2000
    np.testing.assert_allclose(expected,calendar[col],equal_nan=True)
np.testing.assert_allclose(calendar[DEMAND],calendar.elexon_previous_gwh.fillna(calendar.metric_1b_gwh),equal_nan=True)
assert calendar[DEMAND].isna().sum() == 293 and d.previous_cost_sample.sum() == 39221
assert len(d.loc[d.local_date.ge("2021-07-01")]) == 39469
assert calendar.time_utc.diff().dropna().eq(pd.Timedelta(hours=1)).all()
assert d.index.equals(pd.Index(calendar.loc[calendar.cost_sample, "time_utc"]))
assert len(d) == 66849 and d[CLUSTER].nunique() == 93
assert d.groupby(HOUR_FE).ngroups == 2232
np.testing.assert_allclose(d[Y] * 1000 * d.demand_gwh, d.cost_subtotal_gbp, atol=.001)
t1 = pd.read_csv(RESULTS / "table_1.csv", index_col=0)
np.testing.assert_allclose(t1.iloc[4, :2], [d[Y].mean(), d[Y].std()])
np.testing.assert_allclose(t1.iloc[5:11].Mean.sum(), d[Y].mean())
assert pd.isna(t1.iloc[-2].Mean) and t1.N.iloc[-1] == d.emissions_tco2.count()

t2 = read("table_2")
for i, controls in enumerate(CONTROLS, 1):
    model = t2.loc[f"({i})"]
    assert list(model.index) == [WIND, *controls] and model.observations.eq(len(d)).all()
    pair = partial_slope(d, Y, WIND, controls, HOUR_FE)
    np.testing.assert_allclose(pair, model.loc[WIND, ["estimate", "se"]], rtol=1e-8)
a2, a3 = read("table_a2"), read("table_a3")
assert len(a2) == 42 and len(a3) == 28
np.testing.assert_allclose(a2.iloc[-7:], t2.loc["(4)"])
np.testing.assert_allclose(a3.iloc[:7], t2.loc["(4)"])

a = d.dropna(subset=[METERED]).copy()
w = pd.read_csv(ROOT / "data/wind_instrument_201804_202512.csv", parse_dates=["time_utc"]).set_index("time_utc")
a["power_proxy"] = w.iloc[:, 1:].pow(3).sum(axis=1, min_count=4) * w.capacity_mw / 4000
for j, z in enumerate([WIND, "power_proxy"]):
    valid = a.dropna(subset=[z])
    reduced = partial_slope(valid, Y, z, CONTROLS[-1], HOUR_FE)[0]
    first = partial_slope(valid, METERED, z, CONTROLS[-1], HOUR_FE)[0]
    np.testing.assert_allclose(reduced / first, a3.iloc[14 + 7 * j].estimate)
a4 = read("table_a4")
daily = d.groupby("local_date")
days = daily[[DEMAND, WIND, SOLAR]].sum().join(daily[[GAS, TEMP, SQUARED, DEW]].mean())
days[CLUSTER] = days.index.str[:7]
days["weighted"] = (d[Y] * d[DEMAND]).groupby(d.local_date).sum()
assert len(days) == 2798 and a4.observations.eq(len(days)).all()
for i, controls in enumerate(CONTROLS, 1):
    pair = partial_slope(days, "weighted", WIND, controls, [CLUSTER])
    np.testing.assert_allclose(pair, a4.loc[(f"({i})", WIND), ["estimate", "se"]], rtol=1e-8)
complete = daily.size().eq(calendar.groupby("local_date").size().reindex(days.index))
assert complete.sum() == 2754
days["recorded"] = daily.cost_subtotal_gbp.sum() / 1000
np.testing.assert_allclose(partial_slope(days.loc[complete], "recorded", WIND, CONTROLS[-1], [CLUSTER]),
                           read("gb_daily_checks").iloc[14, :2])
window = read("gb_window_check")
for i, frame in enumerate([d,d.loc[d.year >= 2019],d.loc[d.previous_cost_sample],d.loc[d.local_date.ge("2021-07-01")]]):
    np.testing.assert_allclose(partial_slope(frame,Y,WIND,CONTROLS[-1],HOUR_FE),window.iloc[7*i,:2])
sources = read("gb_forecast_source")
common = d.dropna(subset=["elexon_previous_gwh","metric_1b_gwh"])
for i, (frame, field) in enumerate([(d,DEMAND),(d,"archive_first_gwh"),
                                    (d.loc[d.metric_1b_cost_sample],"metric_1b_gwh"),
                                    (common,"elexon_previous_gwh"),(common,"metric_1b_gwh")]):
    np.testing.assert_allclose(partial_slope(frame,Y,WIND,[field,*CONTROLS[-1][1:]],HOUR_FE),
                               sources.iloc[7*i,:2])
paths = sorted((ROOT / "notebooks").glob("*.ipynb"))
assert len(paths) == 4
check_effects(d)
for path in paths:
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            assert cell.execution_count is not None
            for output in cell.outputs:
                assert output.output_type != "error"
                assert all(word not in str(output) for word in ("C:\\\\Users\\\\", "ghp_", "github_pat_"))
print("Passed panel, Table 1, all four hourly and daily slopes and SEs, IV ratios, GB checks and executed notebooks.")

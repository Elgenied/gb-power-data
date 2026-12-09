"""Check accounting, time aggregation, spline continuity and published outputs."""
from pathlib import Path
import numpy as np
import pandas as pd
import nbformat
from analysis import ROOT, BASIS, COMPONENTS, load_hourly, main_sample, spline
from build_hourly import strict_hour, by_period

# Missing half-hours must not become a half-sized hourly observation.
idx = pd.date_range("2024-01-01", periods=4, freq="30min", tz="UTC")
example = pd.DataFrame({"a": [10., 20., 30., np.nan],
                        "b": [np.nan, 20., 30., 50.]}, index=idx)
h = strict_hour(example)
assert h.a.iloc[0] == 15 and pd.isna(h.a.iloc[1])
assert pd.isna(h.b.iloc[0]) and h.b.iloc[1] == 40

# Distinct settlement periods during the autumn repeated hour must stay distinct.
frame = pd.DataFrame({"date": ["2024-10-27"]*50, "period": range(1,51), "value": range(50)})
mapped = by_period(frame, "date", "period", "%Y-%m-%d").value.dropna()
assert len(mapped) == 50
assert mapped.index[0] == pd.Timestamp("2024-10-26 23:00", tz="UTC")
assert mapped.index[-1] == pd.Timestamp("2024-10-27 23:30", tz="UTC")

# Test the mathematical spline on values and immediately around each knot.
knots = np.array([2., 4., 7., 10.])
values = np.array([0., 1., 3., 5., 9., 12.])
assert np.allclose(spline(values, knots).sum(axis=1), values)
coef = np.array([.2, .4, -.1, .5, .8])
eps = 1e-6
for w, slope in zip(values[1:], coef):
    numerical = float(((spline([w+eps],knots)-spline([w-eps],knots)) @ coef).iloc[0])/(2*eps)
    assert np.isclose(numerical, slope)
for k in knots:
    assert abs(float((spline([k+eps],knots) @ coef).iloc[0] -
                     (spline([k-eps],knots) @ coef).iloc[0])) < 2e-6

d = load_hourly()
s = main_sample(d)
assert np.allclose(s[COMPONENTS].sum(axis=1),s.system_costs,atol=1e-8)
assert np.allclose(s.system_costs*s.demand*1000,s.cost_gbp_per_hour,atol=1e-4)
assert d.index.is_unique and len(d)==17544
assert not s.isna().any().any()
r = pd.read_csv(ROOT/"results/spline_results.csv")
for metric in ["slope","level","contribution_from_zero"]:
    p=r.pivot(index="quintile",columns="outcome",values=metric)
    assert np.allclose(p[COMPONENTS].sum(axis=1),p.system_costs,atol=1e-7)
    assert (r[metric+"_lower"] <= r[metric]).all()
    assert (r[metric+"_upper"] >= r[metric]).all()
assert r[r.outcome=="system_costs"].observations.sum()==len(s)
for path in sorted((ROOT/"notebooks").glob("*.ipynb")):
    n=nbformat.read(path,as_version=4)
    nbformat.validate(n)
    cells=[c for c in n.cells if c.cell_type=="code"]
    assert all(c.execution_count is not None for c in cells), path.name
    assert all(o.output_type!="error" for c in cells for o in c.outputs), path.name
    # Keep private machine paths and credentials out of notebook outputs.
    for c in cells:
        for output in c.outputs:
            text=str(output)
            assert "C:\\\\Users\\\\" not in text
            assert "ghp_" not in text and "github_pat_" not in text
print(f"Passed: time aggregation, DST, spline continuity/derivatives, "
      f"accounting, component additivity and three executed notebooks ({len(s):,} analysis hours).")

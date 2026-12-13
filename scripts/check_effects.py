"""Independently check both figures using hinge terms and a reference year."""
import numpy as np
import pandas as pd
from linear import ROOT, WIND, Y, HOUR_FE, CLUSTER, CONTROLS


def check_effects(d):
    folder = ROOT / "results/wind_effects"
    w = d[WIND].to_numpy()
    cuts = np.sort(w)[(np.ceil(len(w) * np.arange(1, 5) / 5) - 1).astype(int)]
    year = d.year.to_numpy()
    for number in (3, 4):
        chart = pd.read_csv(folder / f"figure_{number}.csv")
        if number == 3:
            group = year
            # Base year plus one difference per subsequent year.
            transform = np.eye(len(np.unique(year)))
            transform[:, 0] = 1
            wind_design = np.column_stack([w, *(w * (year == k) for k in np.unique(year)[1:])])
            points = transform * w.mean()
        else:
            group = (w[:, None] > cuts).sum(axis=1)
            transform = np.tril(np.ones((5, 5)))
            def hinges(x):
                return np.column_stack([x, *(np.maximum(0, x - k) for k in cuts)])
            wind_design = hinges(w)
            points = hinges(chart.mean_wind.to_numpy())
            np.testing.assert_allclose(chart.maximum.iloc[:4], cuts)
        np.testing.assert_allclose(chart.observed, d.groupby(group)[Y].mean())
        np.testing.assert_allclose(chart.mean_wind, d.groupby(group)[WIND].mean())
        np.testing.assert_array_equal(chart.hours, d.groupby(group).size())
        raw = np.column_stack([wind_design, d[CONTROLS[-1]], d[Y]])
        frame = pd.DataFrame(raw, index=d.index)
        within = raw - frame.groupby([d[k] for k in HOUR_FE]).transform("mean").to_numpy()
        x, y = within[:, :-1], within[:, -1]
        n, k = x.shape
        inverse = np.linalg.pinv(x)
        beta = inverse @ y
        scores = pd.DataFrame(inverse.T * (y - x @ beta)[:, None], index=d.index).groupby(d[CLUSTER]).sum()
        m = len(scores)
        t = len(transform)
        V = (scores.T @ scores).to_numpy()[:t, :t] * (m / (m-1)) * ((n-1) / (n-k-1))
        if number == 4:
            np.testing.assert_allclose(chart.cumulative, points @ beta[:5], atol=1e-8)
        for label, R, offset in [("slope", transform, 0),
                                 ("adjusted", points - wind_design.mean(axis=0), d[Y].mean())]:
            predicted = offset + R @ beta[:t]
            se = np.sqrt(np.diag(R @ V @ R.T))
            for suffix, value in [("", predicted), ("_se", se), ("_lower", predicted - 1.96*se),
                                  ("_upper", predicted + 1.96*se)]:
                np.testing.assert_allclose(chart[label + suffix], value, atol=1e-8)
        for extension in ("png", "pdf"):
            assert (ROOT / f"figures/wind_effects/figure_{number}.{extension}").stat().st_size > 5000
    print("Verified both figures, means, slopes, clustered errors, intervals and cumulative changes.")

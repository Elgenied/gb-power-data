"""Shared estimators for GB Tables 2 and A.2–A.4. All dates are British delivery dates."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/gb_hourly_201804_202512_cost_sample.csv"
RESULTS = ROOT / "results/linear"
RESULTS.mkdir(exist_ok=True, parents=True)
Y = "cost_subtotal_gbp_mwh"
WIND = "wind_forecast_gwh"
METERED = "wind_gwh"
DEMAND = "demand_forecast_gwh"
SOLAR = "solar_gwh"
GAS = "gas_sap_gbp_mwh"
TEMP = "temperature_f"
SQUARED = "temperature_f2_div1000"
DEW = "dew_point_f"
CLUSTER = "month_of_sample"
HOUR_FE = [CLUSTER, "local_hour"]
LABELS = {
    WIND: "Forecast wind (GWh)", METERED: "Metered wind (GWh)",
    DEMAND: "Forecast demand (GWh)", SOLAR: "Embedded solar (GWh)",
    GAS: "Gas SAP (£/MWh)", TEMP: "Temperature (°F)",
    SQUARED: "Temperature² / 1,000", DEW: "Dew point (°F)",
}
CONTROLS = [[DEMAND, SOLAR], [DEMAND, SOLAR, GAS],
            [DEMAND, SOLAR, GAS, TEMP, SQUARED],
            [DEMAND, SOLAR, GAS, TEMP, SQUARED, DEW]]


def load_sample():
    data = pd.read_csv(SAMPLE, parse_dates=["time_utc"]).set_index("time_utc")
    local = data.index.tz_convert("Europe/London")
    assert data.index.is_unique and data.index.is_monotonic_increasing
    assert data.cost_sample.all() and data.local_date.between("2018-04-01", "2025-12-31").all()
    assert data[CLUSTER].eq(local.strftime("%Y-%m")).all()
    assert data.local_hour.eq(local.hour).all() and data.local_date.eq(local.strftime("%Y-%m-%d")).all()
    data["year"] = local.year
    data["calendar_month"] = local.month
    data[TEMP] = data.temperature_c * 1.8 + 32
    data[SQUARED] = data[TEMP].pow(2) / 1000
    data[DEW] = data.dew_point_c * 1.8 + 32
    assert np.isfinite(data[[Y, WIND, *CONTROLS[-1]]]).all().all()
    return data


def estimate(data, outcome, regressors, fixed=HOUR_FE, instrument=None, *, return_cov=False):
    """OLS or exactly identified IV. An instrument replaces the first regressor in Z.

    One mean per interaction cell absorbs its intercept. The one-way cluster
    sandwich uses the equation residuals, including for IV. Count an absorbed
    intercept once when the fixed effects are nested in month-year clusters.
    """
    terms = [outcome, *regressors]
    if instrument:
        terms.append(instrument)
    raw = data[terms]
    if not np.isfinite(raw).all().all():
        raise ValueError("Select the complete sample explicitly before fitting.")
    if fixed:
        groups = data.groupby(fixed, sort=False)
        centered = raw - groups[terms].transform("mean")
        if groups.size().min() < 2:
            raise ValueError("Singleton fixed-effect cell. Check the estimation sample.")
        nested = groups[CLUSTER].nunique().max() == 1
        absorbed = 1 if nested else groups.ngroups
    else:
        centered = raw - raw.mean()
        absorbed = 1
    y = centered[outcome].to_numpy()
    x = centered[regressors].to_numpy()
    z = centered[[instrument, *regressors[1:]]].to_numpy() if instrument else x
    n, k = x.shape
    # QR avoids forming the normal equations with the correlated weather controls.
    q, r = np.linalg.qr(z, mode="reduced")
    if np.linalg.matrix_rank(r) != k:
        raise ValueError("Regressors or instruments are collinear.")
    moment = q.T @ x
    beta = np.linalg.solve(moment, q.T @ y)
    residual = y - x @ beta
    scores = pd.DataFrame(q * residual[:, None]).groupby(data[CLUSTER].to_numpy()).sum()
    m = len(scores)
    influence = np.linalg.solve(moment, scores.to_numpy().T)
    correction = (m / (m - 1)) * ((n - 1) / (n - k - absorbed))
    covariance = (influence @ influence.T) * correction
    se = np.sqrt(np.diag(covariance))
    critical = t.ppf(0.975, df=m - 1)
    # Report overall OLS R², including the absorbed effects. Omit it for IV.
    r2 = np.nan if instrument else 1 - residual @ residual / np.square(raw[outcome] - raw[outcome].mean()).sum()
    result = pd.DataFrame({
        "estimate": beta, "se": se, "lower": beta - critical * se, "upper": beta + critical * se,
        "observations": n, "clusters": m, "r_squared": r2,
    }, index=pd.Index(regressors, name="term"))
    if return_cov:
        return result, pd.DataFrame(covariance, index=regressors, columns=regressors)
    return result


def regression_table(models, terms):
    """Format a paper-style table, preserving full precision in separate CSVs."""
    rows = {}
    for term in terms:
        rows[LABELS[term]] = [f"{model.at[term, 'estimate']:.4f}" if term in model.index else ""
                              for model in models.values()]
        rows[f"SE · {LABELS[term]}"] = [f"({model.at[term, 'se']:.4f})" if term in model.index else ""
                                       for model in models.values()]
    rows["Observations"] = [f"{x.observations.iloc[0]:,}" for x in models.values()]
    rows["Month clusters"] = [str(x.clusters.iloc[0]) for x in models.values()]
    rows["Overall R²"] = [f"{x.r_squared.iloc[0]:.3f}" for x in models.values()]
    return pd.DataFrame.from_dict(rows, orient="index", columns=list(models))


def save_models(models, name):
    pd.concat(models, names=["model", "term"]).to_csv(RESULTS / f"{name}.csv")

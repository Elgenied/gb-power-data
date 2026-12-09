"""Small shared functions for the three notebooks. All amounts are nominal GBP."""
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import t
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ["constraints", "frequency_control", "positive_reserve",
              "negative_reserve", "energy_imbalance", "other"]
OUTCOMES = ["system_costs"] + COMPONENTS + ["wholesale_price", "emis_tCO2"]
CONTROLS = ["demand_forecast", "solar"]
BASIS = [f"w{i}" for i in range(1, 6)]
LABELS = {"system_costs": "Hourly cost subtotal", "constraints": "Constraints",
          "frequency_control": "Frequency control", "positive_reserve": "Positive reserve",
          "negative_reserve": "Negative reserve", "energy_imbalance": "Energy imbalance",
          "other": "Other", "wholesale_price": "Short-term market index",
          "emis_tCO2": "Estimated domestic fossil CO₂"}
REQUIRED = OUTCOMES + CONTROLS + ["wind_forecast", "wind", "demand", "volatility_24h"]

def load_hourly():
    data = pd.read_csv(ROOT / "data/gb_hourly.csv", parse_dates=["time_utc"])
    data = data.set_index("time_utc")
    assert data.index.is_unique and len(data) == 17544
    return data

def main_sample(data):
    # Define a common outcome sample so fitted component effects add to the total.
    return data.loc[data.index.year == 2024].dropna(subset=REQUIRED).copy()

def spline(wind, knots):
    """Continuous linear spline; each coefficient is one interval's slope."""
    w = np.asarray(wind, dtype=float)
    starts = np.r_[0., knots]
    ends = np.r_[knots, np.inf]
    values = {name: np.clip(w - lo, 0, hi - lo)
              for name, lo, hi in zip(BASIS, starts, ends)}
    index = wind.index if isinstance(wind, pd.Series) else None
    return pd.DataFrame(values, index=index)

def design(data, knots=None, controls=CONTROLS, daily=False, volatility=False):
    wind = (data[["wind_forecast"]].copy() if knots is None
            else spline(data.wind_forecast, knots))
    if volatility:
        for b in BASIS:
            wind[b + "_vol"] = wind[b] * data.volatility_24h
    month_hour = data.month_of_sample + "_" + data.local_hour.astype(str)
    fixed = pd.get_dummies(month_hour, prefix="mh", drop_first=True, dtype=float)
    if daily:
        # Date effects absorb daily gas prices, weather and other daily common shocks.
        # The redundant monthly intercept directions are dropped by matrix rank below.
        # Use hour-of-day + date here to avoid collinear month-hour/date dummies.
        fixed = pd.concat([
            pd.get_dummies(data.local_hour, prefix="hr", drop_first=True, dtype=float),
            pd.get_dummies(data.local_date, prefix="day", drop_first=True, dtype=float)
        ], axis=1)
    return sm.add_constant(pd.concat([wind, data[list(controls)], fixed], axis=1)).astype(float)

def fit(data, outcome, X, cluster="week"):
    # Thread limits also make execution predictable on a laptop.
    with threadpool_limits(limits=1):
        return sm.OLS(data[outcome], X).fit(
            cov_type="cluster", cov_kwds={"groups": data[cluster], "use_correction": True},
            use_t=True)

def critical(data, cluster="week"):
    return t.ppf(.975, data[cluster].nunique() - 1)

def linear_row(model, data, outcome, spec, term="wind_forecast", cluster="week"):
    b, se = model.params[term], model.bse[term]
    c = critical(data, cluster)
    return dict(outcome=outcome, specification=spec, term=term, estimate=b, se=se,
                lower=b-c*se, upper=b+c*se, n=int(model.nobs),
                clusters=data[cluster].nunique(), r_squared=model.rsquared)

def margins(model, data, X, knots, outcome, volatility=None):
    bins = np.searchsorted(knots, data.wind_forecast, side="right")
    rows = []
    covariance = model.cov_params().to_numpy()
    coefficients = model.params.to_numpy()
    crit = critical(data)
    positions = {name: i for i, name in enumerate(X.columns)}
    for q in range(5):
        subset = data.loc[bins == q]
        wind = subset.wind_forecast.mean()
        values = spline([wind], knots).iloc[0]
        point = X.mean().to_numpy(copy=True)
        slope = np.zeros(len(point))
        contribution = np.zeros(len(point))
        for b in BASIS:
            point[positions[b]] = values[b]
            contribution[positions[b]] = values[b]
            if volatility is not None:
                point[positions[b+"_vol"]] = values[b] * volatility
                contribution[positions[b+"_vol"]] = values[b] * volatility
        slope[positions[BASIS[q]]] = 1
        if volatility is not None:
            slope[positions[BASIS[q]+"_vol"]] = volatility
        row = dict(outcome=outcome, quintile=q+1, wind_gwh=wind,
                   observed_mean=subset[outcome].mean(), observations=len(subset))
        for label, vector in [("level", point), ("slope", slope),
                              ("contribution_from_zero", contribution)]:
            mean = vector @ coefficients
            se = np.sqrt(max(0., vector @ covariance @ vector))
            row.update({label: mean, label+"_lower": mean-crit*se, label+"_upper": mean+crit*se})
        rows.append(row)
    return pd.DataFrame(rows)

def save_table(table, name):
    (ROOT / "results").mkdir(exist_ok=True)
    table.to_csv(ROOT / "results" / name, index=False, float_format="%.9f")

def plot_style():
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 125, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True,
                         "grid.alpha": .15, "font.size": 10,
                         "axes.titlesize": 12, "savefig.bbox": "tight"})

def save_figure(fig, name):
    (ROOT / "figures").mkdir(exist_ok=True)
    fig.savefig(ROOT / "figures" / (name + ".png"), dpi=160)
    fig.savefig(ROOT / "figures" / (name + ".pdf"))

def pair_plot(table, outcomes, title, unit="£/MWh of national demand", show_raw=False,
              contribution=False):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.5), sharex=True,
                             gridspec_kw={"height_ratios": [1.15, 1]})
    colors = ["#163c61", "#168c9d", "#b66b24", "#8365a7", "#c05062", "#819264", "#777777"]
    for outcome, color in zip(outcomes, colors):
        z = table[table.outcome == outcome]
        for ax, metric in zip(axes, ["level", "slope"]):
            ax.errorbar(z.wind_gwh, z[metric],
                        yerr=[z[metric]-z[metric+"_lower"], z[metric+"_upper"]-z[metric]],
                        fmt="o-", capsize=3, color=color, lw=1.4, ms=4,
                        label=LABELS[outcome])
        if show_raw:
            axes[0].plot(z.wind_gwh, z.observed_mean, "--", color="#6e9e72",
                         label="Observed quintile mean")
        if contribution:
            axes[0].plot(z.wind_gwh, z.contribution_from_zero, "-.", color="#b34d42",
                         label="Fitted wind term relative to zero*")
    axes[0].set_title(title)
    axes[0].set_ylabel("Adjusted level\n" + unit)
    axes[1].set_ylabel("Marginal association\n(" + unit + ") / GWh wind")
    axes[1].set_xlabel("Forecast wind in the delivery hour (GWh)")
    axes[1].axhline(0, color=".5", lw=.7)
    axes[0].legend(frameon=False, fontsize=8, ncol=2)
    note = "2024 common sample; 95% intervals clustered by week. Lines join quintile estimates."
    if contribution:
        note += "\n*Zero-wind reference is an extrapolation, not an attributed-cost estimate."
    fig.text(.08, -.015, note, fontsize=8, color=".35")
    fig.tight_layout()
    return fig, axes

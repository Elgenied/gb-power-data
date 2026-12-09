# Methods and connection to the paper

The question is whether greater wind availability, and greater variability in wind output, are associated with higher recorded operating costs in Great Britain. The outcome is the subtotal of the six published half-hourly cost categories, not all balancing expenditure.

Reference: Claire Petersen, Mar Reguant and Lola Segura (2024), *Measuring the Impact of Wind Power and Intermittency*, Energy Economics 129, 107200. [Published article](https://doi.org/10.1016/j.eneco.2023.107200) · [Open working paper, October 2023](https://mreguant.github.io/papers/Measuring_the_Impact_of_Wind_Power.pdf) · [Replication repository](https://github.com/mreguant/wind-costs-intermittency).

Equation and figure numbers below refer to that open working paper. Python code in this repository implements the approach for GB data; it does not execute or reproduce the authors' Stata files. The replication files most relevant here are [analysis_regressions.do](https://github.com/mreguant/wind-costs-intermittency/blob/main/code_stata/analysis_regressions.do), [create_intermittency.do](https://github.com/mreguant/wind-costs-intermittency/blob/main/code_stata/create_intermittency.do) and [analysis_graphs.do](https://github.com/mreguant/wind-costs-intermittency/blob/main/code_stata/analysis_graphs.do).

## What is carried over

| Paper element | GB implementation | Location |
|---|---|---|
| Equation 1; Table 2 | Linear regression of operating cost intensity on forecast wind, controls and calendar effects | Notebook 2 |
| Equation 2; Figure 4 | Continuous five-piece wind spline; adjusted cost levels and marginal associations | Notebooks 2–3 |
| Equations 3–5; Figure 5(b) | Wind spline interacted with preceding-24-hour wind variability | Notebooks 1–3 |
| Figure 6(a) | Separate regressions for NESO's six signed cost categories | Notebook 3 |
| Price and emissions comparisons | Elexon short-term index and estimated metered fossil-generation emissions | Notebook 3 |

The uncertainty decomposition in Equation 6 / Figure 5(a), producer payments, subsidies, bidding analysis and welfare counterfactuals are not estimated. The single-vintage wind archive is insufficient for the uncertainty decomposition. Missing quantities are not replaced with assumed GB values.

## Sample and units

The reconstruction retains all 17,544 UTC hours in 2023–24. The main estimation sample is complete 2024 hours across wind, demand, solar, all cost components, price, estimated emissions and variability. The common sample allows component coefficients to add to the total. A cost-only sample checks the impact of that choice.

The timing screen excludes much of summer 2023. That year is kept for the coverage audit and a selected-season sensitivity, not pooled into the headline estimate. Missing values are not filled. The sample is one recent year, not a decade or a representative estimate for every GB market regime.

Wind and demand are GWh delivered during an hour. The main dependent variable is the signed sum of six NESO balancing-cost categories, divided by actual National Demand in MWh. It is an accounting-cost intensity, not a tariff or the national cost of wind. ND is net of embedded generation; changing its denominator can change the ratio. Complete-day regressions of total pounds provide a separate check.

## Regression and identification

**Cost scope check.** All 744 hours of August 2024 have cost observations. Their six-category subtotal is £245.52 million. The broader [September 2024 NESO monthly report](https://www.neso.energy/document/346236/download) gives £291.9 million for August in its comparison table. The difference is £46.38 million; it cannot be explained by missing August observations. The report covers additional procurement and accounting items, and revisions may also differ. No unverified allocation of that residual to specific services or delivery hours is made. The transcribed reference numbers and reproducible reconciliation are in data/reference/neso_august2024_report.csv and notebook 1. All plotted totals mean the reported hourly subtotal.

The main controls are forecast National Demand, estimated embedded solar and month-of-sample × British hour-of-day fixed effects. These calendar effects allow each month to have its own typical daily profile. Unlike the paper's richer specification, the main model has no explicit daily gas price, temperature or dew-point series.

The date-and-hour sensitivity absorbs all common daily factors, including daily gas and weather variation, but changes the variation identifying the coefficient. Neither approach accounts for every changing outage, network bottleneck, market rule or spatial weather pattern.

Actual wind can be curtailed in response to system conditions. Using a forecast recorded before delivery reduces that reverse-causality problem. Forecasts can still be correlated with omitted conditions and need not measure the same fleet as metered wind. These results are conditional associations; no instrumental-variable exclusion restriction is assumed.

Week-clustered standard errors allow arbitrary correlation within a calendar week. They assume independence across clusters, which is only approximate for weather and electricity markets. Small-sample cluster corrections and Student-t critical values with G−1 degrees of freedom are used. A month-clustered sensitivity is reported, but its 12 clusters provide weak grounds for precise inference. Statistical intervals do not reflect data-definition uncertainty.

## Spline construction and figures

Knots are the sample's 20th, 40th, 60th and 80th forecast-wind percentiles. Each basis accumulates wind within one interval and then stops at the next knot; the final basis has no upper cap. The five bases sum to wind. Each coefficient is the derivative in its own interval.

This follows the stated quintile approach. The public Stata regression file calls mkspline without pctile, while its graph preparation explicitly specifies pctile. Here percentile knots are set explicitly and saved in results/spline_knots.csv, avoiding ambiguity.

At each quintile's mean wind:
- Adjusted levels set the wind bases to that value and average the other design-matrix columns over the estimation sample.
- Marginal associations are the interval coefficients.
- Observed levels are the raw quintile means.
- The red wind term sums the fitted spline pieces relative to zero wind. It is not the local slope multiplied by wind. A zero-wind reference extrapolates outside the observed range and is not used to report an annual attributable bill.

Intervals for predictions and contrasts use the full covariance matrix. Component intervals should not be added: component errors are correlated. The highest-minus-lowest slope is tested directly instead of inferring a difference from two error bars.

## What variability means here

For each hour t, the paper's measure is SD{W_t − W_(t−h): h=1,…,24}. Subtracting a common W_t leaves the standard deviation unchanged, so it equals the sample standard deviation of the preceding 24 wind observations. It is not the SD of successive hourly ramps. All 24 lags are required and are computed before sample restriction.

The interaction model lets each spline slope depend linearly on this variability measure. It is a restriction of the paper's model with the uncertainty terms omitted. Conditional predictions are evaluated at the overall 5th, 50th and 95th variability percentiles. The within-quintile support table shows where these combinations are unusual. Variability of metered generation may itself reflect dispatch and curtailment, so it is not an exogenous treatment.

The paper's uncertainty metric uses multiple forecast horizons for one delivery time. A rolling standard deviation of errors across different delivery hours is a different object. This repository does not substitute one for the other.

## Verification

The notebooks check the complete UTC grid, clock-change day lengths, one hour's source arithmetic, signed component totals, the variability identity, spline-basis sums and coefficient additivity. Every published notebook is executed. Results and source-file fingerprints are committed; full price and raw source records are fetched locally.

The earlier dispatch, investment and regional market experiments remain on the [archive/market-models branch](https://github.com/Elgenied/gb-power-data/tree/archive/market-models). They are not inputs to these empirical estimates.

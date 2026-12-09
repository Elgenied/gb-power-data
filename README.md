# Wind and balancing costs in Great Britain

How much do balancing costs change when more wind is available, and does variability in wind output make a difference?

I explore these questions using public NESO and Elexon records, following the empirical approach in Petersen, Reguant and Segura's [*Measuring the Impact of Wind Power and Intermittency*](https://doi.org/10.1016/j.eneco.2023.107200). The project follows the data from half-hourly source files through cleaning, regression and interpretation.

The main sample contains **8,751 hours in 2024**. The 2023 records are used to investigate coverage and check sensitivity. The geographical scope is Great Britain: England, Scotland and Wales.

![Adjusted costs and marginal wind associations](figures/02_total_costs.png)

## Read the notebooks

1. **[Data: fetch, clean and check](notebooks/01_data.ipynb)** — trace one hour to its sources, convert MW to MWh, handle clock changes, check forecast timestamps and reconcile cost definitions.
2. **[Regressions](notebooks/02_regressions.ipynb)** — estimate a linear relationship, build a five-piece regression spline, add the paper's 24-hour variability measure and test alternative specifications.
3. **[Figures and findings](notebooks/03_figures_and_findings.ipynb)** — compare adjusted cost levels, marginal associations, cost categories, variability, prices and estimated emissions.

All three notebooks include executed tables and figures. The [methods note](METHODS.md) connects each analysis to the paper's equations and figures. The [source guide](SOURCES.md) explains the input fields, units, coverage and licences.

## What the estimates show

In the main linear model, an extra GWh of forecast wind is associated with **£1.27 more reported balancing cost per MWh of national demand**, with a week-clustered 95% interval of **£1.12–£1.42**. The estimate is £1.24 with date and hour controls.

The spline suggests a larger marginal association in the highest wind quintile than the lowest: approximately **1.94 versus 0.60**, in the same units. Constraints account for most of the relationship. These are GB estimates; the model is not fitted to reproduce the Spanish results.

The additional variability interactions are less conclusive: their joint test has **p = 0.052**. This is limited evidence under the chosen specification, not proof that variability has no effect.

## Two data limitations that shape the analysis

**The cost series is a subtotal.** NESO's six half-hourly cost categories sum to £245.52 million in August 2024. Its broader monthly report gives £291.9 million. The notebook reconciles these scopes and does not invent hourly observations for the difference. All cost results here refer to the reported hourly subtotal, not the complete GB balancing bill.

**Forecast availability matters.** Some archived wind forecasts carry issue timestamps after delivery. The timing screen removes much of summer 2023, which is why 2024 is the main sample. The archive also lacks multiple forecast vintages for each delivery hour, so the paper's forecast-uncertainty decomposition cannot be reproduced. The variability measure is implemented; uncertainty is left unestimated.

These regressions describe conditional associations. They do not establish a complete causal intermittency charge, a household-bill effect or the overall welfare value of wind.

## Run it locally

Use Python 3.11 or newer in a virtual environment, from the repository root:

~~~sh
python -m pip install -r requirements.txt
python scripts/run_notebooks.py
~~~

The runner uses the same Python interpreter as the command. It executes the three notebooks in order and updates their saved outputs. The first notebook downloads and caches the sources; a fresh run may take several minutes. Alternatively, open the notebooks with:

~~~sh
python -m jupyterlab
~~~

To redraw the figures from the included regression tables without downloading source data:

~~~sh
python scripts/run_notebooks.py 03_figures_and_findings.ipynb
~~~

Raw files go in raw/ and the rebuilt hourly table in data/gb_hourly.csv. Set the GB_RAW environment variable to reuse a cache elsewhere. A new empty cache directory fetches a new source snapshot. Historical revisions can change results; [source fingerprints](results/source_manifest.csv) identify the files used for the saved analysis.

The public files include aggregate result tables and PNG/PDF figures. Full hourly and provider-level price records are downloaded locally.

## Earlier work

The previous dispatch, investment and regional market exercises are preserved on [archive/market-models](https://github.com/Elgenied/gb-power-data/tree/archive/market-models). They grew out of [Mar Reguant's Electricity Markets Crash Course](https://mreguant.github.io/em-course/). This branch focuses on the empirical wind-cost question.

Supported by National Energy SO Open Data. Contains BMRS data © Elexon Limited copyright and database right 2023–2024. Source data remain subject to their publishers' licences; see [SOURCES.md](SOURCES.md).

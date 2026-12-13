# Wind forecasts and balancing costs in Great Britain

Would an extra gigawatt-hour of wind make the same difference to balancing costs on a calm day as it would on a windy one?

I started looking into this after an energy economics workshop. I came across a [study of the Spanish electricity market](https://doi.org/10.1016/j.eneco.2023.107200) by Claire Petersen, Mar Reguant and Lola Segura and wanted to see how their approach would work with British data.

## What I found

Across 66,849 hours from April 2018 to December 2025, an extra GWh of day-ahead forecast wind was associated with **£1.29 more per MWh of national demand** in reported balancing costs.

That average hides quite a bit. Take two increases of the same size. When the forecast goes from 3 to 4 GWh, the model estimates a rise of about £0.72 per MWh of demand. From 15 to 16 GWh, the estimate is £2.00. At the very lowest wind levels there's too much uncertainty to tell whether costs rise or fall.

I use six categories of costs published by NESO. Together they cover only part of the balancing bill. These estimates leave open how much of the difference comes from network constraints, forecast errors or other conditions on the system.

## Notebooks

The tables and figures are saved in the notebooks. For the two charts, go straight to [notebook 4](notebooks/04_annual_and_nonlinear_effects.ipynb).

1. [Building the hourly dataset](notebooks/01_data.ipynb) — how I matched the forecasts, settlement periods and costs across sources.
2. [Linear regression](notebooks/02_linear_regression.ipynb) — summary statistics and the four specifications in Tables 1 and 2.
3. [Robustness checks](notebooks/03_robustness_checks.ipynb) — what changes when I use metered wind, compare different hours or aggregate costs by day.
4. [Annual and nonlinear estimates](notebooks/04_annual_and_nonlinear_effects.ipynb) — how the relationship varies across years and at different levels of forecast wind.

## A note on the demand forecasts

I originally wanted ten years of data. The half-hourly cost files I found start in April 2018, and Elexon's demand forecasts have gaps. I used forecasts published by Ofgem and NESO to recover earlier observations. Where neither source had both half-hours, I left the hour out of the regression. I didn't interpolate.

The archives use different publication times. On the 39,301 hours where I could compare both sources directly, switching between them changed the wind coefficient by less than 0.0001. That check is in notebook 3.

## Running the analysis

From the repository root, in a Python 3.11 virtual environment, run

```sh
python -m pip install -r requirements.txt
python scripts/run_notebooks.py
python scripts/verify.py
```

The first run downloads the public inputs and caches them under `raw/coverage/`. The notebooks write the hourly files to `data/`, the tables to `results/` and the charts to `figures/`. The verification script checks the sample counts and estimates for the data used here. Revisions by the publishers can change those counts.

## Sources

I used the [paper](https://mreguant.github.io/papers/Measuring_the_Impact_of_Wind_Power.pdf) and the [authors' Stata code](https://github.com/mreguant/wind-costs-intermittency). The first notebook links to each GB data source. The weather instrument in notebook 3 uses data from the NASA POWER Project at NASA Langley Research Center.

Supported by [National Energy SO Open Data](https://www.neso.energy/data-portal/neso-open-licence). Contains [BMRS data](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/) © Elexon Limited copyright and database right 2018–2025.

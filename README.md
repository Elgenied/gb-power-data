# GB Power Data

I started with a question about what happens to Great Britain's electricity price on a windy day. Answering it meant deciding how to match forecasts to outturns, what counts as an hourly price and which missing observations matter. This project follows those decisions from public NESO and Elexon records through to experiments with dispatch, investment, carbon policy and transmission.

The clearest example is 2023. The mean short-term electricity price was **£93.53/MWh** across 8,746 hours with a price. Requiring an eligible wind forecast as well left **5,751 hours** and raised the mean to **£100.92/MWh**. June through September disappeared from the paired sample. The £7.39/MWh difference comes from which delivery hours enter the calculation.

![Monthly chart showing the price and wind-forecast overlap and its effect on the price sample](figures/coverage.png)

## Notebooks

1. [Build one hour](notebooks/01_build_one_hour.ipynb) follows the 23:00 UTC delivery hour on 13 January 2024 from source records to energy, cost and estimated emissions. It also walks through the autumn clock change and shows how to combine provider prices using a small illustrative example.
2. [Audit the forecast sample](notebooks/02_audit_forecast_coverage.ipynb) compares monthly coverage and annual prices for the available-price and paired samples. It traces the timing rule back to a wind forecast record with an archive timestamp after its delivery date.
3. [Wind, prices and balancing](notebooks/03_wind_prices_and_balancing.ipynb) compares 2024 price and emissions outcomes across wind conditions. It calculates a wind-weighted capture price, keeps LCOE on its own basis and fits balancing-cost regressions that control for expected demand.
4. [Build representative market states](notebooks/04_representative_market_states.ipynb) compresses 8,759 eligible hours into 100 or 500 weighted states. It checks where that shortcut holds up and what it does to peak and negative prices.
5. [Clear the market](notebooks/05_market_clearing.ipynb) traces the marginal unit and tests competitive and strategic dispatch. Adding 5 GW of wind lowers the weighted model price from £68.73 to £64.54/MWh.
6. [Test new investment](notebooks/06_investment.ipynb) compares gas entry before and after existing plants retire, then lets the model choose gas, wind and solar capacity under alternative carbon costs and demand.
7. [Compare carbon pricing and renewable support](notebooks/07_carbon_and_renewable_support.ipynb) balances the subsidy levy and finds a carbon price that delivers the same domestic emissions.
8. [Follow power over the Scottish boundary](notebooks/08_scottish_boundary.ipynb) compares dispatch, regional prices and emissions with different carbon coverage and transfer limits. A worked state ties a £57/MWh regional price gap to a binding line.

The notebooks include their executed figures and tables. The [model notes](MODELS.md) link the British assumptions, scenario CSVs and relevant course slide pages.

## Rerun the analysis

Start in the repository root. The first two notebooks run with the included examples and monthly summary.

```sh
python -m pip install -r requirements.txt
python -m jupyterlab
```

For notebook 03 onwards, fetch the public records and build the hourly data and model inputs.

```sh
python scripts/download_sources.py
python scripts/build_hourly.py
python scripts/summarize.py
python scripts/prepare_supply.py
python scripts/prepare_regions.py
```

Run notebook 04 to generate the 100- and 500-state national inputs used by notebooks 05–07. Notebook 08 reads the regional states built by `prepare_regions.py`. For notebooks 05–08 install the Ipopt executable. On 64-bit Windows, run `python scripts/install_ipopt_windows.py`. On macOS and Linux, use an Ipopt build with the AMPL executable on PATH. HiGHS comes from `requirements.txt`. The model notebooks retrieve the referenced solver functions from the course website on the first run and check their fingerprints.

Cached source files go in `raw/`, generated inputs in `data/` and rerun scenario tables in `runs/`. The hourly and provider-level price records come from Elexon when you rebuild locally. The committed monthly and scenario tables are snapshots. Source revisions can change the results of a fresh download.

## Scope

The data cover England, Scotland and Wales in 2023–24. The electricity price is a short-term Elexon market index expressed in nominal £/MWh on a flat hourly delivery basis. The wind forecast rule checks the archive timestamp against the British delivery date. It establishes which archived values pass that test. Assessing actual forecast errors also requires matching the forecast and metered fleets.

The project grew out of [Mar Reguant’s Electricity Markets Crash Course](https://mreguant.github.io/em-course/). The price comparisons, British input pipeline and model experiments use a GB calibration. [Source fields, methods and attribution](SOURCES.md)

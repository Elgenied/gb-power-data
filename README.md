# GB Power Data

I wanted to see how much of an electricity-market result is decided before the analysis starts. This project builds an hourly dataset for Great Britain from NESO and Elexon records, then measures what happens when the usable wind-forecast sample changes.

The clearest example is 2023. The mean short-term electricity price was **£93.53/MWh** across 8,746 hours with a price. Requiring an eligible wind forecast as well left **5,751 hours** and raised the mean to **£100.92/MWh**. June through September disappeared from the paired sample. The £7.39/MWh difference comes from which delivery hours enter the calculation.

![Monthly chart showing the price and wind-forecast overlap and its effect on the price sample](figures/coverage.png)

## Notebooks

1. [Build one hour](notebooks/01_build_one_hour.ipynb) follows the 23:00 UTC delivery hour on 13 January 2024 from source records to energy, cost and estimated emissions. It also walks through the autumn clock change and shows how to combine provider prices using a small illustrative example.
2. [Audit the forecast sample](notebooks/02_audit_forecast_coverage.ipynb) compares monthly coverage and annual prices for the available-price and paired samples. It traces the timing rule back to a wind forecast record with an archive timestamp after its delivery date.

## Reproduce the dataset

Both notebooks run from the small files included here. To run them locally, create a Python environment, then start JupyterLab in the repository.

```sh
python -m pip install -r requirements.txt
python -m jupyterlab
```

To rebuild the 17,544-hour dataset and regenerate the monthly summary from the source APIs, run these commands from the repository root. The downloader caches files in `raw/`. The hourly CSV is generated at `data/data_gb.csv`.

```sh
python scripts/download_sources.py
python scripts/build_hourly.py
python scripts/summarize.py
```

The checked-in monthly table is a snapshot of the source records used for the analysis. Source revisions can change a fresh rebuild. The repository includes aggregate price results and a synthetic provider-level example. The hourly index and provider-level records are downloaded locally from Elexon.

## Scope

The data cover England, Scotland and Wales in 2023–24. The electricity price is a short-term Elexon market index expressed in nominal £/MWh on a flat hourly delivery basis. The wind forecast rule checks the archive timestamp against the British delivery date. It establishes which archived values pass that test. Assessing actual forecast errors also requires matching the forecast and metered fleets.

The project grew out of the first empirical exercise in [Mar Reguant’s Electricity Markets Crash Course](https://mreguant.github.io/em-course/). [Source fields, methods and attribution](SOURCES.md)

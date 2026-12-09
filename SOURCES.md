# Sources and methods

Contains BMRS data © Elexon Limited copyright and database right 2023–2024. [Elexon BMRS open data licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/)

Supported by National Energy SO Open Data. [NESO Open Data Licence](https://www.neso.energy/data-portal/neso-open-licence)

## Input to output

| Output | Publisher and dataset | Transformation |
|---|---|---|
| Demand, GWh | [NESO Historic Demand](https://www.neso.energy/data-portal/historic-demand-data) | Use National Demand (ND), the outturn definition that corresponds to the National Demand Forecast. Integrate each average MW reading over half an hour. |
| Estimated embedded solar, GWh | NESO Historic Demand, EMBEDDED_SOLAR_GENERATION | Integrate the estimated MW series over each half-hour. This is embedded solar, not a census of every solar generator. |
| Demand forecast, GWh | [Elexon NDF](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/NDF) | For national boundary N, keep the last forecast published on the preceding British calendar date for each delivery interval. |
| Metered wind, GWh | [NESO Operational Metered Wind Output](https://www.neso.energy/data-portal/monthly-operational-metered-wind-output) | Use Total, the published combined output for Scotland and England/Wales. Convert average MW to GWh delivered. |
| Wind forecast, GWh | [NESO Historic Day Ahead Wind Forecasts](https://www.neso.energy/data-portal/day-ahead-wind-forecast) | Take the incentive forecast where its archive timestamp falls before the delivery date in Britain, output is nonnegative and capacity is positive. |
| Wholesale price, £/MWh | [Elexon MID](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/MID) | Within each half-hour, weight provider indices by positive reported volume. Then average the two half-hour prices equally to represent flat hourly delivery. |
| Reported balancing-cost subtotal, £/MWh | [NESO Daily Balancing Costs](https://www.neso.energy/data-portal/daily-balancing-costs-balancing-services-use-system) | Sum the six signed cost components and divide by actual national demand in MWh. This ratio measures reported costs per unit of demand for the hour. |
| Estimated fossil emissions, tonnes CO₂ | [Elexon FUELHH](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/FUELHH) and [NESO fuel factors](https://api.carbonintensity.org.uk/intensity/factors) | Select latest publication per delivery and fuel. Convert MW to MWh and apply 0.394 for combined-cycle gas, 0.651 for open-cycle gas, 0.937 for coal and 0.935 tCO₂/MWh for oil. The estimate covers domestic generation from those four fuels. |

## Time and coverage

Settlement dates follow the British clock. Convert local midnight to UTC and add 30 minutes for each period since midnight. Use Elexon's UTC delivery start for NDF, MID and FUELHH. The output keeps all 17,544 calendar hours. A field remains blank if either underlying half-hour is missing. Calendar columns encode the UTC interval start with an hour range of 1–24 and Sunday as weekday 0.

The coverage report counts calendar hours and available forecast, price, cost and complete-case observations by UTC month. Regression fixed effects use British local month and hour. A descriptive sample comparison measures sensitivity to an inclusion rule; it does not establish causality.

## Files included

The small files in `data/examples` are extracts of the source records listed above. The demand forecast extract is already filtered for the publication rule, as it is in the download cache. The file `price_example.csv` uses illustrative numbers. Each source dataset remains governed by its publisher's terms.

The current notebooks use `data/gb_hourly.csv`, which includes a UTC timestamp, all six separate cost components in pounds and £/MWh, embedded solar, variability and British calendar fields. The builder also retains `data/data_gb.csv` for compatibility with the earlier workshop exercises. Neither full hourly file nor the raw/provider-level records is committed. The public repository contains aggregate regression outputs and figures.

`results/source_manifest.csv` records filenames, source catalogue links, byte counts and SHA-256 hashes for the cache used in the executed notebooks. These are fingerprints of cached inputs, not claims about original retrieval dates. NESO and Elexon can revise historical data; a fresh download may produce different hashes and results. Existing cache files are never silently refreshed. To obtain a new source snapshot, set GB_RAW to a new directory and rerun the first notebook.

## Cost categories and generation coverage

Keep the six source headings separate: Energy Imbalance, Frequency Control, Positive Reserve, Constraints, Negative Reserve and Other. Sum their signed £ amounts within each hour. Component rate columns share the same National Demand denominator. No cost category is assumed to be exclusively caused by wind, and the total is not a complete social cost or total power-system expenditure.

The six-category sum is also **not the complete monthly balancing expenditure**. For August 2024 the full set of hourly observations sums to £245.52m, compared with £291.9m in the broader [September 2024 NESO monthly report's August comparison column](https://www.neso.energy/document/346236/download). Notebook 1 compares total, constraint and frequency costs. The report includes a broader set of procurement/accounting items; revisions can differ too. Its rounded reference values are transcribed with attribution in data/reference/neso_august2024_report.csv. The regression uses the observed hourly subtotal and does not allocate the monthly residual artificially.

The [resource field dictionary](https://www.neso.energy/data-portal/daily-balancing-costs-balancing-services-use-system/daily_balancing_costs_2024-2025) identifies the six cost fields as £. Its generic introductory sentence mentions per-MWh costs, but the field-level units and values are the relevant definitions for these columns. This is another reason to inspect the schema rather than infer units from a dataset title.

National Demand is a transmission-system definition net of embedded generation. Operational metered wind and the incentive-forecast fleet have different coverage conventions; neither should be assumed to represent every GB wind farm. The source archive's publication timestamp is used as a timing screen. It does not establish a complete, unrevised history of forecast information.

FUELHH revisions are resolved by retaining the latest publication per delivery start and fuel type. All four fossil categories are required for the emissions sum; a missing fuel entry is not silently interpreted as zero. Fixed fuel factors are convenient approximations and do not reflect plant efficiency or cycling hour by hour. The factors are 0.394, 0.651, 0.937 and 0.935 tonnes/MWh for combined-cycle gas, open-cycle gas, coal and oil respectively.

## Download interfaces

NESO resource URLs are resolved from its [CKAN catalogue API](https://api.neso.energy/api/3/action/package_show?id=historic-demand-data) using dataset and resource names. Financial-year cost and wind files span April–March, so three files cover the two calendar years. The downloader selects demand files for 2023 and 2024 and the historic forecast archive.

Elexon's `/bmrs/api/v1/datasets/{dataset}/stream` endpoints provide NDF, MID and FUELHH. The downloader uses each endpoint's time-parameter convention and combines weekly responses by delivery timestamp. Positive MID trade volumes supply the provider weights; negative prices are valid observations and are retained. The final hourly index equally weights the two half-hour prices, representing flat hourly delivery.

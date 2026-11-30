# Sources and methods

Contains BMRS data © Elexon Limited copyright and database right 2023–2024. [Elexon BMRS open data licence](https://www.elexon.co.uk/bsc/data/balancing-mechanism-reporting-agent/copyright-licence-bmrs-data/)

Supported by National Energy SO Open Data. [NESO Open Data Licence](https://www.neso.energy/data-portal/neso-open-licence)

## Input to output

| Output | Publisher and dataset | Transformation |
|---|---|---|
| Demand, GWh | [NESO Historic Demand](https://www.neso.energy/data-portal/historic-demand-data) | Use National Demand (ND), the outturn definition that corresponds to the National Demand Forecast. Integrate each average MW reading over half an hour. |
| Demand forecast, GWh | [Elexon NDF](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/NDF) | For national boundary N, keep the last forecast published on the preceding British calendar date for each delivery interval. |
| Metered wind, GWh | [NESO Operational Metered Wind Output](https://www.neso.energy/data-portal/monthly-operational-metered-wind-output) | Use Total, the published combined output for Scotland and England/Wales. Convert average MW to GWh delivered. |
| Wind forecast, GWh | [NESO Historic Day Ahead Wind Forecasts](https://www.neso.energy/data-portal/day-ahead-wind-forecast) | Take the incentive forecast where its archive timestamp falls before the delivery date in Britain, output is nonnegative and capacity is positive. |
| Wholesale price, £/MWh | [Elexon MID](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/MID) | Within each half-hour, weight provider indices by positive reported volume. Then average the two half-hour prices equally to represent flat hourly delivery. |
| Balancing costs, £/MWh | [NESO Daily Balancing Costs](https://www.neso.energy/data-portal/daily-balancing-costs-balancing-services-use-system) | Sum the six signed cost components and divide by actual national demand in MWh. This ratio measures incurred costs per unit of demand for the hour. |
| Estimated fossil emissions, tonnes CO₂ | [Elexon FUELHH](https://bmrs.elexon.co.uk/api-documentation/endpoint/datasets/FUELHH) and [NESO fuel factors](https://api.carbonintensity.org.uk/intensity/factors) | Select latest publication per delivery and fuel. Convert MW to MWh and apply 0.394 for combined-cycle gas, 0.651 for open-cycle gas, 0.937 for coal and 0.935 tCO₂/MWh for oil. The estimate covers domestic generation from those four fuels. |

## Time and coverage

Settlement dates follow the British clock. Convert local midnight to UTC and add 30 minutes for each period since midnight. Use Elexon's UTC delivery start for NDF, MID and FUELHH. The output keeps all 17,544 calendar hours. A field remains blank if either underlying half-hour is missing. Calendar columns encode the UTC interval start with an hour range of 1–24 and Sunday as weekday 0.

In the monthly report, a **priced hour** has a short-term price and a **paired hour** has both a price and an eligible wind forecast. Annual means reconstructed from the report use the number of contributing hours as weights. The sample comparison measures the sensitivity of a descriptive price mean to an inclusion rule. It makes no causal claim about wind and prices.

## Files included

The small files in `data/examples` are extracts of the source records listed above. The demand forecast extract is already filtered for the publication rule, as it is in the download cache. The file `price_example.csv` uses illustrative numbers. The monthly coverage table reports computed counts and means. Each source dataset remains governed by its publisher's terms.

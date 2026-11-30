"""Measure the coverage and price effect of requiring a usable wind forecast."""
from pathlib import Path
import pandas as pd


def monthly_coverage(market):
    month = pd.to_datetime(market[["year", "month"]].assign(day=1)).dt.to_period("M")
    usable_price = market.wholesale_price.notna()
    usable_forecast = market.wind_forecast.notna()
    metrics = market.assign(
        month=month,
        priced=usable_price,
        paired=usable_price & usable_forecast,
        paired_price=market.wholesale_price.where(usable_forecast),
    )
    return metrics.groupby("month").agg(
        hours=("hour", "size"),
        priced_hours=("priced", "sum"),
        paired_hours=("paired", "sum"),
        mean_price=("wholesale_price", "mean"),
        paired_mean_price=("paired_price", "mean"),
    )


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    report = monthly_coverage(pd.read_csv(root / "data" / "data_gb.csv"))
    report.to_csv(root / "data" / "monthly_coverage.csv", float_format="%.8f")

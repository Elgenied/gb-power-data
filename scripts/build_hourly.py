"""Map GB settlement periods to UTC and aggregate complete pairs of half-hours."""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
DATA.mkdir(exist_ok=True)
COST_FIELDS = ["Energy Imbalance", "Frequency Control", "Positive Reserve",
               "Constraints", "Negative Reserve", "Other"]


def by_period(frame, dates, periods, date_format, *, half):
    # Settlement periods count half-hours from *local* midnight on 46/48/50-period days.
    local_midnight = pd.to_datetime(frame[dates], format=date_format).dt.tz_localize("Europe/London")
    frame.index = local_midnight.dt.tz_convert("UTC") + pd.to_timedelta((frame[periods] - 1) * 30, unit="min")
    assert frame.index.is_unique
    return frame.reindex(half)


def eligible_wind_forecast(frame, half):
    frame = frame.set_index(pd.to_datetime(frame.Datetime_GMT, utc=True))
    frame = frame.loc[frame.index.isin(half)]
    assert frame.index.is_unique
    frame = frame.reindex(half)
    issued = pd.to_datetime(frame.Forecast_Timestamp, utc=True).dt.tz_convert("Europe/London")
    before_day = issued.dt.date < half.tz_convert("Europe/London").date
    valid = before_day & (frame.Incentive_forecast >= 0) & (frame.Capacity > 0)
    return frame.Incentive_forecast.where(valid)


def strict_hour(frame):
    groups = frame.resample("h")
    return groups.mean().where(groups.count() == 2)

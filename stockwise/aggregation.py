from __future__ import annotations

import numpy as np
import pandas as pd

from .data_import import median_item_date_gap_days
from .models import ForecastSettings


def sales_period_start(series: pd.Series, settings: ForecastSettings) -> pd.Series:
    if settings.frequency_label == "Weekly":
        return series.dt.to_period("W-SUN").dt.start_time
    return series.dt.to_period("M").dt.to_timestamp()


def is_daily_like_sales_input(df: pd.DataFrame) -> bool:
    median_gap = median_item_date_gap_days(df)
    return median_gap is not None and median_gap <= 2


def build_period_sales(df: pd.DataFrame, settings: ForecastSettings) -> pd.DataFrame:
    period_df = df.copy()
    period_df["period"] = sales_period_start(period_df["date"], settings)

    if settings.frequency_label == "Weekly" and is_daily_like_sales_input(period_df):
        coverage = (
            period_df.groupby(["item", "period"])["date"]
            .nunique()
            .reset_index(name="covered_days")
        )
        complete_periods = coverage[coverage["covered_days"] == 7][["item", "period"]]
        period_df = period_df.merge(complete_periods, on=["item", "period"], how="inner")

    grouped = (
        period_df.groupby(["item", "period"], as_index=False)
        .agg(
            units_sold=("units_sold", "sum"),
            sales_value=("sales_value", "sum"),
            unit_price=("unit_price", "median"),
            unit_cost=("unit_cost", "median"),
            category=("category", first_non_empty),
            supplier=("supplier", first_non_empty),
            store=("store", first_non_empty),
        )
        .sort_values(["item", "period"])
    )

    frames: list[pd.DataFrame] = []
    for item, item_df in grouped.groupby("item"):
        full_index = pd.date_range(
            item_df["period"].min(),
            item_df["period"].max(),
            freq=settings.date_frequency,
        )
        reindexed = item_df.set_index("period").reindex(full_index)
        reindexed.index.name = "period"
        reindexed["item"] = item
        reindexed["units_sold"] = reindexed["units_sold"].fillna(0)
        reindexed["sales_value"] = reindexed["sales_value"].fillna(0)
        reindexed["unit_price"] = reindexed["unit_price"].ffill().bfill()
        reindexed["unit_cost"] = reindexed["unit_cost"].ffill().bfill()
        for column in ("category", "supplier", "store"):
            reindexed[column] = reindexed[column].ffill().bfill().fillna("")
        frames.append(reindexed.reset_index())

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def latest_stock_by_item(df: pd.DataFrame) -> pd.Series:
    stock_rows = df.dropna(subset=["current_stock"]).sort_values(["item", "date"])
    if stock_rows.empty:
        return pd.Series(dtype=float)
    return stock_rows.groupby("item")["current_stock"].last()


def first_non_empty(values: pd.Series) -> str:
    non_empty = values.dropna().astype(str)
    non_empty = non_empty[non_empty.str.strip() != ""]
    return "" if non_empty.empty else str(non_empty.iloc[0])


def median_or_zero(series: pd.Series) -> float:
    value = series.dropna().median()
    return 0.0 if pd.isna(value) else float(value)


def format_period_label(settings: ForecastSettings) -> str:
    return "month" if settings.frequency_label == "Monthly" else "week"


def validate_frequency_choice(df: pd.DataFrame, settings: ForecastSettings) -> str | None:
    if settings.frequency_label != "Weekly":
        return None
    median_gap = median_item_date_gap_days(df)
    if median_gap is not None and median_gap > 10:
        return (
            "Weekly forecasting needs daily or weekly sales rows. "
            f"Your data looks less frequent, with a typical gap of {median_gap:.0f} days between sales dates. "
            "Use Monthly display period or upload daily/weekly sales data."
        )
    return None


def date_range_warning(df: pd.DataFrame, settings: ForecastSettings) -> str | None:
    min_date = df["date"].min()
    max_date = df["date"].max()
    if pd.isna(min_date) or pd.isna(max_date):
        return "No usable date range was found."
    if min_date.year != max_date.year:
        return (
            f"Your data spans {min_date.date()} to {max_date.date()}. "
            "The app can continue, but compare forecasts carefully when the range crosses years."
        )
    if settings.frequency_label == "Weekly" and min_date.month == 1 and max_date.month == 12:
        return None
    expected_start = pd.Timestamp(year=min_date.year, month=1, day=1)
    expected_end = pd.Timestamp(year=min_date.year, month=12, day=31)
    if min_date != expected_start or max_date != expected_end:
        return (
            f"Your data spans {min_date.date()} to {max_date.date()}. "
            "A full January-to-December history gives stronger seasonal forecasts, but this range can still be analysed."
        )
    return None


def one_year_history_warning(period_sales: pd.DataFrame, settings: ForecastSettings) -> str | None:
    expected_periods = 12 if settings.frequency_label == "Monthly" else 51
    counts = period_sales.groupby("item")["period"].nunique()
    if counts.empty or counts.min() >= expected_periods:
        return None
    short_items = counts[counts < expected_periods].sort_values().head(5)
    item_text = ", ".join(f"{item} ({count} periods)" for item, count in short_items.items())
    return (
        f"Some products have less than one year of {format_period_label(settings)}ly history: "
        f"{item_text}. Forecast confidence will be lower for these items."
    )

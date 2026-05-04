from __future__ import annotations

import numpy as np
import pandas as pd

from .data_import import frequency_guess
from .models import ColumnMapping, DataIssue, DataQualityReport, MeasureContext


def build_data_quality_report(
    raw_data: pd.DataFrame,
    cleaned_data: pd.DataFrame,
    mapping: ColumnMapping,
    measure: MeasureContext,
) -> DataQualityReport:
    issues: list[DataIssue] = []
    dropped_rows = len(raw_data) - len(cleaned_data)
    if dropped_rows > 0:
        issues.append(
            DataIssue(
                "warning",
                "Rows removed during cleaning",
                f"{dropped_rows:,} rows could not be used because required values were missing, negative, or invalid.",
                dropped_rows,
                "Check the source file for blank dates, blank product names, non-numeric sales values, or negative sales.",
            )
        )

    duplicate_rows = int(cleaned_data.duplicated(["date", "item"]).sum())
    if duplicate_rows:
        issues.append(
            DataIssue(
                "info",
                "Multiple rows for the same product and date",
                "The app will sum duplicate product/date rows. This is normal for transaction-level exports but should be checked for accidental duplicates.",
                duplicate_rows,
                "No action is needed if each row is a real transaction.",
            )
        )

    if not measure.can_reorder_units:
        issues.append(
            DataIssue(
                "warning",
                "Sales value is not physical stock",
                "The file appears to contain sales value rather than unit counts, so the app will forecast demand value but will not calculate exact stock-up units.",
                0,
                "Map a units-sold column or provide unit prices and choose unit estimation if you need reorder quantities.",
            )
        )

    missing_stock_items = int(
        cleaned_data.groupby("item")["current_stock"].apply(lambda values: values.dropna().empty).sum()
    )
    if missing_stock_items:
        issues.append(
            DataIssue(
                "warning",
                "Current stock is missing",
                f"{missing_stock_items:,} products do not have a current stock count.",
                missing_stock_items,
                "Add latest stock counts if you want reorder quantities instead of demand forecasts only.",
            )
        )

    if cleaned_data["unit_cost"].dropna().empty:
        issues.append(
            DataIssue(
                "info",
                "Unit costs are missing",
                "Gross profit and budget planning will be limited because no purchase cost column was mapped.",
                0,
                "Map unit cost if you want profit and budget-aware order recommendations.",
            )
        )

    if cleaned_data["unit_price"].dropna().empty:
        issues.append(
            DataIssue(
                "info",
                "Unit prices are missing",
                "Revenue estimates will be limited because no selling price column was mapped.",
                0,
                "Map unit price if your file includes one.",
            )
        )

    product_periods = cleaned_data.groupby("item")["date"].nunique()
    short_history = int((product_periods < 4).sum())
    if short_history:
        issues.append(
            DataIssue(
                "warning",
                "Some products have very short history",
                f"{short_history:,} products have fewer than four dated sales observations.",
                short_history,
                "Forecast confidence will be lower for these products.",
            )
        )

    spike_count = count_spikes(cleaned_data)
    if spike_count:
        issues.append(
            DataIssue(
                "info",
                "Possible sales spikes found",
                f"{spike_count:,} product/date rows are much higher than that product's usual sales.",
                spike_count,
                "Check whether these were promotions, one-off events, or data entry errors.",
            )
        )

    if cleaned_data["date"].dt.year.nunique() > 1:
        issues.append(
            DataIssue(
                "info",
                "Multiple years are available",
                "The app can use the selected date range, but the forecast is easier to interpret when the intended planning period is clear.",
                int(cleaned_data["date"].dt.year.nunique()),
                "Use the date filter to choose the year or period you want to analyse.",
            )
        )

    return DataQualityReport(
        row_count=len(cleaned_data),
        product_count=int(cleaned_data["item"].nunique()),
        date_min=cleaned_data["date"].min(),
        date_max=cleaned_data["date"].max(),
        frequency_guess=frequency_guess(cleaned_data),
        issues=tuple(issues),
    )


def count_spikes(cleaned_data: pd.DataFrame) -> int:
    total = 0
    for _, item_df in cleaned_data.groupby("item"):
        values = item_df["units_sold"].astype(float)
        positive = values[values > 0]
        if len(positive) < 6:
            continue
        median = float(np.median(positive))
        if median <= 0:
            continue
        total += int((values > median * 3).sum())
    return total

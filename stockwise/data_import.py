from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from .models import ColumnMapping, MeasureContext


CANONICAL_FIELDS = (
    "date",
    "item",
    "units_sold",
    "sales_value",
    "current_stock",
    "unit_cost",
    "unit_price",
    "category",
    "supplier",
    "store",
)

FIELD_LABELS = {
    "date": "Sale date",
    "item": "Product or SKU",
    "units_sold": "Units sold",
    "sales_value": "Sales value / revenue",
    "current_stock": "Current stock",
    "unit_cost": "Unit cost",
    "unit_price": "Unit price",
    "category": "Category",
    "supplier": "Supplier",
    "store": "Store / location",
}

FIELD_HELP = {
    "date": "Required. The date of the sale or period.",
    "item": "Required. The product, SKU, department, or item name.",
    "units_sold": "Preferred for stock ordering. Use this when the column is a physical quantity.",
    "sales_value": "Use this when the column is money value, revenue, or total sales amount.",
    "current_stock": "Optional. Latest stock on hand for each product.",
    "unit_cost": "Optional. Purchase cost per unit.",
    "unit_price": "Optional. Selling price per unit.",
    "category": "Optional. Product category for grouped insights.",
    "supplier": "Optional. Supplier name for future supplier-aware ordering.",
    "store": "Optional. Store or branch identifier.",
}

ALIASES: dict[str, tuple[str, ...]] = {
    "date": (
        "date",
        "day",
        "sale_date",
        "sales_date",
        "transaction_date",
        "week",
        "month",
        "period",
    ),
    "item": (
        "item",
        "product",
        "products",
        "product_name",
        "sku",
        "stock_item",
        "description",
        "dept",
        "department",
    ),
    "units_sold": (
        "units_sold",
        "units",
        "unit_sales",
        "quantity",
        "qty",
        "qty_sold",
        "sold_qty",
        "items_sold",
        "count",
    ),
    "sales_value": (
        "sales_value",
        "revenue",
        "sales_revenue",
        "total_sales",
        "gross_sales",
        "net_sales",
        "sales_amount",
        "amount",
        "weekly_sales",
        "sales",
        "turnover",
    ),
    "current_stock": (
        "current_stock",
        "stock",
        "stock_on_hand",
        "inventory",
        "on_hand",
        "quantity_on_hand",
    ),
    "unit_cost": ("unit_cost", "cost", "buy_price", "purchase_price", "wholesale_price"),
    "unit_price": ("unit_price", "price", "sell_price", "selling_price", "retail_price"),
    "category": ("category", "product_category", "group", "class"),
    "supplier": ("supplier", "vendor", "vendor_name"),
    "store": ("store", "branch", "location", "shop", "site"),
}


def normalised_column_key(column: object) -> str:
    return str(column).strip().lower().replace(" ", "_").replace("-", "_")


def normalised_column_lookup(df: pd.DataFrame) -> dict[str, str]:
    return {normalised_column_key(column): str(column) for column in df.columns}


def available_column_options(df: pd.DataFrame) -> list[str]:
    return ["Not in file"] + [str(column) for column in df.columns]


def parse_date_column_name(column: object) -> pd.Timestamp | None:
    parsed = pd.to_datetime(str(column), errors="coerce")
    if pd.isna(parsed):
        return None
    return pd.Timestamp(parsed).normalize()


def wide_stock_date_columns(df: pd.DataFrame) -> list[str]:
    dated: list[tuple[pd.Timestamp, str]] = []
    for column in df.columns:
        parsed = parse_date_column_name(column)
        if parsed is not None:
            dated.append((parsed, str(column)))
    return [column for _, column in sorted(dated, key=lambda item: item[0])]


def wide_stock_item_column(df: pd.DataFrame) -> str | None:
    date_columns = set(wide_stock_date_columns(df))
    candidates = [str(column) for column in df.columns if str(column) not in date_columns]
    if not candidates:
        return None

    preferred_aliases = set(ALIASES["item"])
    for candidate in candidates:
        if normalised_column_key(candidate) in preferred_aliases:
            return candidate
    return candidates[0]


def is_wide_stock_table(df: pd.DataFrame) -> bool:
    date_columns = wide_stock_date_columns(df)
    item_column = wide_stock_item_column(df)
    if item_column is None or len(date_columns) < 3:
        return False

    numeric_cells = df[date_columns].apply(pd.to_numeric, errors="coerce")
    usable_ratio = float(numeric_cells.notna().sum().sum()) / max(1, numeric_cells.size)
    return usable_ratio >= 0.6


def convert_wide_stock_table_to_sales(
    df: pd.DataFrame,
    item_column: str | None = None,
) -> tuple[pd.DataFrame, str]:
    date_columns = wide_stock_date_columns(df)
    if len(date_columns) < 2:
        return df.copy(), "No conversion was applied because fewer than two date columns were found."

    item_column = item_column or wide_stock_item_column(df)
    if item_column is None:
        return df.copy(), "No conversion was applied because no product column was found."

    date_pairs = [(column, parse_date_column_name(column)) for column in date_columns]
    date_pairs = [(column, date) for column, date in date_pairs if date is not None]
    rows: list[dict[str, object]] = []
    restock_events = 0

    for _, source_row in df.iterrows():
        item = str(source_row[item_column]).strip()
        if not item:
            continue
        previous_stock: float | None = None
        latest_valid_index: int | None = None
        stock_values: list[float | None] = []

        for column, _ in date_pairs:
            value = pd.to_numeric(pd.Series([source_row[column]]), errors="coerce").iloc[0]
            stock_values.append(None if pd.isna(value) else float(value))
        for index, value in enumerate(stock_values):
            if value is not None:
                latest_valid_index = index

        for index, ((_, date), current_stock) in enumerate(zip(date_pairs, stock_values, strict=True)):
            if current_stock is None:
                continue
            units_sold = 0.0
            if previous_stock is not None:
                change = previous_stock - current_stock
                if change > 0:
                    units_sold = change
                elif change < 0:
                    restock_events += 1
            rows.append(
                {
                    "date": date,
                    "item": item,
                    "units_sold": round(units_sold, 2),
                    "sales_value": np.nan,
                    "current_stock": current_stock if index == latest_valid_index else np.nan,
                    "unit_cost": np.nan,
                    "unit_price": np.nan,
                    "category": "",
                    "supplier": "",
                    "store": "",
                }
            )
            previous_stock = current_stock

    converted = pd.DataFrame(rows)
    note = (
        "Converted a wide stock-level table into time-series sales rows. "
        "Stock decreases were treated as estimated units sold; stock increases were treated as restock events. "
        f"Detected {restock_events:,} restock events."
    )
    return converted, note


def suggest_column_mapping(df: pd.DataFrame) -> ColumnMapping:
    lookup = normalised_column_lookup(df)
    suggestions: dict[str, str | None] = {}
    used: set[str] = set()

    for field in CANONICAL_FIELDS:
        suggestions[field] = None
        for alias in ALIASES[field]:
            column = lookup.get(alias)
            if column and column not in used:
                suggestions[field] = column
                used.add(column)
                break

    return ColumnMapping(**suggestions)


def mapping_from_dict(values: dict[str, str | None]) -> ColumnMapping:
    cleaned = {
        field: None if values.get(field) in (None, "", "Not in file") else values.get(field)
        for field in CANONICAL_FIELDS
    }
    return ColumnMapping(**cleaned)


def mapping_to_dict(mapping: ColumnMapping) -> dict[str, str | None]:
    return asdict(mapping)


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _empty_sales_frame() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            "date",
            "item",
            "units_sold",
            "sales_value",
            "current_stock",
            "unit_cost",
            "unit_price",
            "category",
            "supplier",
            "store",
        ]
    )


def clean_sales_data(
    df: pd.DataFrame,
    mapping: ColumnMapping,
    revenue_strategy: str = "Forecast revenue only",
) -> tuple[pd.DataFrame | None, MeasureContext, list[str]]:
    errors: list[str] = []
    if mapping.date is None:
        errors.append("Choose the column that contains sale dates.")
    if mapping.item is None:
        errors.append("Choose the column that contains product or SKU names.")
    if mapping.units_sold is None and mapping.sales_value is None:
        errors.append("Choose either a units-sold column or a sales-value column.")

    default_measure = MeasureContext(
        measure_type="units",
        measure_label="units",
        chart_label="Units",
        can_reorder_units=True,
        summary="Physical unit sales are available.",
    )
    if errors:
        return None, default_measure, errors

    assert mapping.date is not None
    assert mapping.item is not None
    source = df.copy()
    cleaned = _empty_sales_frame()
    cleaned["date"] = pd.to_datetime(source[mapping.date], errors="coerce")
    cleaned["item"] = source[mapping.item].astype(str).str.strip()

    sales_value: pd.Series | None = None
    if mapping.sales_value is not None:
        sales_value = _numeric(source[mapping.sales_value])
        cleaned["sales_value"] = sales_value
    else:
        cleaned["sales_value"] = np.nan

    if mapping.units_sold is not None:
        cleaned["units_sold"] = _numeric(source[mapping.units_sold])
        measure = MeasureContext(
            measure_type="units",
            measure_label="units",
            chart_label="Units",
            can_reorder_units=True,
            summary="The forecast uses physical unit sales, so reorder quantities can be calculated when stock counts are present.",
        )
    elif (
        mapping.sales_value is not None
        and mapping.unit_price is not None
        and revenue_strategy == "Estimate units from price"
    ):
        unit_price = _numeric(source[mapping.unit_price]).replace(0, np.nan)
        cleaned["units_sold"] = (sales_value / unit_price).round() if sales_value is not None else np.nan
        measure = MeasureContext(
            measure_type="estimated_units_from_revenue",
            measure_label="estimated units",
            chart_label="Estimated units",
            can_reorder_units=True,
            summary="The file contains sales value. Units are estimated from sales value divided by unit price, so recommendations should be treated as approximate.",
        )
    else:
        cleaned["units_sold"] = sales_value if sales_value is not None else np.nan
        measure = MeasureContext(
            measure_type="sales_value",
            measure_label="sales value",
            chart_label="Sales value",
            can_reorder_units=False,
            summary="The file contains sales value rather than physical unit counts. The app can forecast demand value, but it will not calculate exact stock-up units.",
        )

    for canonical, source_column in (
        ("current_stock", mapping.current_stock),
        ("unit_cost", mapping.unit_cost),
        ("unit_price", mapping.unit_price),
    ):
        if source_column is None:
            cleaned[canonical] = np.nan
        else:
            cleaned[canonical] = _numeric(source[source_column])
            cleaned.loc[cleaned[canonical] < 0, canonical] = np.nan

    for canonical, source_column in (
        ("category", mapping.category),
        ("supplier", mapping.supplier),
        ("store", mapping.store),
    ):
        cleaned[canonical] = (
            source[source_column].astype(str).str.strip()
            if source_column is not None
            else ""
        )

    before_rows = len(cleaned)
    cleaned = cleaned.dropna(subset=["date", "item", "units_sold"])
    cleaned = cleaned[cleaned["item"] != ""]
    cleaned = cleaned[cleaned["units_sold"] >= 0]
    if mapping.sales_value is not None:
        cleaned = cleaned[(cleaned["sales_value"].isna()) | (cleaned["sales_value"] >= 0)]

    dropped = before_rows - len(cleaned)
    if dropped:
        errors.append(
            f"{dropped:,} rows were removed because dates, product names, or sales values were missing or invalid."
        )

    if cleaned.empty:
        return None, measure, ["No usable rows found after cleaning the data."]

    cleaned = cleaned.sort_values(["item", "date"]).reset_index(drop=True)
    return cleaned, measure, errors


def median_item_date_gap_days(df: pd.DataFrame) -> float | None:
    gaps: list[float] = []
    if "item" not in df.columns or "date" not in df.columns:
        return None

    for _, item_df in df.groupby("item"):
        unique_dates = item_df["date"].drop_duplicates().sort_values()
        if len(unique_dates) < 3:
            continue
        gaps.extend(unique_dates.diff().dt.days.dropna().tolist())

    if not gaps:
        return None
    return float(np.median(gaps))


def frequency_guess(df: pd.DataFrame) -> str:
    median_gap = median_item_date_gap_days(df)
    if median_gap is None:
        return "Unknown"
    if median_gap <= 2:
        return "Daily"
    if median_gap <= 10:
        return "Weekly"
    if median_gap <= 40:
        return "Monthly"
    return "Sparse"


def is_demo_weekly_revenue_data(df: pd.DataFrame) -> bool:
    lookup = normalised_column_lookup(df)
    return {"date", "weekly_sales", "dept"}.issubset(lookup)


def demo_years(df: pd.DataFrame) -> list[int]:
    lookup = normalised_column_lookup(df)
    date_column = lookup.get("date")
    if date_column is None:
        return []
    dates = pd.to_datetime(df[date_column], errors="coerce").dropna()
    return sorted(dates.dt.year.unique().tolist())


def demo_stores(df: pd.DataFrame) -> list[int]:
    lookup = normalised_column_lookup(df)
    store_column = lookup.get("store")
    if store_column is None:
        return []
    stores = pd.to_numeric(df[store_column], errors="coerce").dropna().astype(int)
    return sorted(stores.unique().tolist())


def filter_demo_dataset(
    df: pd.DataFrame,
    year: int,
    store: int | None,
    top_department_count: int,
) -> pd.DataFrame:
    lookup = normalised_column_lookup(df)
    date_column = lookup["date"]
    dept_column = lookup["dept"]
    sales_column = lookup["weekly_sales"]
    source = df.copy()
    source[date_column] = pd.to_datetime(source[date_column], errors="coerce")
    source[sales_column] = pd.to_numeric(source[sales_column], errors="coerce")
    source = source.dropna(subset=[date_column, dept_column, sales_column])
    source = source[source[date_column].dt.year == year]
    if store is not None and "store" in lookup:
        source[lookup["store"]] = pd.to_numeric(source[lookup["store"]], errors="coerce")
        source = source[source[lookup["store"]] == store]
    if source.empty:
        return source
    top_departments = (
        source.groupby(dept_column)[sales_column]
        .sum()
        .sort_values(ascending=False)
        .head(top_department_count)
        .index
    )
    return source[source[dept_column].isin(top_departments)].reset_index(drop=True)


def subset_years(df: pd.DataFrame, date_column: str, years: Iterable[int]) -> pd.DataFrame:
    selected = set(years)
    dates = pd.to_datetime(df[date_column], errors="coerce")
    return df[dates.dt.year.isin(selected)].copy()


def read_csv(path: Path | str | object) -> pd.DataFrame:
    return pd.read_csv(path)

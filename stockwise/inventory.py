from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .aggregation import latest_stock_by_item, median_or_zero
from .forecasting import forecast_item
from .models import ForecastSettings


def forecast_inventory(
    period_sales: pd.DataFrame,
    source_data: pd.DataFrame,
    settings: ForecastSettings,
    method_mode: str = "Auto",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    stock = latest_stock_by_item(source_data)
    rows: list[dict[str, object]] = []
    forecast_rows: list[dict[str, object]] = []

    for item, item_df in period_sales.groupby("item"):
        item_df = item_df.sort_values("period")
        result = forecast_item(item, item_df, settings, method_mode)
        forecast_total = float(np.sum(result.forecast))
        low_total = float(np.sum(result.low))
        high_total = float(np.sum(result.high))
        avg_period_forecast = forecast_total / max(1, len(result.forecast))
        lead_time_periods = settings.lead_time_days / settings.period_days
        lead_time_demand = avg_period_forecast * lead_time_periods
        recent_std = float(
            np.std(item_df["units_sold"].to_numpy(dtype=float)[-min(settings.moving_average_window, len(item_df)) :])
        )
        safety_units = max(
            forecast_total * settings.safety_stock_percent,
            recent_std * math.sqrt(max(1, settings.horizon + lead_time_periods)),
        )
        has_stock = item in stock.index and pd.notna(stock.loc[item])
        current_stock = float(stock.loc[item]) if has_stock else np.nan
        median_price = median_or_zero(item_df["unit_price"])
        median_cost = median_or_zero(item_df["unit_cost"])
        margin = max(0.0, median_price - median_cost)
        projected_revenue = forecast_total * median_price
        projected_gross_profit = forecast_total * margin

        can_order = settings.can_reorder_units and has_stock
        ideal_order = np.nan
        pack_adjusted_order = np.nan
        if can_order:
            raw_need = (
                forecast_total
                + lead_time_demand
                + safety_units
                - current_stock
                - settings.stock_on_order_default
            )
            ideal_order = max(0, math.ceil(raw_need))
            pack_adjusted_order = round_to_pack(ideal_order, settings.pack_size)

        if not settings.can_reorder_units:
            status = "Forecast only"
        elif not has_stock:
            status = "Stock unknown"
        elif pack_adjusted_order > 0 and current_stock < forecast_total * 0.5:
            status = "Urgent stock-up"
        elif pack_adjusted_order > 0:
            status = "Order soon"
        elif current_stock > forecast_total + lead_time_demand + (2 * safety_units):
            status = "Possible overstock"
        else:
            status = "Looks covered"

        rows.append(
            {
                "item": item,
                "category": first_value(item_df, "category"),
                "supplier": first_value(item_df, "supplier"),
                "current_stock": round(current_stock) if has_stock else np.nan,
                "forecast_low": round(low_total),
                "forecast_units": round(forecast_total),
                "forecast_high": round(high_total),
                "lead_time_demand": round(lead_time_demand),
                "safety_stock": round(safety_units),
                "ideal_order": ideal_order,
                "recommended_order": pack_adjusted_order,
                "stock_status": status,
                "forecast_method": result.method,
                "forecast_confidence": result.confidence,
                "backtest_mae": round(result.backtest_mae, 2) if result.backtest_mae is not None else np.nan,
                "trend_units_per_period": round(result.trend_units_per_period, 2),
                "sales_growth_percent": round(result.sales_growth * 100, 1),
                "external_growth_percent": round(settings.external_growth_adjustment * 100, 1),
                "growth_adjustment_percent": round(result.total_growth * 100, 1),
                "projected_revenue": round(projected_revenue, 2),
                "projected_gross_profit": round(projected_gross_profit, 2),
                "unit_cost": round(median_cost, 2),
                "unit_price": round(median_price, 2),
                "budget_note": "",
            }
        )

        for period, low, forecast, high in zip(
            result.future_periods,
            result.low,
            result.forecast,
            result.high,
            strict=True,
        ):
            forecast_rows.append(
                {
                    "item": item,
                    "period": period,
                    "forecast_low": round(float(low), 2),
                    "forecast_units": round(float(forecast), 2),
                    "forecast_high": round(float(high), 2),
                    "forecast_method": result.method,
                    "forecast_confidence": result.confidence,
                }
            )

    recommendations = pd.DataFrame(rows)
    if recommendations.empty:
        return recommendations, pd.DataFrame(forecast_rows)
    recommendations = apply_budget_limit(recommendations, settings)
    recommendations = recommendations.sort_values(
        ["recommended_order", "forecast_units"],
        ascending=[False, False],
        na_position="last",
    )
    return recommendations, pd.DataFrame(forecast_rows)


def round_to_pack(quantity: float, pack_size: int) -> int:
    if pd.isna(quantity) or quantity <= 0:
        return 0
    pack = max(1, int(pack_size))
    return int(math.ceil(quantity / pack) * pack)


def first_value(df: pd.DataFrame, column: str) -> str:
    if column not in df.columns:
        return ""
    values = df[column].dropna().astype(str)
    values = values[values.str.strip() != ""]
    return "" if values.empty else str(values.iloc[0])


def apply_budget_limit(recommendations: pd.DataFrame, settings: ForecastSettings) -> pd.DataFrame:
    budget = settings.budget_limit
    if budget is None or budget <= 0 or not settings.can_reorder_units:
        return recommendations

    adjusted = recommendations.copy()
    adjusted["pre_budget_order"] = adjusted["recommended_order"]
    adjusted["recommended_order"] = adjusted["recommended_order"].fillna(np.nan)
    remaining = float(budget)
    priority = {
        "Urgent stock-up": 0,
        "Order soon": 1,
        "Looks covered": 2,
        "Possible overstock": 3,
        "Stock unknown": 4,
        "Forecast only": 5,
    }
    order = adjusted.assign(
        _priority=adjusted["stock_status"].map(priority).fillna(9),
        _profit=adjusted["projected_gross_profit"].fillna(0),
    ).sort_values(["_priority", "_profit", "forecast_units"], ascending=[True, False, False])

    for idx, row in order.iterrows():
        requested = row["pre_budget_order"]
        unit_cost = row["unit_cost"]
        if pd.isna(requested) or requested <= 0:
            continue
        if pd.isna(unit_cost) or unit_cost <= 0:
            adjusted.at[idx, "budget_note"] = "Budget not applied because unit cost is missing."
            continue
        affordable = math.floor(remaining / float(unit_cost))
        if affordable <= 0:
            adjusted.at[idx, "recommended_order"] = 0
            adjusted.at[idx, "budget_note"] = "Skipped because the budget is already allocated."
            continue
        recommended = min(int(requested), affordable)
        if settings.pack_size > 1:
            recommended = (recommended // settings.pack_size) * settings.pack_size
        adjusted.at[idx, "recommended_order"] = recommended
        remaining -= recommended * float(unit_cost)
        if recommended < requested:
            adjusted.at[idx, "budget_note"] = (
                f"Reduced from {int(requested):,} because the order budget is limited."
            )

    adjusted["budget_remaining"] = round(max(0.0, remaining), 2)
    return adjusted

from __future__ import annotations

import pandas as pd

from .models import ForecastSettings


def item_velocity_table(
    period_sales: pd.DataFrame,
    recommendations: pd.DataFrame,
    settings: ForecastSettings,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    window = max(2, min(settings.moving_average_window, 6))
    for item, item_df in period_sales.groupby("item"):
        item_df = item_df.sort_values("period")
        values = item_df["units_sold"].astype(float)
        recent = values.tail(window)
        previous = values.iloc[max(0, len(values) - (2 * window)) : max(0, len(values) - window)]
        recent_avg = float(recent.mean()) if len(recent) else 0.0
        previous_avg = float(previous.mean()) if len(previous) else 0.0
        change_percent = ((recent_avg - previous_avg) / previous_avg * 100) if previous_avg > 0 else 0.0
        rec_row = recommendations[recommendations["item"] == item]
        if rec_row.empty:
            forecast_units = 0
            recommended_order = 0
            stock_status = "Unknown"
            confidence = "Low"
            current_stock = None
        else:
            row = rec_row.iloc[0]
            forecast_units = row.get("forecast_units", 0)
            recommended_order = row.get("recommended_order", 0)
            stock_status = row.get("stock_status", "Unknown")
            confidence = row.get("forecast_confidence", "Low")
            current_stock = row.get("current_stock")
        rows.append(
            {
                "item": item,
                "recent_average": round(recent_avg, 2),
                "previous_average": round(previous_avg, 2),
                "change_percent": round(change_percent, 1),
                "total_history": round(float(values.sum()), 2),
                "forecast_units": forecast_units,
                "recommended_order": recommended_order,
                "stock_status": stock_status,
                "forecast_confidence": confidence,
                "current_stock": current_stock,
            }
        )
    return pd.DataFrame(rows)


def fast_movers(velocity: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    if velocity.empty:
        return velocity
    ranked = velocity.copy()
    ranked["_score"] = ranked["recent_average"].fillna(0) * 2 + ranked["forecast_units"].fillna(0) * 0.1
    ranked = ranked.sort_values(["_score", "change_percent"], ascending=[False, False])
    return ranked.drop(columns=["_score"]).head(limit)


def dead_stock(velocity: pd.DataFrame, limit: int = 5) -> pd.DataFrame:
    if velocity.empty:
        return velocity
    ranked = velocity.copy()
    median_recent = float(ranked["recent_average"].median()) if not ranked.empty else 0.0
    low_recent = ranked["recent_average"] <= max(0.5, median_recent * 0.35)
    overstock = ranked["stock_status"].isin(["Possible overstock", "Looks covered"])
    no_order = ranked["recommended_order"].fillna(0) <= 0
    candidates = ranked[low_recent & no_order]
    if candidates.empty:
        candidates = ranked[overstock | no_order]
    candidates = candidates.sort_values(["recent_average", "forecast_units"], ascending=[True, True])
    return candidates.head(limit)


def inventory_pulse_markdown(
    recommendations: pd.DataFrame,
    period_sales: pd.DataFrame,
    settings: ForecastSettings,
) -> str:
    if recommendations.empty or period_sales.empty:
        return "### Inventory pulse\nRun the analysis to see fast movers, slow stock, and stock-up priorities."

    velocity = item_velocity_table(period_sales, recommendations, settings)
    fast = fast_movers(velocity, 3)
    slow = dead_stock(velocity, 3)
    urgent = recommendations[recommendations["stock_status"] == "Urgent stock-up"].head(3)
    order_soon = recommendations[recommendations["stock_status"] == "Order soon"].head(3)

    lines = ["### Inventory pulse"]
    if not fast.empty:
        fast_text = ", ".join(
            f"{row.item} ({row.recent_average:g} per {period_label(settings)})"
            for row in fast.itertuples()
        )
        lines.append(f"**Fast movers:** {fast_text}. Keep these visible and check stock before the next order.")
    if not slow.empty:
        slow_text = ", ".join(
            f"{row.item} ({row.recent_average:g} per {period_label(settings)})"
            for row in slow.itertuples()
        )
        lines.append(f"**Slow or dead stock:** {slow_text}. Avoid tying up cash here unless you know demand is about to change.")
    if not urgent.empty:
        urgent_text = ", ".join(f"{row.item}" for row in urgent.itertuples())
        lines.append(f"**Stock-out watch:** {urgent_text}. These need attention first.")
    elif not order_soon.empty:
        order_text = ", ".join(f"{row.item}" for row in order_soon.itertuples())
        lines.append(f"**Order soon:** {order_text}. These are routine replenishment items rather than emergencies.")
    lines.append("Use this as a practical shop-floor summary; the forecast table has the exact numbers.")
    return "\n\n".join(lines)


def period_label(settings: ForecastSettings) -> str:
    return "week" if settings.frequency_label == "Weekly" else "month"

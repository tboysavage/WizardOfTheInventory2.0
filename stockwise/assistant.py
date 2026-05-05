from __future__ import annotations

import json

import pandas as pd

from .insights import dead_stock, fast_movers, item_velocity_table
from .models import ForecastSettings


def answer_inventory_question(
    question: str,
    recommendations: pd.DataFrame,
    period_sales: pd.DataFrame,
    settings: ForecastSettings,
) -> str:
    cleaned_question = question.strip()
    if not cleaned_question:
        return "Ask about stock-up priorities, fast movers, slow stock, overstock, confidence, or a specific product."

    lowered = cleaned_question.lower()
    item_match = find_item_in_question(lowered, recommendations["item"].tolist())
    if item_match:
        return answer_item_question(item_match, recommendations, settings)

    velocity = item_velocity_table(period_sales, recommendations, settings)
    if any(word in lowered for word in ("fast", "hot", "selling", "popular", "moving")):
        return list_rows(
            "Fast movers",
            fast_movers(velocity, 5),
            "These are the products with the strongest recent movement and forecast demand.",
        )
    if any(word in lowered for word in ("dead", "slow", "stale", "not selling", "least")):
        return list_rows(
            "Slow or dead stock",
            dead_stock(velocity, 5),
            "These products are moving slowly or do not currently need more stock.",
        )
    if any(word in lowered for word in ("order", "restock", "stock up", "buy", "purchase")):
        to_order = recommendations[recommendations["recommended_order"].fillna(0) > 0].head(5)
        if to_order.empty:
            return "No immediate stock-up order is calculated from the current data. Check missing stock counts if recommendations are blocked."
        lines = ["Order priorities:"]
        for row in to_order.itertuples():
            lines.append(f"- {row.item}: order {int(row.recommended_order):,} units ({row.stock_status}).")
        return "\n".join(lines)
    if any(word in lowered for word in ("overstock", "too much", "excess")):
        overstock = recommendations[recommendations["stock_status"] == "Possible overstock"].head(5)
        if overstock.empty:
            return "No clear overstock risk is flagged right now. Use the slow-stock list to find items that may still deserve caution."
        lines = ["Possible overstock:"]
        for row in overstock.itertuples():
            lines.append(f"- {row.item}: current stock is above the forecast need.")
        return "\n".join(lines)
    if any(word in lowered for word in ("confidence", "reliable", "risk", "uncertain")):
        low = recommendations[recommendations["forecast_confidence"] == "Low"].head(5)
        if low.empty:
            return "No low-confidence products are flagged. The forecast still depends on the quality of your sales and stock data."
        lines = ["Lower-confidence forecasts:"]
        for row in low.itertuples():
            lines.append(f"- {row.item}: treat the forecast range as more important than the exact number.")
        return "\n".join(lines)

    return (
        "I can answer questions like: 'What should I order?', 'What is selling fastest?', "
        "'What is dead stock?', 'Is Bread covered?', or 'Which forecasts are risky?'"
    )


def find_item_in_question(question: str, items: list[str]) -> str | None:
    for item in sorted(items, key=len, reverse=True):
        if item.lower() in question:
            return item
    return None


def answer_item_question(item: str, recommendations: pd.DataFrame, settings: ForecastSettings) -> str:
    row = recommendations[recommendations["item"] == item].iloc[0]
    forecast = int(row.forecast_units)
    low = int(row.forecast_low)
    high = int(row.forecast_high)
    base = (
        f"{item}: expected demand is {forecast:,} {settings.measure_label}, with a cautious range of "
        f"{low:,} to {high:,}. Status: {row.stock_status}. Confidence: {row.forecast_confidence}."
    )
    if pd.isna(row.recommended_order):
        return base + " Reorder units are not calculated because stock or unit data is missing."
    return base + f" Recommended order: {int(row.recommended_order):,} units."


def list_rows(title: str, rows: pd.DataFrame, intro: str) -> str:
    if rows.empty:
        return f"{title}: no matching products were found in this run."
    lines = [f"{title}: {intro}"]
    for row in rows.itertuples():
        lines.append(
            f"- {row.item}: recent average {row.recent_average:g}, forecast {int(row.forecast_units):,}, status {row.stock_status}."
        )
    return "\n".join(lines)


def ask_stockwise_prompt(
    question: str,
    recommendations: pd.DataFrame,
    period_sales: pd.DataFrame,
    settings: ForecastSettings,
) -> str:
    velocity = item_velocity_table(period_sales, recommendations, settings)
    facts = {
        "question": question,
        "forecast_period": settings.frequency_label,
        "horizon": settings.horizon,
        "measure_label": settings.measure_label,
        "top_recommendations": recommendations.head(12).to_dict(orient="records"),
        "fast_movers": fast_movers(velocity, 5).to_dict(orient="records"),
        "slow_or_dead_stock": dead_stock(velocity, 5).to_dict(orient="records"),
    }
    return f"""
You are Wizard of The Inventory, a plain-English inventory assistant for a small shop owner.
Answer the user's question using only the structured facts below.

Rules:
- Do not invent figures, causes, products, or live market facts.
- If the data does not support an exact answer, say what is missing.
- Keep the answer short and practical.
- Use friendly but professional wording.

Structured facts:
{json.dumps(facts, indent=2, default=str)}
"""

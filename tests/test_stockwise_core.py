from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stockwise.aggregation import build_period_sales
from stockwise.assistant import answer_inventory_question
from stockwise.data_import import (
    clean_sales_data,
    convert_wide_stock_table_to_sales,
    is_wide_stock_table,
    mapping_from_dict,
    suggest_column_mapping,
)
from stockwise.data_quality import build_data_quality_report
from stockwise.forecasting import forecast_item
from stockwise.gemini_client import parse_column_mapping_response, parse_context_growth_response
from stockwise.inventory import forecast_inventory
from stockwise.models import ForecastSettings
from stockwise.nlg import generate_deterministic_report


def test_sample_sales_end_to_end() -> None:
    raw = pd.read_csv("sample_sales.csv")
    mapping = suggest_column_mapping(raw)
    cleaned, measure, errors = clean_sales_data(raw, mapping)

    assert cleaned is not None
    assert not errors
    assert measure.can_reorder_units
    assert cleaned["date"].min() == pd.Timestamp("2025-01-01")
    assert cleaned["date"].max() == pd.Timestamp("2025-12-31")

    settings = ForecastSettings(
        frequency_label="Monthly",
        date_frequency="MS",
        horizon=3,
        moving_average_window=3,
        safety_stock_percent=0.15,
        measure_type=measure.measure_type,
        measure_label=measure.measure_label,
        chart_label=measure.chart_label,
        can_reorder_units=measure.can_reorder_units,
    )
    period_sales = build_period_sales(cleaned, settings)
    recommendations, forecast_detail = forecast_inventory(period_sales, cleaned, settings)
    quality = build_data_quality_report(cleaned, cleaned, mapping, measure)
    report = generate_deterministic_report(recommendations, settings, quality)

    assert period_sales["period"].nunique() == 12
    assert len(recommendations) == cleaned["item"].nunique()
    assert {"forecast_low", "forecast_high", "forecast_method", "forecast_confidence"}.issubset(
        recommendations.columns
    )
    assert len(forecast_detail) == cleaned["item"].nunique() * settings.horizon
    assert "Stock-up summary" in report


def test_weekly_input_is_not_dropped_as_incomplete_daily_rows() -> None:
    raw = pd.read_csv("walmart_stockwise_demo.csv")
    mapping = suggest_column_mapping(raw)
    cleaned, measure, errors = clean_sales_data(raw, mapping)
    assert cleaned is not None
    assert not errors

    settings = ForecastSettings(
        frequency_label="Weekly",
        date_frequency="W-MON",
        horizon=4,
        moving_average_window=4,
        safety_stock_percent=0.15,
        measure_type=measure.measure_type,
        measure_label=measure.measure_label,
        chart_label=measure.chart_label,
        can_reorder_units=measure.can_reorder_units,
    )
    period_sales = build_period_sales(cleaned, settings)

    assert len(period_sales) == len(cleaned)
    assert period_sales["period"].nunique() >= 50


def test_revenue_only_data_blocks_reorder_quantities() -> None:
    raw = pd.DataFrame(
        {
            "Sale Date": ["2025-01-01", "2025-01-08", "2025-01-15", "2025-01-22"],
            "Product": ["Tea", "Tea", "Tea", "Tea"],
            "Revenue": [100.0, 120.0, 115.0, 130.0],
            "Stock": [20, 20, 20, 20],
        }
    )
    mapping = mapping_from_dict(
        {
            "date": "Sale Date",
            "item": "Product",
            "sales_value": "Revenue",
            "current_stock": "Stock",
        }
    )
    cleaned, measure, errors = clean_sales_data(raw, mapping)
    assert cleaned is not None
    assert not errors
    assert not measure.can_reorder_units

    settings = ForecastSettings(
        frequency_label="Weekly",
        date_frequency="W-MON",
        horizon=2,
        moving_average_window=2,
        safety_stock_percent=0.15,
        measure_type=measure.measure_type,
        measure_label=measure.measure_label,
        chart_label=measure.chart_label,
        can_reorder_units=measure.can_reorder_units,
    )
    period_sales = build_period_sales(cleaned, settings)
    recommendations, _ = forecast_inventory(period_sales, cleaned, settings)

    assert recommendations["recommended_order"].isna().all()
    assert set(recommendations["stock_status"]) == {"Forecast only"}


def test_wide_stock_table_converts_stock_depletion_to_sales() -> None:
    raw = pd.DataFrame(
        {
            "Item": ["Milk", "Eggs"],
            "2026-05-01": [100, 50],
            "2026-05-02": [90, 40],
            "2026-05-03": [120, 25],
            "2026-05-04": [110, 20],
        }
    )

    assert is_wide_stock_table(raw)
    converted, note = convert_wide_stock_table_to_sales(raw)

    milk = converted[converted["item"] == "Milk"].sort_values("date")
    eggs = converted[converted["item"] == "Eggs"].sort_values("date")
    assert "restock events" in note
    assert milk["units_sold"].tolist() == [0, 10, 0, 10]
    assert eggs["units_sold"].tolist() == [0, 10, 15, 5]
    assert milk["current_stock"].dropna().iloc[-1] == 110


def test_inventory_assistant_answers_fast_mover_question() -> None:
    raw = pd.read_csv("sample_sales.csv")
    mapping = suggest_column_mapping(raw)
    cleaned, measure, _ = clean_sales_data(raw, mapping)
    assert cleaned is not None
    settings = ForecastSettings(
        frequency_label="Monthly",
        date_frequency="MS",
        horizon=3,
        moving_average_window=3,
        safety_stock_percent=0.15,
        measure_type=measure.measure_type,
        measure_label=measure.measure_label,
        chart_label=measure.chart_label,
        can_reorder_units=measure.can_reorder_units,
    )
    period_sales = build_period_sales(cleaned, settings)
    recommendations, _ = forecast_inventory(period_sales, cleaned, settings)
    answer = answer_inventory_question("What is selling fastest?", recommendations, period_sales, settings)

    assert "Fast movers" in answer
    assert "-" in answer


def test_context_growth_allows_material_positive_and_negative_adjustments() -> None:
    positive, _ = parse_context_growth_response('{"adjustment_percent": 40, "confidence": "medium"}')
    negative, _ = parse_context_growth_response('{"adjustment_percent": -40, "confidence": "medium"}')

    assert positive == 0.25
    assert negative == -0.25


def test_gemini_column_mapping_parser_accepts_only_known_columns() -> None:
    response = """
    {
      "mapping": {
        "date": "Sale Date",
        "item": "Product",
        "units_sold": "Quantity",
        "sales_value": null,
        "current_stock": "Stock",
        "unit_cost": null,
        "unit_price": "Price",
        "category": null,
        "supplier": null,
        "store": null
      },
      "revenue_strategy": "Forecast revenue only",
      "confidence": "high",
      "rationale": ["Column names match the expected sales fields."]
    }
    """
    mapping, strategy, summary = parse_column_mapping_response(
        response,
        ["Sale Date", "Product", "Quantity", "Stock", "Price"],
    )

    assert mapping.date == "Sale Date"
    assert mapping.item == "Product"
    assert mapping.units_sold == "Quantity"
    assert strategy == "Forecast revenue only"
    assert "Gemini mapped" in summary[0]


def test_external_growth_materially_changes_forecast() -> None:
    item_df = pd.DataFrame(
        {
            "item": ["Tea"] * 12,
            "period": pd.date_range("2025-01-01", periods=12, freq="MS"),
            "units_sold": [100] * 12,
        }
    )
    settings = ForecastSettings(
        frequency_label="Monthly",
        date_frequency="MS",
        horizon=1,
        moving_average_window=3,
        safety_stock_percent=0.15,
        external_growth_adjustment=0.25,
    )

    result = forecast_item("Tea", item_df, settings, "Conservative")

    assert round(float(result.forecast[0])) == 125


if __name__ == "__main__":
    test_sample_sales_end_to_end()
    test_weekly_input_is_not_dropped_as_incomplete_daily_rows()
    test_revenue_only_data_blocks_reorder_quantities()
    test_wide_stock_table_converts_stock_depletion_to_sales()
    test_inventory_assistant_answers_fast_mover_question()
    test_context_growth_allows_material_positive_and_negative_adjustments()
    test_gemini_column_mapping_parser_accepts_only_known_columns()
    test_external_growth_materially_changes_forecast()

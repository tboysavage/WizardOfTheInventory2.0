from __future__ import annotations

import hashlib
import json
import os
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from .models import ColumnMapping, ForecastSettings

EXTERNAL_GROWTH_MIN_PERCENT = -25.0
EXTERNAL_GROWTH_MAX_PERCENT = 25.0


def clamp_external_growth_percent(value: float) -> float:
    return float(np.clip(value, EXTERNAL_GROWTH_MIN_PERCENT, EXTERNAL_GROWTH_MAX_PERCENT))


def parse_json_object(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in Gemini response.")
    return json.loads(text[start : end + 1])


def parse_context_growth_response(text: str) -> tuple[float, tuple[str, ...]]:
    data = parse_json_object(text)
    adjustment_percent = clamp_external_growth_percent(float(data.get("adjustment_percent", 0.0)))
    confidence = str(data.get("confidence", "medium")).strip().lower()
    rationale = data.get("rationale", [])
    assumptions = data.get("assumptions", [])
    if isinstance(rationale, str):
        rationale = [rationale]
    if isinstance(assumptions, str):
        assumptions = [assumptions]
    summary = [f"Gemini context adjustment: {adjustment_percent:+.1f}% ({confidence} confidence)"]
    summary.extend(str(item).strip() for item in rationale[:4] if str(item).strip())
    summary.extend(f"Assumption: {item}" for item in assumptions[:2] if str(item).strip())
    return adjustment_percent / 100, tuple(summary)


def dataframe_schema_sample(df: pd.DataFrame, sample_rows: int = 6) -> str:
    sample = df.head(sample_rows).where(pd.notna(df.head(sample_rows)), None)
    payload = {
        "columns": [str(column) for column in df.columns],
        "dtypes": {str(column): str(dtype) for column, dtype in df.dtypes.items()},
        "sample_rows": sample.to_dict(orient="records"),
    }
    return json.dumps(payload, indent=2, default=str)


def gemini_column_mapping_prompt(df: pd.DataFrame) -> str:
    return f"""
Map this retail sales CSV schema into the app's canonical inventory fields.

Important rules:
- Use only exact column names from the provided schema.
- Use null when a field is not present.
- date, item, and either units_sold or sales_value are required for forecasting.
- Prefer units_sold for physical quantities such as units, quantity, count, items sold, or stock sold.
- Use sales_value for money columns such as revenue, total sales, amount, weekly sales, or turnover.
- Do not map the same source column to more than one canonical field unless it is truly the only usable option.
- Return only valid JSON. No markdown.

Canonical fields:
- date
- item
- units_sold
- sales_value
- current_stock
- unit_cost
- unit_price
- category
- supplier
- store

Revenue strategy:
- "Forecast revenue only" when no reliable physical unit quantity is present.
- "Estimate units from price" only when sales_value and unit_price are both present and unit_price appears to be a per-unit selling price.

CSV schema and sample:
{dataframe_schema_sample(df)}

JSON schema:
{{
  "mapping": {{
    "date": "column name or null",
    "item": "column name or null",
    "units_sold": "column name or null",
    "sales_value": "column name or null",
    "current_stock": "column name or null",
    "unit_cost": "column name or null",
    "unit_price": "column name or null",
    "category": "column name or null",
    "supplier": "column name or null",
    "store": "column name or null"
  }},
  "revenue_strategy": "Forecast revenue only" | "Estimate units from price",
  "confidence": "low" | "medium" | "high",
  "rationale": ["short reason 1", "short reason 2"]
}}
"""


def parse_column_mapping_response(
    text: str,
    valid_columns: list[str],
) -> tuple[ColumnMapping, str, tuple[str, ...]]:
    data = parse_json_object(text)
    mapping_data = data.get("mapping", {})
    if not isinstance(mapping_data, dict):
        raise ValueError("Gemini response did not include a mapping object.")

    valid = {str(column) for column in valid_columns}
    cleaned: dict[str, str | None] = {}
    for field in ColumnMapping.__dataclass_fields__:
        value = mapping_data.get(field)
        if value in (None, "", "null", "None", "Not in file"):
            cleaned[field] = None
        elif str(value) in valid:
            cleaned[field] = str(value)
        else:
            raise ValueError(f"Gemini mapped {field} to an unknown column: {value}")

    strategy = str(data.get("revenue_strategy", "Forecast revenue only")).strip()
    if strategy not in {"Forecast revenue only", "Estimate units from price"}:
        strategy = "Forecast revenue only"
    if not cleaned.get("sales_value") or not cleaned.get("unit_price"):
        strategy = "Forecast revenue only"

    confidence = str(data.get("confidence", "medium")).strip().lower()
    rationale = data.get("rationale", [])
    if isinstance(rationale, str):
        rationale = [rationale]
    summary = [f"Gemini mapped the file columns ({confidence} confidence)."]
    summary.extend(str(item).strip() for item in rationale[:3] if str(item).strip())
    return ColumnMapping(**cleaned), strategy, tuple(summary)


def gemini_context_growth_prompt(
    location: str,
    shop_type: str,
    local_notes: str,
    items: list[str],
    settings: ForecastSettings,
) -> str:
    item_text = ", ".join(items[:20])
    return f"""
Estimate an external demand adjustment for a small retail inventory forecast.

Important limits:
- Do not claim to use live or current web data.
- Use general background knowledge, provided location/context, product mix, and common small-business risks.
- The adjustment represents factors outside the sales CSV, not the sales trend itself.
- Use a meaningful value when the context is commercially material; do not default to near zero without a reason.
- Normal background conditions should usually be between -6% and +6%.
- Clear local opportunities or pressures should usually be between -12% and +12%.
- Severe disruption or unusually strong opportunity can use -25% to +25%.
- The absolute maximum allowed range is {EXTERNAL_GROWTH_MIN_PERCENT}% to {EXTERNAL_GROWTH_MAX_PERCENT}%.
- Return only valid JSON. No markdown.

Shop context:
- Location: {location or "not provided"}
- Shop type: {shop_type}
- Forecast period type: {settings.frequency_label}
- Forecast horizon: {settings.horizon}
- Products: {item_text}
- Owner notes: {local_notes or "none"}

Consider:
economic conditions, competition, regulation, technology shifts, consumer trends, supply chain,
political/legal context, environmental or climate factors, labour market, and local community conditions.

JSON schema:
{{
  "adjustment_percent": number,
  "confidence": "low" | "medium" | "high",
  "rationale": ["short reason 1", "short reason 2", "short reason 3"],
  "assumptions": ["short assumption 1", "short assumption 2"]
}}
"""


def try_generate_with_gemini(
    prompt: str,
    api_key: str,
    model_name: str,
    temperature: float = 0.35,
) -> tuple[str | None, str | None]:
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return None, "The google-genai package is not installed. Run pip install -r requirements.txt."

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                system_instruction=(
                    "You produce concise operational inventory advice for non-technical retail owners."
                ),
            ),
        )
        return response.text, None
    except Exception as exc:
        return None, f"Gemini request failed: {exc}"


def get_streamlit_secret(name: str) -> str | None:
    try:
        value = st.secrets.get(name)
    except Exception:
        return None
    return str(value).strip() if value else None


def get_configured_gemini_key() -> tuple[str | None, str | None]:
    secret_key = get_streamlit_secret("GEMINI_API_KEY")
    if secret_key:
        return secret_key, "Streamlit secrets"
    environment_key = os.getenv("GEMINI_API_KEY", "").strip()
    if environment_key:
        return environment_key, "environment variable"
    return None, None


def context_growth_signature(
    location: str,
    shop_type: str,
    local_notes: str,
    items: list[str],
    settings: ForecastSettings,
    model_name: str,
) -> str:
    payload = {
        "location": location,
        "shop_type": shop_type,
        "local_notes": local_notes,
        "items": items,
        "frequency": settings.frequency_label,
        "horizon": settings.horizon,
        "model": model_name,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def gemini_report_signature(
    recommendations: pd.DataFrame,
    deterministic_report: str,
    settings: ForecastSettings,
    model_name: str,
) -> str:
    payload = {
        "recommendations": recommendations.to_dict(orient="records"),
        "report": deterministic_report,
        "settings": settings.__dict__,
        "model": model_name,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()

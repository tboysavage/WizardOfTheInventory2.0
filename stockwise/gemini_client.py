from __future__ import annotations

import hashlib
import json
import os
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from .models import ForecastSettings

EXTERNAL_GROWTH_MIN_PERCENT = -8.0
EXTERNAL_GROWTH_MAX_PERCENT = 8.0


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


def gemini_context_growth_prompt(
    location: str,
    shop_type: str,
    local_notes: str,
    items: list[str],
    settings: ForecastSettings,
) -> str:
    item_text = ", ".join(items[:20])
    return f"""
Estimate a cautious external growth adjustment for a small retail inventory forecast.

Important limits:
- Do not claim to use live or current web data.
- Use general background knowledge, provided location/context, product mix, and common small-business risks.
- The adjustment represents factors outside the sales CSV, not the sales trend itself.
- Be conservative. Most cases should be between -4% and +4%.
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


def try_generate_with_gemini(prompt: str, api_key: str, model_name: str) -> tuple[str | None, str | None]:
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
                temperature=0.35,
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

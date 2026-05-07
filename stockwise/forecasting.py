from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .models import ForecastSettings


FORECAST_METHODS = (
    "Seasonal comparable period",
    "Recent moving average",
    "Weighted recent average",
    "Trend-adjusted comparable period",
)

TOTAL_GROWTH_MIN = -0.45
TOTAL_GROWTH_MAX = 0.45


@dataclass(frozen=True)
class ItemForecastResult:
    item: str
    future_periods: pd.DatetimeIndex
    forecast: np.ndarray
    low: np.ndarray
    high: np.ndarray
    method: str
    backtest_mae: float | None
    confidence: str
    trend_units_per_period: float
    sales_growth: float
    total_growth: float


def estimate_period_growth(values: np.ndarray) -> float:
    values = np.asarray(values, dtype=float)
    if len(values) < 4:
        return 0.0
    midpoint = len(values) // 2
    first_half = values[:midpoint]
    second_half = values[midpoint:]
    first_mean = float(np.mean(first_half[first_half > 0])) if np.any(first_half > 0) else 0.0
    second_mean = float(np.mean(second_half[second_half > 0])) if np.any(second_half > 0) else 0.0
    if not first_mean or not second_mean:
        return 0.0
    observed_growth = (second_mean / first_mean) - 1
    conservative_growth = observed_growth * 0.5
    return float(np.clip(conservative_growth, -0.12, 0.18))


def period_match_key(periods: pd.Series, settings: ForecastSettings) -> pd.Series:
    if settings.frequency_label == "Weekly":
        return periods.dt.isocalendar().week.astype(int)
    return periods.dt.month


def future_period_match_key(period: pd.Timestamp, settings: ForecastSettings) -> int:
    if settings.frequency_label == "Weekly":
        return int(period.isocalendar().week)
    return int(period.month)


def future_periods_from_history(item_df: pd.DataFrame, settings: ForecastSettings) -> pd.DatetimeIndex:
    last_period = item_df["period"].max()
    return pd.date_range(
        last_period,
        periods=settings.horizon + 1,
        freq=settings.date_frequency,
    )[1:]


def _recent_values(values: np.ndarray, window: int) -> np.ndarray:
    if len(values) == 0:
        return np.asarray([], dtype=float)
    return values[-min(window, len(values)) :]


def _fallback_average(values: np.ndarray, settings: ForecastSettings) -> float:
    recent = _recent_values(values, settings.moving_average_window)
    positive = recent[recent > 0]
    if len(positive):
        return float(np.mean(positive))
    return float(np.mean(recent)) if len(recent) else 0.0


def _seasonal_values(
    train_df: pd.DataFrame,
    future_periods: pd.DatetimeIndex,
    settings: ForecastSettings,
) -> np.ndarray:
    values = train_df["units_sold"].to_numpy(dtype=float)
    if len(values) == 0:
        return np.zeros(len(future_periods))
    history = train_df.copy()
    history["match_key"] = period_match_key(history["period"], settings)
    comparable_values = history.groupby("match_key")["units_sold"].mean()
    fallback = _fallback_average(values, settings)
    forecast: list[float] = []
    for future_period in future_periods:
        key = future_period_match_key(pd.Timestamp(future_period), settings)
        base = comparable_values.get(key, np.nan)
        forecast.append(fallback if pd.isna(base) else float(base))
    return np.asarray(forecast, dtype=float)


def _moving_average_values(
    train_df: pd.DataFrame,
    future_periods: pd.DatetimeIndex,
    settings: ForecastSettings,
) -> np.ndarray:
    values = train_df["units_sold"].to_numpy(dtype=float)
    return np.repeat(_fallback_average(values, settings), len(future_periods)).astype(float)


def _weighted_average_values(
    train_df: pd.DataFrame,
    future_periods: pd.DatetimeIndex,
    settings: ForecastSettings,
) -> np.ndarray:
    values = _recent_values(train_df["units_sold"].to_numpy(dtype=float), settings.moving_average_window)
    if len(values) == 0:
        return np.zeros(len(future_periods))
    weights = np.arange(1, len(values) + 1, dtype=float)
    if np.all(values == 0):
        value = 0.0
    else:
        value = float(np.average(values, weights=weights))
    return np.repeat(value, len(future_periods)).astype(float)


def _trend_adjusted_values(
    train_df: pd.DataFrame,
    future_periods: pd.DatetimeIndex,
    settings: ForecastSettings,
) -> np.ndarray:
    values = train_df["units_sold"].to_numpy(dtype=float)
    base = _seasonal_values(train_df, future_periods, settings)
    growth = estimate_period_growth(values)
    return np.maximum(0, base * (1 + growth))


def forecast_with_method(
    train_df: pd.DataFrame,
    future_periods: pd.DatetimeIndex,
    settings: ForecastSettings,
    method: str,
) -> np.ndarray:
    if method == "Seasonal comparable period":
        return _seasonal_values(train_df, future_periods, settings)
    if method == "Recent moving average":
        return _moving_average_values(train_df, future_periods, settings)
    if method == "Weighted recent average":
        return _weighted_average_values(train_df, future_periods, settings)
    if method == "Trend-adjusted comparable period":
        return _trend_adjusted_values(train_df, future_periods, settings)
    raise ValueError(f"Unknown forecast method: {method}")


def backtest_methods(item_df: pd.DataFrame, settings: ForecastSettings) -> dict[str, float]:
    item_df = item_df.sort_values("period").reset_index(drop=True)
    if len(item_df) < 8:
        return {}
    holdout = min(settings.horizon, max(1, len(item_df) // 4), 6)
    if len(item_df) - holdout < 4:
        return {}
    train = item_df.iloc[:-holdout]
    actual = item_df.iloc[-holdout:]["units_sold"].to_numpy(dtype=float)
    validation_periods = pd.DatetimeIndex(item_df.iloc[-holdout:]["period"])
    scores: dict[str, float] = {}
    for method in FORECAST_METHODS:
        predicted = forecast_with_method(train, validation_periods, settings, method)
        scores[method] = float(np.mean(np.abs(predicted - actual)))
    return scores


def select_method(item_df: pd.DataFrame, settings: ForecastSettings, mode: str) -> tuple[str, float | None]:
    if mode == "Conservative":
        return "Recent moving average", None
    if mode == "Trend-sensitive":
        return "Trend-adjusted comparable period", None

    scores = backtest_methods(item_df, settings)
    if not scores:
        return "Weighted recent average", None
    method = min(scores, key=scores.get)
    return method, scores[method]


def confidence_label(values: np.ndarray, backtest_mae: float | None) -> str:
    positive = values[values > 0]
    if len(values) < 6 or len(positive) < 4:
        return "Low"
    mean = float(np.mean(positive)) if len(positive) else 0.0
    if mean <= 0:
        return "Low"
    cv = float(np.std(positive) / mean)
    error_ratio = (backtest_mae / mean) if backtest_mae is not None else cv
    if len(values) >= 10 and error_ratio < 0.25 and cv < 0.45:
        return "High"
    if error_ratio < 0.55 and cv < 0.8:
        return "Medium"
    return "Low"


def trend_slope(values: np.ndarray) -> float:
    values = np.asarray(values, dtype=float)
    if len(values) < 4 or not np.any(values):
        return 0.0
    x = np.arange(len(values), dtype=float)
    return float(np.polyfit(x, values, 1)[0])


def forecast_item(
    item: str,
    item_df: pd.DataFrame,
    settings: ForecastSettings,
    method_mode: str = "Auto",
) -> ItemForecastResult:
    item_df = item_df.sort_values("period").reset_index(drop=True)
    future_periods = future_periods_from_history(item_df, settings)
    values = item_df["units_sold"].to_numpy(dtype=float)
    method, mae = select_method(item_df, settings, method_mode)
    base_forecast = forecast_with_method(item_df, future_periods, settings, method)
    sales_growth = estimate_period_growth(values)
    external_growth = settings.external_growth_adjustment
    method_growth = sales_growth if method != "Trend-adjusted comparable period" else 0.0
    total_growth = float(np.clip(method_growth + external_growth, TOTAL_GROWTH_MIN, TOTAL_GROWTH_MAX))
    forecast = np.maximum(0, base_forecast * (1 + total_growth))

    recent = _recent_values(values, settings.moving_average_window)
    recent_std = float(np.std(recent)) if len(recent) else 0.0
    error = mae if mae is not None else recent_std
    if error == 0 and len(values):
        error = float(np.std(values)) * 0.5
    periods = np.arange(1, len(forecast) + 1, dtype=float)
    interval = np.maximum(error, forecast * 0.08) * np.sqrt(periods)
    low = np.maximum(0, forecast - interval)
    high = forecast + interval

    return ItemForecastResult(
        item=item,
        future_periods=future_periods,
        forecast=forecast,
        low=low,
        high=high,
        method=method,
        backtest_mae=mae,
        confidence=confidence_label(values, mae),
        trend_units_per_period=trend_slope(values),
        sales_growth=sales_growth,
        total_growth=total_growth,
    )

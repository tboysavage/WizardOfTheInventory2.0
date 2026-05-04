from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ColumnMapping:
    date: str | None = None
    item: str | None = None
    units_sold: str | None = None
    sales_value: str | None = None
    current_stock: str | None = None
    unit_cost: str | None = None
    unit_price: str | None = None
    category: str | None = None
    supplier: str | None = None
    store: str | None = None


@dataclass(frozen=True)
class MeasureContext:
    measure_type: str
    measure_label: str
    chart_label: str
    can_reorder_units: bool
    summary: str


@dataclass(frozen=True)
class ForecastSettings:
    frequency_label: str
    date_frequency: str
    horizon: int
    moving_average_window: int
    safety_stock_percent: float
    order_style: str = "Balanced"
    lead_time_days: int = 0
    pack_size: int = 1
    budget_limit: float | None = None
    stock_on_order_default: float = 0.0
    external_growth_adjustment: float = 0.0
    external_factor_summary: tuple[str, ...] = ()
    measure_type: str = "units"
    measure_label: str = "units"
    chart_label: str = "Units"
    can_reorder_units: bool = True

    @property
    def period_days(self) -> int:
        return 7 if self.frequency_label == "Weekly" else 30


@dataclass(frozen=True)
class DataIssue:
    severity: str
    title: str
    message: str
    affected_count: int = 0
    fix: str = ""


@dataclass(frozen=True)
class DataQualityReport:
    row_count: int
    product_count: int
    date_min: Any
    date_max: Any
    frequency_guess: str
    issues: tuple[DataIssue, ...]

    @property
    def has_errors(self) -> bool:
        return any(issue.severity == "error" for issue in self.issues)

    @property
    def warning_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == "warning")

    @property
    def error_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == "error")


@dataclass(frozen=True)
class ContextGrowthEstimate:
    adjustment: float
    summary: tuple[str, ...]

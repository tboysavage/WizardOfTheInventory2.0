from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from stockwise.aggregation import (
    build_period_sales,
    date_range_warning,
    one_year_history_warning,
    validate_frequency_choice,
)
from stockwise.assistant import ask_stockwise_prompt
from stockwise.data_import import (
    clean_sales_data,
    convert_wide_stock_table_to_sales,
    demo_stores,
    demo_years,
    filter_demo_dataset,
    is_demo_weekly_revenue_data,
    is_wide_stock_table,
    read_csv,
    subset_years,
    suggest_column_mapping,
    wide_stock_item_column,
)
from stockwise.data_quality import build_data_quality_report
from stockwise.gemini_client import (
    context_growth_signature,
    gemini_column_mapping_prompt,
    gemini_context_growth_prompt,
    gemini_report_signature,
    get_configured_gemini_key,
    parse_column_mapping_response,
    parse_context_growth_response,
    try_generate_with_gemini,
)
from stockwise.insights import inventory_pulse_markdown
from stockwise.inventory import forecast_inventory
from stockwise.models import ColumnMapping, DataIssue, ForecastSettings
from stockwise.nlg import generate_deterministic_report, gemini_report_prompt


APP_DIR = Path(__file__).parent
SAMPLE_DATA_PATH = APP_DIR / "sample_sales.csv"
APP_NAME = "Wizard of The Inventory"
LOGO_PATH = APP_DIR / "assets" / "wizard-logo.jpg"

SHOP_TYPES = (
    "Convenience store",
    "Grocery / mini-market",
    "Pharmacy",
    "Household goods shop",
    "Campus shop",
    "Specialist retail",
    "Other small shop",
)

ORDER_STYLE_DEFAULTS = {
    "Lean": 0.05,
    "Balanced": 0.15,
    "Cautious": 0.25,
}

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
WORKFLOW_STEPS = ("1 Data", "2 Setup", "3 Forecast", "4 Report", "5 Export")


def configure_page() -> None:
    st.set_page_config(
        page_title=APP_NAME,
        page_icon=str(LOGO_PATH),
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        :root {
            --surface: #f8fafc;
            --panel: #ffffff;
            --ink: #0f172a;
            --muted: #334155;
            --line: #cbd5e1;
            --accent: #0f766e;
            --accent-dark: #115e59;
            --warn: #b45309;
            --bad: #b91c1c;
            --info: #2563eb;
        }
        .stApp {
            background: var(--surface);
            color: var(--ink);
        }
        .stApp, .stMarkdown, p, li, label, span, div {
            color: var(--ink);
        }
        [data-testid="stSidebar"] {
            background: #eef2f7;
            border-right: 1px solid var(--line);
        }
        [data-testid="stMetric"] {
            background: var(--panel);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 14px 16px;
        }
        [data-testid="stMetricLabel"],
        [data-testid="stMetricValue"],
        [data-testid="stMetricDelta"] {
            color: var(--ink);
        }
        [data-testid="stMetricValue"] {
            font-size: 1.55rem;
            font-weight: 750;
        }
        .stButton button,
        .stDownloadButton button,
        button[data-testid^="stBaseButton"] {
            background-color: #ffffff !important;
            border: 1px solid #94a3b8 !important;
            color: var(--ink) !important;
            font-weight: 650;
            box-shadow: none !important;
        }
        .stButton button *,
        .stDownloadButton button *,
        button[data-testid^="stBaseButton"] * {
            color: inherit !important;
        }
        .stButton button:hover,
        .stDownloadButton button:hover,
        button[data-testid^="stBaseButton"]:hover {
            background-color: #ecfdf5 !important;
            border-color: var(--accent) !important;
            color: var(--accent-dark) !important;
        }
        .stButton button[kind="primary"],
        .stDownloadButton button[kind="primary"],
        button[data-testid="stBaseButton-primary"] {
            background-color: var(--accent) !important;
            border-color: var(--accent) !important;
            color: #ffffff !important;
            font-weight: 700;
        }
        .stButton button[kind="primary"]:hover,
        .stDownloadButton button[kind="primary"]:hover,
        button[data-testid="stBaseButton-primary"]:hover {
            background-color: var(--accent-dark) !important;
            border-color: var(--accent-dark) !important;
            color: #ffffff !important;
        }
        .stButton button:disabled,
        .stButton button[disabled],
        .stDownloadButton button:disabled,
        .stDownloadButton button[disabled],
        button[data-testid^="stBaseButton"]:disabled,
        button[data-testid^="stBaseButton"][disabled] {
            background-color: #e2e8f0 !important;
            border-color: #cbd5e1 !important;
            color: #475569 !important;
            opacity: 1 !important;
            cursor: not-allowed;
        }
        button[data-testid="stBaseButton-elementToolbar"],
        button[data-testid="stNumberInputStepDown"],
        button[data-testid="stNumberInputStepUp"] {
            background-color: #f8fafc !important;
            border: 1px solid #cbd5e1 !important;
            color: var(--ink) !important;
        }
        button[data-testid="stBaseButton-elementToolbar"] svg,
        button[data-testid="stNumberInputStepDown"] svg,
        button[data-testid="stNumberInputStepUp"] svg {
            color: inherit !important;
            fill: currentColor !important;
        }
        div[data-baseweb="select"] > div,
        div[data-baseweb="input"] > div,
        textarea {
            background-color: #ffffff;
            border-color: #94a3b8;
            color: var(--ink);
        }
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] input,
        div[data-baseweb="input"] input {
            color: var(--ink);
        }
        div[data-baseweb="popover"] ul,
        div[data-baseweb="popover"] li,
        div[role="listbox"],
        div[role="option"] {
            background-color: #ffffff;
            color: var(--ink);
        }
        div[role="option"]:hover {
            background-color: #e2e8f0;
            color: var(--ink);
        }
        .section-note {
            color: var(--muted);
            font-size: 0.94rem;
            line-height: 1.45;
        }
        .step-card {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            padding: 12px 14px;
            min-height: 82px;
        }
        div[class*="st-key-workflow_step_"] button {
            min-height: 82px;
            justify-content: flex-start;
            align-items: flex-start;
            text-align: left;
            white-space: normal;
            line-height: 1.3;
            padding: 12px 14px;
            border-radius: 8px;
        }
        div[class*="st-key-workflow_step_"] button p {
            margin: 0;
            width: 100%;
            text-align: left;
        }
        div[class*="st-key-workflow_step_"] button strong {
            font-size: 1rem;
        }
        .step-card strong {
            color: var(--ink);
        }
        .step-card span {
            color: var(--muted);
            font-size: 0.9rem;
        }
        .busy-overlay {
            position: fixed;
            inset: 0;
            z-index: 999999;
            background: rgba(15, 23, 42, 0.42);
            backdrop-filter: grayscale(0.9) blur(1px);
            display: flex;
            align-items: center;
            justify-content: center;
            pointer-events: all;
        }
        .busy-card {
            background: #ffffff;
            color: var(--ink);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 22px 26px;
            min-width: 280px;
            box-shadow: 0 18px 60px rgba(15, 23, 42, 0.25);
            text-align: center;
            font-weight: 750;
        }
        .busy-card span {
            display: block;
            margin-top: 8px;
            color: var(--muted);
            font-size: 0.92rem;
            font-weight: 500;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_brand_header() -> None:
    logo_col, title_col = st.columns([0.12, 0.88])
    with logo_col:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), width=86)
    with title_col:
        st.title(APP_NAME)
        st.caption("Inventory tracking, sales forecasting, and natural-language stock advice for small shops.")


def load_sample_data() -> pd.DataFrame:
    return read_csv(SAMPLE_DATA_PATH)


def apply_chart_theme(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(color="#0f172a", size=13),
        title_font=dict(color="#0f172a"),
        legend=dict(font=dict(color="#0f172a"), bgcolor="rgba(255,255,255,0.85)"),
        margin=dict(l=10, r=10, t=35, b=10),
    )
    fig.update_xaxes(
        title_font=dict(color="#0f172a"),
        tickfont=dict(color="#0f172a"),
        gridcolor="#e2e8f0",
        linecolor="#94a3b8",
        zerolinecolor="#cbd5e1",
    )
    fig.update_yaxes(
        title_font=dict(color="#0f172a"),
        tickfont=dict(color="#0f172a"),
        gridcolor="#e2e8f0",
        linecolor="#94a3b8",
        zerolinecolor="#cbd5e1",
    )
    return fig


def render_workflow_navigation(disabled: bool = False) -> str:
    labels = [
        (WORKFLOW_STEPS[0], "1. Data", "Upload data"),
        (WORKFLOW_STEPS[1], "2. Setup", "Choose planning rules"),
        (WORKFLOW_STEPS[2], "3. Forecast", "Review stock decisions"),
        (WORKFLOW_STEPS[3], "4. Report", "Read owner-friendly NLG"),
        (WORKFLOW_STEPS[4], "5. Export", "Download outputs"),
    ]
    if "active_view" not in st.session_state:
        st.session_state["active_view"] = WORKFLOW_STEPS[0]
    if st.session_state["active_view"] not in WORKFLOW_STEPS:
        st.session_state["active_view"] = WORKFLOW_STEPS[0]

    active_view = st.session_state["active_view"]
    columns = st.columns(len(labels))
    for index, (step, title, subtitle) in enumerate(labels, start=1):
        button_type = "primary" if step == active_view else "secondary"
        clicked = columns[index - 1].button(
            f"**{title}**  \n{subtitle}",
            key=f"workflow_step_{index}",
            type=button_type,
            use_container_width=True,
            disabled=disabled,
            help=f"Go to {title}",
        )
        if clicked and step != active_view:
            st.session_state["active_view"] = step
            st.rerun()
    return st.session_state["active_view"]


def render_busy_overlay(message: str = "Running analysis") -> None:
    st.markdown(
        f"""
        <div class="busy-overlay">
            <div class="busy-card">
                {message}
                <span>Please wait while Wizard of The Inventory prepares the forecast.</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def clear_analysis_state() -> None:
    for key in ("analysis_result", "analysis_signature", "gemini_report"):
        st.session_state.pop(key, None)


def data_schema_signature(raw_data: pd.DataFrame, model_name: str) -> str:
    sample = raw_data.head(8).to_csv(index=False)
    payload = {
        "columns": [str(column) for column in raw_data.columns],
        "dtypes": {str(column): str(dtype) for column, dtype in raw_data.dtypes.items()},
        "sample": sample,
        "model": model_name,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def automatic_revenue_strategy(mapping: ColumnMapping) -> str:
    if mapping.units_sold is None and mapping.sales_value is not None and mapping.unit_price is not None:
        return "Estimate units from price"
    return "Forecast revenue only"


def auto_map_columns(
    raw_data: pd.DataFrame,
    api_key: str | None,
    model_name: str,
    use_gemini: bool,
    allow_fallback: bool,
) -> tuple[ColumnMapping, str, tuple[str, ...], str]:
    fallback_mapping = suggest_column_mapping(raw_data)
    fallback_strategy = automatic_revenue_strategy(fallback_mapping)
    fallback_summary = ("Used built-in column recognition.",)

    if not use_gemini:
        return fallback_mapping, fallback_strategy, fallback_summary, "Built-in"
    if not api_key:
        if allow_fallback:
            return fallback_mapping, fallback_strategy, fallback_summary, "Built-in"
        raise ValueError("Add a Gemini API key so the app can read this uploaded file automatically.")

    signature = data_schema_signature(raw_data, model_name)
    cached_mapping = st.session_state.get("gemini_column_mapping")
    if cached_mapping and cached_mapping.get("signature") == signature:
        return (
            ColumnMapping(**cached_mapping["mapping"]),
            cached_mapping["revenue_strategy"],
            tuple(cached_mapping["summary"]),
            "Gemini",
        )

    with st.spinner("Reading file columns with Gemini..."):
        mapping_text, mapping_error = try_generate_with_gemini(
            gemini_column_mapping_prompt(raw_data),
            api_key,
            model_name,
            temperature=0.0,
        )

    if mapping_error:
        if allow_fallback:
            st.warning(f"Gemini could not map the columns, so the app used built-in recognition. {mapping_error}")
            return fallback_mapping, fallback_strategy, fallback_summary, "Built-in"
        raise ValueError(f"Gemini could not map the columns. {mapping_error}")

    if not mapping_text:
        if allow_fallback:
            st.warning("Gemini returned an empty column-mapping response, so the app used built-in recognition.")
            return fallback_mapping, fallback_strategy, fallback_summary, "Built-in"
        raise ValueError("Gemini returned an empty column-mapping response.")

    try:
        mapping, revenue_strategy, summary = parse_column_mapping_response(
            mapping_text,
            [str(column) for column in raw_data.columns],
        )
    except Exception as exc:
        if allow_fallback:
            st.warning(f"Gemini returned a column mapping the app could not use, so built-in recognition was used. {exc}")
            return fallback_mapping, fallback_strategy, fallback_summary, "Built-in"
        raise ValueError(f"Gemini returned a column mapping the app could not use. {exc}") from exc

    st.session_state["gemini_column_mapping"] = {
        "signature": signature,
        "mapping": mapping.__dict__,
        "revenue_strategy": revenue_strategy,
        "summary": summary,
    }
    return mapping, revenue_strategy, summary, "Gemini"


def mapping_summary(mapping: ColumnMapping) -> str:
    required = [
        f"date: {mapping.date or 'not found'}",
        f"product: {mapping.item or 'not found'}",
        f"demand: {mapping.units_sold or mapping.sales_value or 'not found'}",
    ]
    optional = [
        f"stock: {mapping.current_stock or 'not found'}",
        f"price: {mapping.unit_price or 'not found'}",
        f"cost: {mapping.unit_cost or 'not found'}",
    ]
    return "; ".join(required + optional)


def render_quality_issue(issue: DataIssue) -> None:
    text = f"**{issue.title}**: {issue.message}"
    if issue.fix:
        text += f" Suggested fix: {issue.fix}"
    if issue.severity == "error":
        st.error(text)
    elif issue.severity == "warning":
        st.warning(text)
    else:
        st.info(text)


def analysis_signature(
    cleaned_data: pd.DataFrame,
    settings: ForecastSettings,
    method_mode: str,
) -> str:
    ordered_data = cleaned_data.sort_values(["item", "date"]).reset_index(drop=True)
    data_hash = hashlib.sha256(
        ordered_data.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8")
    ).hexdigest()
    payload = {
        "data_hash": data_hash,
        "settings": settings.__dict__,
        "method_mode": method_mode,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def render_metrics(recommendations: pd.DataFrame, settings: ForecastSettings) -> None:
    reorder_items = int((recommendations["recommended_order"].fillna(0) > 0).sum())
    total_units = int(recommendations["recommended_order"].fillna(0).sum())
    urgent = int((recommendations["stock_status"] == "Urgent stock-up").sum())
    low_confidence = int((recommendations["forecast_confidence"] == "Low").sum())
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Items to order", f"{reorder_items}")
    label = "Recommended units" if settings.can_reorder_units else "Forecast value"
    col2.metric(label, f"{total_units:,}" if settings.can_reorder_units else f"{int(recommendations['forecast_units'].sum()):,}")
    col3.metric("Urgent risks", f"{urgent}")
    col4.metric("Low confidence", f"{low_confidence}")


def render_dashboard(
    period_sales: pd.DataFrame,
    recommendations: pd.DataFrame,
    forecast_detail: pd.DataFrame,
    settings: ForecastSettings,
) -> None:
    render_metrics(recommendations, settings)

    top_items = recommendations.head(12)["item"].tolist()
    selected_items = st.multiselect(
        "Products shown in charts",
        sorted(period_sales["item"].unique().tolist()),
        default=top_items[: min(6, len(top_items))],
    )
    chart_history = period_sales[period_sales["item"].isin(selected_items)] if selected_items else period_sales.head(0)

    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Sales history")
        if chart_history.empty:
            st.info("Choose at least one product to show sales history.")
        else:
            fig = px.line(
                chart_history,
                x="period",
                y="units_sold",
                color="item",
                markers=True,
                labels={"period": "Period", "units_sold": settings.chart_label, "item": "Item"},
                color_discrete_sequence=[
                    "#0f766e",
                    "#b45309",
                    "#2563eb",
                    "#be123c",
                    "#4f46e5",
                    "#15803d",
                    "#a21caf",
                    "#64748b",
                ],
            )
            st.plotly_chart(apply_chart_theme(fig, 420), use_container_width=True)

    with right:
        st.subheader("Stock-up priorities")
        priority = recommendations[recommendations["recommended_order"].notna()].head(10)
        priority = priority.sort_values("recommended_order")
        if priority.empty or not settings.can_reorder_units:
            st.warning("Add physical unit counts and stock counts to calculate stock-up priorities.")
        else:
            fig = px.bar(
                priority,
                x="recommended_order",
                y="item",
                orientation="h",
                color="stock_status",
                labels={"recommended_order": "Units to order", "item": "Item"},
                color_discrete_map={
                    "Urgent stock-up": "#b91c1c",
                    "Order soon": "#b45309",
                    "Looks covered": "#15803d",
                    "Possible overstock": "#475569",
                    "Stock unknown": "#64748b",
                },
            )
            fig.update_layout(legend_title_text="")
            st.plotly_chart(apply_chart_theme(fig, 420), use_container_width=True)

    st.subheader("Item forecast")
    selected_item = st.selectbox("Choose item", recommendations["item"].tolist())
    item_history = period_sales[period_sales["item"] == selected_item][["period", "units_sold"]]
    item_forecast = forecast_detail[forecast_detail["item"] == selected_item][
        ["period", "forecast_low", "forecast_units", "forecast_high"]
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=item_history["period"],
            y=item_history["units_sold"],
            mode="lines+markers",
            name="Actual",
            line=dict(color="#0f766e", width=3),
            marker=dict(size=7),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=item_forecast["period"],
            y=item_forecast["forecast_high"],
            mode="lines",
            name="Likely high",
            line=dict(color="rgba(180,83,9,0.18)", width=0),
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=item_forecast["period"],
            y=item_forecast["forecast_low"],
            mode="lines",
            name="Forecast range",
            fill="tonexty",
            fillcolor="rgba(180,83,9,0.18)",
            line=dict(color="rgba(180,83,9,0.18)", width=0),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=item_forecast["period"],
            y=item_forecast["forecast_units"],
            mode="lines+markers",
            name="Expected forecast",
            line=dict(color="#b45309", width=3, dash="dash"),
            marker=dict(size=7),
        )
    )
    fig.update_layout(title=f"{selected_item} forecast", xaxis_title="Period", yaxis_title=settings.chart_label)
    st.plotly_chart(apply_chart_theme(fig, 390), use_container_width=True)

    status_row = recommendations[recommendations["item"] == selected_item].iloc[0]
    reason = (
        f"Forecast method: {status_row.forecast_method}. "
        f"Confidence: {status_row.forecast_confidence}. "
        f"Expected demand is {int(status_row.forecast_units):,} {settings.measure_label}, "
        f"with a cautious range of {int(status_row.forecast_low):,} to {int(status_row.forecast_high):,}."
    )
    if pd.isna(status_row.recommended_order):
        st.info(reason + " Reorder units are not calculated for this item.")
    else:
        st.info(
            reason
            + f" Current stock is {int(status_row.current_stock):,}. "
            + f"Recommended order is {int(status_row.recommended_order):,} units."
        )


def display_recommendation_table(recommendations: pd.DataFrame, settings: ForecastSettings) -> None:
    display_table = recommendations.copy()
    for column in ("projected_revenue", "projected_gross_profit"):
        if column in display_table:
            display_table[column] = display_table[column].map(lambda value: f"GBP {value:,.2f}")
    for column in ("current_stock", "ideal_order", "recommended_order"):
        if column in display_table:
            display_table[column] = display_table[column].map(
                lambda value: "Not calculated" if pd.isna(value) else f"{int(value):,}"
            )
    st.dataframe(display_table, use_container_width=True, hide_index=True)


def compute_analysis(
    filtered_data: pd.DataFrame,
    settings: ForecastSettings,
    method_mode: str,
    quality_report,
) -> dict[str, object]:
    period_sales = build_period_sales(filtered_data, settings)
    history_warning = one_year_history_warning(period_sales, settings)
    recommendations, forecast_detail = forecast_inventory(period_sales, filtered_data, settings, method_mode)
    deterministic_report = generate_deterministic_report(recommendations, settings, quality_report)
    return {
        "period_sales": period_sales,
        "history_warning": history_warning,
        "recommendations": recommendations,
        "forecast_detail": forecast_detail,
        "deterministic_report": deterministic_report,
        "settings": settings,
        "quality_report": quality_report,
        "method_mode": method_mode,
        "filtered_data": filtered_data,
    }


def main() -> None:
    configure_page()
    render_brand_header()

    with st.sidebar:
        st.header("Gemini")
        configured_key, configured_key_source = get_configured_gemini_key()
        gemini_model = DEFAULT_GEMINI_MODEL
        pasted_api_key = st.text_input(
            "Gemini API key",
            type="password",
            placeholder="Paste a Gemini API key for this session",
            help="For a saved local key, use .streamlit/secrets.toml.",
        ).strip()
        if pasted_api_key:
            st.success("Gemini API key added for this session.")
        elif configured_key:
            st.success(f"Gemini API key loaded from {configured_key_source}.")
        else:
            st.warning("Add a Gemini API key to use automatic file reading, context growth, reports, and Q&A.")
        st.caption(f"Using {gemini_model}.")
        resolved_key = pasted_api_key or configured_key

    analysis_running = bool(st.session_state.get("analysis_running", False))
    active_view = render_workflow_navigation(disabled=analysis_running)

    if active_view == "1 Data":
        st.subheader("Upload and understand your data")
        st.markdown(
            '<p class="section-note">Upload a sales CSV from your shop system. The app reads the columns automatically before forecasting.</p>',
            unsafe_allow_html=True,
        )
        with st.expander("How Wizard of The Inventory works", expanded=not bool(st.session_state.get("data_state"))):
            st.markdown(
                """
                1. Upload a sales file or stock-level file.
                2. Wizard of The Inventory reads the file structure automatically. If dates are column headers, it can convert stock decreases into estimated sales.
                3. Set practical order rules such as lead time, pack size, and budget.
                4. Run the analysis to see stock-up priorities, fast movers, slow stock, forecast ranges, and an owner-friendly report.
                5. Ask Wizard of The Inventory plain-English questions about the computed results.
                """
            )
        uploaded_file = st.file_uploader("Upload sales CSV", type=["csv"])
        raw_data = read_csv(uploaded_file) if uploaded_file is not None else load_sample_data()

        if uploaded_file is None:
            st.info("Using the bundled one-year sample data. Upload a CSV to test your own file.")

        if uploaded_file is not None and is_demo_weekly_revenue_data(raw_data):
            st.info("A known demonstration dataset was detected. These controls only help test the prototype and are not the product direction.")
            years = demo_years(raw_data)
            if not years:
                st.error("This demo-style file has no parseable dates, so it cannot be filtered or forecast.")
                st.stop()
            stores = demo_stores(raw_data)
            demo_col1, demo_col2, demo_col3 = st.columns(3)
            default_year = 2011 if 2011 in years else years[-1]
            selected_year = demo_col1.selectbox("Demo year", years, index=years.index(default_year))
            selected_store = (
                demo_col2.selectbox("Demo store", stores, format_func=lambda value: f"Store {value}")
                if stores
                else None
            )
            top_departments = demo_col3.slider("Demo departments", 3, 30, 12)
            raw_data = filter_demo_dataset(raw_data, selected_year, selected_store, top_departments)

        if is_wide_stock_table(raw_data):
            item_column = wide_stock_item_column(raw_data)
            st.info(
                "This looks like a stock-level table with products as rows and dates as columns. "
                "Wizard of The Inventory will convert stock decreases into estimated units sold and treat stock increases as restocks."
            )
            raw_data, conversion_note = convert_wide_stock_table_to_sales(raw_data, item_column)
            st.success(conversion_note)

        st.write(f"Rows loaded: **{len(raw_data):,}**")
        with st.expander("Preview raw rows", expanded=False):
            st.dataframe(raw_data.head(50), use_container_width=True)

        try:
            mapping, revenue_strategy, mapping_notes, mapping_source = auto_map_columns(
                raw_data,
                resolved_key,
                gemini_model,
                use_gemini=uploaded_file is not None,
                allow_fallback=uploaded_file is None,
            )
        except ValueError as exc:
            st.error(str(exc))
            st.stop()
        cleaned_data, measure, cleaning_messages = clean_sales_data(raw_data, mapping, revenue_strategy)
        for message in cleaning_messages:
            st.warning(message)
        if cleaned_data is None:
            st.error(
                "The app could not understand this file automatically. "
                "Use a CSV with sale date, product, and either units sold or sales value columns."
            )
            st.stop()

        st.success(f"File understood automatically with {mapping_source}: {mapping_summary(mapping)}.")
        for note in mapping_notes:
            st.caption(note)
        st.info(measure.summary)
        with st.expander("Preview cleaned rows", expanded=False):
            st.dataframe(cleaned_data.head(100), use_container_width=True, hide_index=True)

        cleaned_signature = hashlib.sha256(
            cleaned_data.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8")
        ).hexdigest()
        if st.session_state.get("data_signature") != cleaned_signature:
            clear_analysis_state()
        st.session_state["data_signature"] = cleaned_signature
        st.session_state["data_state"] = {
            "cleaned_data": cleaned_data,
            "mapping": mapping,
            "measure": measure,
            "raw_rows": len(raw_data),
            "mapping_source": mapping_source,
            "mapping_summary": mapping_summary(mapping),
        }

        if st.button("Continue to setup", type="primary"):
            st.session_state["active_view"] = "2 Setup"
            st.rerun()

    elif active_view == "2 Setup":
        data_state = st.session_state.get("data_state")
        if not data_state:
            st.info("Upload a sales CSV first.")
            if st.button("Go to data"):
                st.session_state["active_view"] = "1 Data"
                st.rerun()
            st.stop()

        cleaned_data = data_state["cleaned_data"]
        mapping = data_state["mapping"]
        measure = data_state["measure"]

        st.subheader("Choose the forecast goal")
        setup_col1, setup_col2, setup_col3 = st.columns(3)
        frequency_label = setup_col1.radio("Planning period", ["Monthly", "Weekly"], horizontal=True)
        date_frequency = "MS" if frequency_label == "Monthly" else "W-MON"
        default_horizon = 3 if frequency_label == "Monthly" else 4
        max_horizon = 12 if frequency_label == "Monthly" else 16
        horizon = setup_col2.slider("Plan ahead for", 1, max_horizon, default_horizon)
        order_style = setup_col3.selectbox(
            "Ordering style",
            ["Lean", "Balanced", "Cautious"],
            index=1,
            help="Lean uses a smaller buffer. Cautious uses a larger buffer for noisier demand or slower suppliers.",
        )

        st.subheader("Date range")
        available_years = sorted(cleaned_data["date"].dt.year.unique().tolist())
        selected_years = st.multiselect(
            "Years to include",
            available_years,
            default=available_years[-1:] if len(available_years) > 1 else available_years,
            help="Use one clear planning year for the cleanest seasonal comparison. Select multiple years when you want broader history.",
        )
        if selected_years:
            filtered_data = subset_years(cleaned_data, "date", selected_years)
        else:
            filtered_data = cleaned_data.copy()
        if filtered_data.empty:
            st.error("The selected date range contains no usable rows.")
            st.stop()

        st.subheader("Inventory rules")
        inv_col1, inv_col2, inv_col3, inv_col4 = st.columns(4)
        lead_time_days = inv_col1.number_input("Supplier lead time", min_value=0, max_value=180, value=0, step=1)
        pack_size = inv_col2.number_input("Pack size", min_value=1, max_value=1000, value=1, step=1)
        budget_input = inv_col3.number_input("Order budget GBP", min_value=0.0, value=0.0, step=10.0)
        stock_on_order = inv_col4.number_input("Stock already on order", min_value=0.0, value=0.0, step=1.0)
        budget_limit = budget_input if budget_input > 0 else None

        with st.expander("Advanced forecast settings", expanded=False):
            moving_average_window = st.slider(
                "Recent sales window",
                min_value=2,
                max_value=12,
                value=4 if frequency_label == "Weekly" else 3,
            )
            method_mode = st.radio(
                "Forecast method mode",
                ["Auto", "Conservative", "Trend-sensitive"],
                horizontal=True,
                help="Auto backtests simple methods and chooses the best one where enough history exists.",
            )
            custom_safety = st.slider(
                "Safety stock buffer",
                min_value=0,
                max_value=50,
                value=int(ORDER_STYLE_DEFAULTS[order_style] * 100),
                step=5,
            )

        st.subheader("Business context")
        context_col1, context_col2 = st.columns([1, 1])
        shop_location = context_col1.text_input(
            "Shop location",
            placeholder="e.g. Aberdeen city centre",
            help="Town/city, neighbourhood, or postcode area is enough.",
        )
        shop_type = context_col2.selectbox("Shop type", SHOP_TYPES)
        local_notes = st.text_area(
            "Local notes",
            placeholder="Optional: new competitor nearby, roadworks, supplier issues, campus term dates...",
            height=90,
        )
        external_growth_adjustment = 0.0
        external_factor_summary: tuple[str, ...] = ()

        item_names = sorted(filtered_data["item"].unique().tolist())
        base_settings = ForecastSettings(
            frequency_label=frequency_label,
            date_frequency=date_frequency,
            horizon=horizon,
            moving_average_window=moving_average_window,
            safety_stock_percent=custom_safety / 100,
            order_style=order_style,
            lead_time_days=int(lead_time_days),
            pack_size=int(pack_size),
            budget_limit=budget_limit,
            stock_on_order_default=float(stock_on_order),
            measure_type=measure.measure_type,
            measure_label=measure.measure_label,
            chart_label=measure.chart_label,
            can_reorder_units=measure.can_reorder_units,
        )

        has_context = bool(shop_location.strip() or local_notes.strip())
        context_signature = context_growth_signature(
            shop_location.strip(),
            shop_type,
            local_notes.strip(),
            item_names,
            base_settings,
            gemini_model,
        )
        cached_context = st.session_state.get("gemini_context_growth")
        if cached_context and cached_context.get("signature") == context_signature:
            external_growth_adjustment = cached_context["adjustment"]
            external_factor_summary = tuple(cached_context["summary"])

        context_button_col, context_metric_col = st.columns([1, 1])
        with context_button_col:
            if has_context and resolved_key:
                if not external_factor_summary:
                    prompt = gemini_context_growth_prompt(
                        shop_location.strip(),
                        shop_type,
                        local_notes.strip(),
                        item_names,
                        base_settings,
                    )
                    with st.spinner("Gemini is estimating context growth..."):
                        context_text, context_error = try_generate_with_gemini(
                            prompt,
                            resolved_key,
                            gemini_model,
                            temperature=0.0,
                        )
                    if context_error:
                        st.warning(context_error)
                    elif context_text:
                        try:
                            parsed_adjustment, parsed_summary = parse_context_growth_response(context_text)
                        except Exception as exc:
                            st.warning(f"Could not read Gemini growth estimate: {exc}")
                        else:
                            st.session_state["gemini_context_growth"] = {
                                "signature": context_signature,
                                "adjustment": parsed_adjustment,
                                "summary": parsed_summary,
                            }
                            external_growth_adjustment = parsed_adjustment
                            external_factor_summary = parsed_summary
            elif has_context:
                st.info("Add a Gemini API key to estimate external context from location and notes.")
            else:
                st.caption("Add location or notes for Gemini context growth.")

        with context_metric_col:
            st.metric("External growth used", f"{external_growth_adjustment * 100:+.1f}%")

        if external_factor_summary:
            with st.expander("External growth rationale"):
                for summary_item in external_factor_summary:
                    st.write(f"- {summary_item}")

        settings = ForecastSettings(
            frequency_label=frequency_label,
            date_frequency=date_frequency,
            horizon=horizon,
            moving_average_window=moving_average_window,
            safety_stock_percent=custom_safety / 100,
            order_style=order_style,
            lead_time_days=int(lead_time_days),
            pack_size=int(pack_size),
            budget_limit=budget_limit,
            stock_on_order_default=float(stock_on_order),
            external_growth_adjustment=external_growth_adjustment,
            external_factor_summary=external_factor_summary,
            measure_type=measure.measure_type,
            measure_label=measure.measure_label,
            chart_label=measure.chart_label,
            can_reorder_units=measure.can_reorder_units,
        )

        quality_report = build_data_quality_report(filtered_data, filtered_data, mapping, measure)
        st.subheader("Data health")
        health1, health2, health3, health4 = st.columns(4)
        health1.metric("Rows used", f"{quality_report.row_count:,}")
        health2.metric("Products", f"{quality_report.product_count:,}")
        health3.metric("Frequency", quality_report.frequency_guess)
        health4.metric("Warnings", f"{quality_report.warning_count}")
        for issue in quality_report.issues[:6]:
            render_quality_issue(issue)

        frequency_error = validate_frequency_choice(filtered_data, settings)
        if frequency_error:
            st.error(frequency_error)
        warning = date_range_warning(filtered_data, settings)
        if warning:
            st.warning(warning)

        run_disabled = quality_report.has_errors or bool(frequency_error)
        current_signature = analysis_signature(filtered_data, settings, method_mode)
        st.session_state["setup_state"] = {
            "filtered_data": filtered_data,
            "settings": settings,
            "quality_report": quality_report,
            "method_mode": method_mode,
            "signature": current_signature,
        }

        run_clicked = st.button(
            "Run analysis",
            type="primary",
            use_container_width=True,
            disabled=run_disabled or analysis_running,
        )
        if run_clicked:
            st.session_state["analysis_running"] = True
            busy_overlay = st.empty()
            with busy_overlay:
                render_busy_overlay()
            with st.spinner("Running analysis..."):
                try:
                    result = compute_analysis(filtered_data, settings, method_mode, quality_report)
                except Exception as exc:
                    st.session_state["analysis_running"] = False
                    busy_overlay.empty()
                    st.error(f"Analysis failed: {exc}")
                    st.stop()
            busy_overlay.empty()
            result["signature"] = current_signature
            st.session_state["analysis_result"] = result
            st.session_state["analysis_signature"] = current_signature
            st.session_state["analysis_running"] = False
            st.session_state["active_view"] = "3 Forecast"
            st.rerun()

    elif active_view == "3 Forecast":
        st.subheader("Decision dashboard")
        analysis = st.session_state.get("analysis_result")
        if not analysis:
            st.info("Complete the setup and click **Run analysis** to generate forecasts and stock decisions.")
            if st.button("Go to setup"):
                st.session_state["active_view"] = "2 Setup"
                st.rerun()
        else:
            period_sales = analysis["period_sales"]
            recommendations = analysis["recommendations"]
            forecast_detail = analysis["forecast_detail"]
            settings = analysis["settings"]
            history_warning = analysis["history_warning"]
            if history_warning:
                st.warning(history_warning)
            with st.container(border=True):
                st.markdown(inventory_pulse_markdown(recommendations, period_sales, settings))
            render_dashboard(period_sales, recommendations, forecast_detail, settings)
            st.subheader("Recommended stock plan")
            display_recommendation_table(recommendations, settings)

    elif active_view == "4 Report":
        st.subheader("Owner-friendly NLG report")
        analysis = st.session_state.get("analysis_result")
        if not analysis:
            st.info("Run the analysis first to generate the report.")
            if st.button("Go to setup"):
                st.session_state["active_view"] = "2 Setup"
                st.rerun()
        else:
            period_sales = analysis["period_sales"]
            recommendations = analysis["recommendations"]
            deterministic_report = analysis["deterministic_report"]
            settings = analysis["settings"]
            final_report = deterministic_report
            with st.container(border=True):
                st.markdown(inventory_pulse_markdown(recommendations, period_sales, settings))

            if not resolved_key:
                st.warning("Add a Gemini API key to generate the owner-facing report.")
            else:
                signature = gemini_report_signature(recommendations, deterministic_report, settings, gemini_model)
                cached_report = st.session_state.get("gemini_report")
                if cached_report and cached_report.get("signature") == signature:
                    final_report = cached_report["text"]
                else:
                    with st.spinner("Gemini is writing the owner-facing report..."):
                        gemini_text, gemini_error = try_generate_with_gemini(
                            gemini_report_prompt(recommendations, deterministic_report, settings),
                            resolved_key,
                            gemini_model,
                        )
                    if gemini_error:
                        st.warning(gemini_error)
                    elif gemini_text:
                        st.session_state["gemini_report"] = {
                            "signature": signature,
                            "text": gemini_text,
                        }
                        final_report = gemini_text

            with st.container(border=True):
                st.markdown(final_report)

            st.subheader("Ask Wizard of The Inventory")
            st.caption("Ask about stock-up priorities, fast movers, dead stock, overstock, risk, or a specific product.")
            question = st.text_input(
                "Inventory question",
                placeholder="e.g. What is selling fastest? Should I order more Bread Loaf?",
            )
            if not resolved_key:
                st.caption("Add a Gemini API key to ask Wizard questions.")
            if st.button("Ask Wizard", disabled=not bool(question.strip()) or not bool(resolved_key)):
                with st.spinner("Asking Wizard of The Inventory..."):
                    answer_text, answer_error = try_generate_with_gemini(
                        ask_stockwise_prompt(question, recommendations, period_sales, settings),
                        resolved_key,
                        gemini_model,
                    )
                if answer_error:
                    st.warning(answer_error)
                elif answer_text:
                    st.markdown(answer_text)

    elif active_view == "5 Export":
        st.subheader("Export")
        analysis = st.session_state.get("analysis_result")
        if not analysis:
            st.info("Run the analysis first to enable downloads.")
            if st.button("Go to setup"):
                st.session_state["active_view"] = "2 Setup"
                st.rerun()
        else:
            recommendations = analysis["recommendations"]
            forecast_detail = analysis["forecast_detail"]
            deterministic_report = analysis["deterministic_report"]
            settings = analysis["settings"]
            signature = gemini_report_signature(recommendations, deterministic_report, settings, gemini_model)
            cached_report = st.session_state.get("gemini_report")
            report_text = (
                cached_report["text"]
                if cached_report and cached_report.get("signature") == signature
                else deterministic_report
            )
            csv = recommendations.to_csv(index=False).encode("utf-8")
            detail_csv = forecast_detail.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Download stock plan CSV",
                data=csv,
                file_name="wizard_inventory_forecast.csv",
                mime="text/csv",
            )
            st.download_button(
                "Download period forecast CSV",
                data=detail_csv,
                file_name="wizard_inventory_period_forecast.csv",
                mime="text/csv",
            )
            st.download_button(
                "Download NLG report",
                data=report_text,
                file_name="wizard_inventory_nlg_report.md",
                mime="text/markdown",
            )


if __name__ == "__main__":
    main()

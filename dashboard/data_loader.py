"""Shared data loading, sidebar filtering, and KPI helpers for Streamlit dashboard."""

from __future__ import annotations

import json
from typing import Any
import numpy as np
import pandas as pd
import streamlit as st

from src.config import CANONICAL_CITIES, DATA_PROCESSED_DIR, WEEK1_START_STR
from src.customer_behavior import analyze_daytime_behavior_of_night_customers
from src.experiment import run_experiment_analysis
from src.forecasting import run_night_demand_forecast
from src.ingestion import load_raw_dataset
from src.questions import compute_all_12_questions_python

HOUR_BANDS_ORDER = [
    "00:00-03:59 (Night)",
    "04:00-09:59 (Morning)",
    "10:00-15:59 (Midday)",
    "16:00-19:59 (Evening)",
    "20:00-23:59 (Late Eve)",
]

COLOR_NIGHT = "#6366F1"
COLOR_DAY = "#F59E0B"
COLOR_TREAT = "#10B981"
COLOR_CTRL = "#64748B"
COLOR_LOSS = "#EF4444"
COLOR_POS = "#10B981"


@st.cache_data(show_spinner="Loading cleaned Zippto Night Owl datasets...")
def load_dashboard_bundle() -> dict[str, Any]:
    """Load processed datasets and precomputed statistical objects."""
    raw = load_raw_dataset()
    enriched = pd.read_parquet(DATA_PROCESSED_DIR / "orders_enriched.parquet")
    calendar = pd.read_parquet(DATA_PROCESSED_DIR / "store_night_calendar.parquet")
    orders_all = pd.read_parquet(DATA_PROCESSED_DIR / "orders_cleaned_all.parquet")
    refunds = pd.read_parquet(DATA_PROCESSED_DIR / "refunds.parquet")

    week1_start = pd.Timestamp(WEEK1_START_STR)
    calendar["week_num"] = (((pd.to_datetime(calendar["order_date_ist"]) - week1_start).dt.days) // 7) + 1

    with open(DATA_PROCESSED_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(DATA_PROCESSED_DIR / "questions_answers_python.json", "r", encoding="utf-8") as f:
        questions = json.load(f)

    exp_res = run_experiment_analysis(raw.customers, raw.experiment_assignment, enriched)
    behavior_res = analyze_daytime_behavior_of_night_customers(raw.customers, enriched)
    forecast_res = run_night_demand_forecast(enriched, holdout_days=14)

    sql_val = None
    sql_val_path = DATA_PROCESSED_DIR / "sql_vs_python_validation.csv"
    if sql_val_path.exists():
        sql_val = pd.read_csv(sql_val_path)

    return {
        "raw": raw,
        "enriched": enriched,
        "calendar": calendar,
        "orders_all": orders_all,
        "refunds": refunds,
        "audit": audit,
        "questions": questions,
        "experiment": exp_res,
        "behavior": behavior_res,
        "forecast": forecast_res,
        "sql_validation": sql_val,
    }


def render_sidebar_filters(bundle: dict[str, Any]) -> dict[str, Any]:
    """Render mandatory global filters in the sidebar and return filter state."""
    st.sidebar.header("Global Filters")

    scope_preset = st.sidebar.radio(
        "Time Window Preset",
        ["Since Night Launch (Weeks 9–16)", "All 16 Weeks (Weeks 1–16)", "Custom Week Range"],
        index=0,
        key="filter_scope_preset",
    )
    if scope_preset == "Since Night Launch (Weeks 9–16)":
        week_range = (9, 16)
    elif scope_preset == "All 16 Weeks (Weeks 1–16)":
        week_range = (1, 16)
    else:
        week_range = st.sidebar.slider("Week Range", 1, 16, (9, 16), key="filter_week_slider")

    cities = st.sidebar.multiselect(
        "City",
        options=CANONICAL_CITIES,
        default=CANONICAL_CITIES,
        key="filter_cities",
    )
    if not cities:
        cities = CANONICAL_CITIES

    hour_bands = st.sidebar.multiselect(
        "Hour Band (IST)",
        options=HOUR_BANDS_ORDER,
        default=HOUR_BANDS_ORDER,
        key="filter_hour_bands",
    )
    if not hour_bands:
        hour_bands = HOUR_BANDS_ORDER

    exp_groups = st.sidebar.multiselect(
        "Experiment Group",
        options=["free_delivery", "control"],
        default=["free_delivery", "control"],
        key="filter_exp_groups",
    )
    if not exp_groups:
        exp_groups = ["free_delivery", "control"]

    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Night = 00:00–04:00 IST | Launch = 28 Sep 2026 (Week 9) | "
        "All metrics computed dynamically from cleaned delivered orders."
    )

    return {
        "week_range": week_range,
        "cities": cities,
        "hour_bands": hour_bands,
        "exp_groups": exp_groups,
    }


def apply_filters(bundle: dict[str, Any], filters: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter enriched orders and store-night calendar consistently."""
    df = bundle["enriched"]
    cal = bundle["calendar"]
    w_min, w_max = filters["week_range"]

    mask = (
        df["city"].isin(filters["cities"])
        & df["hour_band"].isin(filters["hour_bands"])
        & df["week_num"].between(w_min, w_max)
        & df["experiment_group"].isin(filters["exp_groups"])
    )
    df_f = df.loc[mask].copy()

    cal_mask = cal["city"].isin(filters["cities"]) & cal["week_num"].between(w_min, w_max)
    cal_f = cal.loc[cal_mask].copy()
    return df_f, cal_f


def compute_dynamic_kpis(df_f: pd.DataFrame, cal_f: pd.DataFrame, filters: dict[str, Any]) -> dict[str, float]:
    """Compute all 10 required KPIs dynamically on the filtered slice."""
    n = len(df_f)
    if n == 0:
        return {
            "total_orders": 0,
            "gmv": 0.0,
            "net_gmv": 0.0,
            "aov": 0.0,
            "contribution_margin": 0.0,
            "margin_per_order": 0.0,
            "night_repeat_rate": 0.0,
            "on_time_pct": 0.0,
            "refund_rate": 0.0,
            "night_order_share": 0.0,
            "night_orders": 0,
        }

    gmv = float(df_f["gmv"].sum())
    net_gmv = float(df_f["net_gmv"].sum())
    refund_gmv = float(df_f["refund_gmv"].sum())
    aov = gmv / n

    include_night_band = "00:00-03:59 (Night)" in filters["hour_bands"]
    full_exp_selected = set(filters["exp_groups"]) == {"free_delivery", "control"}
    unalloc = float(cal_f["unallocated_zero_order_cost"].sum()) if (include_night_band and full_exp_selected) else 0.0

    cm = float(df_f["contribution_margin"].sum()) - unalloc
    cm_per_order = cm / n
    on_time_pct = float(100.0 * df_f["is_on_time"].mean())
    refund_rate = float(100.0 * refund_gmv / gmv) if gmv > 0 else 0.0

    night_df = df_f.loc[df_f["is_night"]]
    night_orders = len(night_df)
    night_share = float(100.0 * night_orders / n)
    if night_orders > 0:
        cust_counts = night_df.groupby("customer_id")["order_id"].count()
        night_repeat_rate = float(100.0 * (cust_counts >= 2).mean())
    else:
        night_repeat_rate = 0.0

    return {
        "total_orders": int(n),
        "gmv": gmv,
        "net_gmv": net_gmv,
        "aov": aov,
        "contribution_margin": cm,
        "margin_per_order": cm_per_order,
        "night_repeat_rate": night_repeat_rate,
        "on_time_pct": on_time_pct,
        "refund_rate": refund_rate,
        "night_order_share": night_share,
        "night_orders": int(night_orders),
    }


def render_kpi_grid(kpis: dict[str, float]) -> None:
    """Render all 10 required KPIs in a clean 2x5 metric grid."""
    r1 = st.columns(5)
    r1[0].metric("Total Orders", f"{kpis['total_orders']:,}")
    r1[1].metric("Gross GMV", f"₹{kpis['gmv'] / 1e6:,.2f}M", help=f"₹{kpis['gmv']:,.2f}")
    r1[2].metric("Net GMV", f"₹{kpis['net_gmv'] / 1e6:,.2f}M", help=f"₹{kpis['net_gmv']:,.2f}")
    r1[3].metric("AOV", f"₹{kpis['aov']:,.2f}")
    r1[4].metric("Night Order Share", f"{kpis['night_order_share']:.2f}%")

    r2 = st.columns(5)
    r2[0].metric("Contribution Margin", f"₹{kpis['contribution_margin'] / 1e6:,.2f}M", help=f"₹{kpis['contribution_margin']:,.2f}")
    r2[1].metric("Margin / Order", f"₹{kpis['margin_per_order']:,.2f}")
    r2[2].metric("Night Repeat Rate", f"{kpis['night_repeat_rate']:.2f}%")
    r2[3].metric("On-Time Delivery %", f"{kpis['on_time_pct']:.2f}%")
    r2[4].metric("Refund Rate", f"{kpis['refund_rate']:.2f}%")

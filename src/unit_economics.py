"""Unit economics and store-night calendar calculations for Zippto Night Owl."""

from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd

from src.config import LAST_DATE_STR, LAUNCH_TIMESTAMP_STR


def build_store_night_calendar(
    delivered_df: pd.DataFrame,
    stores_df: pd.DataFrame,
    cost_sheet: dict[str, Any],
) -> pd.DataFrame:
    """Build complete store-night calendar from launch (2026-09-28) to 2026-11-22.

    Every night-enabled store incurs `night_store_cost_per_store_per_night_inr`
    even on nights with zero orders.
    """
    night_stores = stores_df.loc[stores_df["night_enabled"], ["store_id", "city"]].copy()
    dates = pd.date_range(
        pd.Timestamp(LAUNCH_TIMESTAMP_STR).normalize(),
        pd.Timestamp(LAST_DATE_STR),
        freq="D",
    )
    calendar = (
        night_stores.assign(_k=1)
        .merge(pd.DataFrame({"order_date_ist": dates, "_k": 1}), on="_k")
        .drop(columns="_k")
    )

    night_orders = delivered_df.loc[delivered_df["since_launch"] & delivered_df["is_night"]]
    counts = (
        night_orders.groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(
            night_order_count=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
        )
    )
    calendar = calendar.merge(counts, on=["store_id", "order_date_ist"], how="left")
    calendar["night_order_count"] = calendar["night_order_count"].fillna(0).astype("int64")
    calendar["night_gmv"] = calendar["night_gmv"].fillna(0.0)
    calendar["night_net_gmv"] = calendar["night_net_gmv"].fillna(0.0)

    fixed_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    calendar["night_store_cost_inr"] = fixed_cost
    calendar["is_zero_order_night"] = calendar["night_order_count"] == 0
    calendar["allocated_cost_per_order"] = np.where(
        calendar["night_order_count"] > 0,
        fixed_cost / calendar["night_order_count"],
        0.0,
    )
    calendar["unallocated_zero_order_cost"] = np.where(
        calendar["is_zero_order_night"], fixed_cost, 0.0
    )
    return calendar


def enrich_orders_with_unit_economics(
    delivered_df: pd.DataFrame,
    stores_df: pd.DataFrame,
    rider_cost_df: pd.DataFrame,
    cost_sheet: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Attach net revenue, rider cost, packaging cost, store-night cost, and CM."""
    df = delivered_df.copy()
    calendar = build_store_night_calendar(df, stores_df, cost_sheet)

    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    fixed_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    df = df.merge(
        rider_cost_df.rename(columns={"hour": "hour_ist", "rider_cost_per_order": "rider_cost"}),
        on="hour_ist",
        how="left",
    )
    df["packaging_cost"] = pkg_cost
    df["goods_margin"] = gm_rate * (df["gmv"] - df["discount"])
    df["net_revenue"] = df["goods_margin"] + df["delivery_fee"]
    df["net_revenue_refund_adj"] = gm_rate * (df["net_gmv"] - df["discount"]) + df["delivery_fee"]

    # Join canonical store-night allocated cost (0 for day or pre-launch orders)
    df = df.merge(
        calendar[["store_id", "order_date_ist", "allocated_cost_per_order"]],
        on=["store_id", "order_date_ist"],
        how="left",
    )
    df["night_store_cost"] = np.where(
        df["since_launch"] & df["is_night"],
        df["allocated_cost_per_order"].fillna(0.0),
        0.0,
    )
    df = df.drop(columns=["allocated_cost_per_order"])

    # Hourly-slot fixed cost sensitivity: Rs 2,300 / 4 hours = Rs 575 per store-hour
    night_mask = df["since_launch"] & df["is_night"]
    store_hour_counts = (
        df.loc[night_mask]
        .groupby(["store_id", "order_date_ist", "hour_ist"])["order_id"]
        .transform("count")
    )
    df["night_store_cost_hourly_slot"] = 0.0
    df.loc[night_mask, "night_store_cost_hourly_slot"] = (fixed_night_cost / 4.0) / store_hour_counts

    df["total_variable_cost"] = df["rider_cost"] + df["packaging_cost"]
    df["total_cost"] = df["rider_cost"] + df["packaging_cost"] + df["night_store_cost"]
    df["contribution_margin"] = df["net_revenue"] - df["total_cost"]
    df["contribution_margin_refund_adj"] = df["net_revenue_refund_adj"] - df["total_cost"]
    df["contribution_margin_hourly_slot"] = (
        df["net_revenue"] - df["rider_cost"] - df["packaging_cost"] - df["night_store_cost_hourly_slot"]
    )
    df["unit_margin_before_store"] = df["net_revenue"] - df["total_variable_cost"]
    return df, calendar


def _agg_metrics(
    sub: pd.DataFrame,
    unallocated_store_cost: float = 0.0,
) -> dict[str, float]:
    n = len(sub)
    if n == 0:
        return {
            "orders": 0,
            "gmv": 0.0,
            "refund_gmv": 0.0,
            "net_gmv": 0.0,
            "discounts": 0.0,
            "delivery_fee": 0.0,
            "net_revenue": 0.0,
            "rider_cost": 0.0,
            "packaging_cost": 0.0,
            "night_store_cost": unallocated_store_cost,
            "total_cost": unallocated_store_cost,
            "contribution_margin": -unallocated_store_cost,
            "cm_per_order": 0.0,
            "aov": 0.0,
            "cm_refund_adj": -unallocated_store_cost,
            "cm_per_order_refund_adj": 0.0,
        }
    gmv = float(sub["gmv"].sum())
    refund_gmv = float(sub["refund_gmv"].sum())
    net_gmv = float(sub["net_gmv"].sum())
    discounts = float(sub["discount"].sum())
    delivery_fee = float(sub["delivery_fee"].sum())
    net_rev = float(sub["net_revenue"].sum())
    rider = float(sub["rider_cost"].sum())
    pkg = float(sub["packaging_cost"].sum())
    store = float(sub["night_store_cost"].sum()) + float(unallocated_store_cost)
    tot_cost = rider + pkg + store
    cm = net_rev - tot_cost
    cm_ref_adj = float(sub["net_revenue_refund_adj"].sum()) - tot_cost
    return {
        "orders": int(n),
        "gmv": gmv,
        "refund_gmv": refund_gmv,
        "net_gmv": net_gmv,
        "discounts": discounts,
        "delivery_fee": delivery_fee,
        "net_revenue": net_rev,
        "rider_cost": rider,
        "packaging_cost": pkg,
        "night_store_cost": store,
        "total_cost": tot_cost,
        "contribution_margin": cm,
        "cm_per_order": cm / n,
        "aov": gmv / n,
        "net_rev_per_order": net_rev / n,
        "rider_cost_per_order": rider / n,
        "packaging_cost_per_order": pkg / n,
        "store_cost_per_order": store / n,
        "cm_refund_adj": cm_ref_adj,
        "cm_per_order_refund_adj": cm_ref_adj / n,
    }


def compute_unit_economics_tables(
    enriched_df: pd.DataFrame,
    calendar_df: pd.DataFrame,
    since_launch_only: bool = True,
) -> dict[str, Any]:
    """Produce full suite of unit economics summary tables."""
    df = enriched_df.loc[enriched_df["since_launch"]] if since_launch_only else enriched_df
    unalloc_total = float(calendar_df["unallocated_zero_order_cost"].sum()) if since_launch_only else float(calendar_df["unallocated_zero_order_cost"].sum())

    overall = _agg_metrics(df, unallocated_store_cost=unalloc_total)

    # Night vs Day
    night_day_rows = []
    for is_n, label in [(True, "Night (00:00-04:00)"), (False, "Day (04:00-24:00)")]:
        sub = df.loc[df["is_night"] == is_n]
        u_cost = unalloc_total if is_n else 0.0
        row = _agg_metrics(sub, unallocated_store_cost=u_cost)
        row["period"] = label
        row["is_night"] = is_n
        night_day_rows.append(row)
    night_vs_day = pd.DataFrame(night_day_rows)

    # City-wise (All, Night, Day)
    unalloc_by_city = calendar_df.groupby("city")["unallocated_zero_order_cost"].sum().to_dict()
    city_rows = []
    for city, grp in df.groupby("city"):
        row = _agg_metrics(grp, unallocated_store_cost=unalloc_by_city.get(city, 0.0))
        row["city"] = city
        city_rows.append(row)
    city_overall = pd.DataFrame(city_rows).sort_values("contribution_margin", ascending=False)

    city_night_rows = []
    for city, grp in df.loc[df["is_night"]].groupby("city"):
        row = _agg_metrics(grp, unallocated_store_cost=unalloc_by_city.get(city, 0.0))
        row["city"] = city
        city_night_rows.append(row)
    city_night = pd.DataFrame(city_night_rows).sort_values("cm_per_order", ascending=True)

    # Hour-wise (0..23)
    hour_rows = []
    for hr, grp in df.groupby("hour_ist"):
        row = _agg_metrics(grp, unallocated_store_cost=0.0)
        row["hour_ist"] = int(hr)
        row["is_night"] = bool(hr < 4)
        row["cm_hourly_slot"] = float(grp["contribution_margin_hourly_slot"].sum())
        row["cm_per_order_hourly_slot"] = float(grp["contribution_margin_hourly_slot"].mean())
        hour_rows.append(row)
    hourly = pd.DataFrame(hour_rows).sort_values("hour_ist")

    # Week-wise Night vs Day
    week_rows = []
    for (wk, is_n), grp in df.groupby(["week_num", "is_night"]):
        row = _agg_metrics(grp, unallocated_store_cost=0.0)
        row["week_num"] = int(wk)
        row["period"] = "Night" if is_n else "Day"
        week_rows.append(row)
    weekly = pd.DataFrame(week_rows).sort_values(["week_num", "period"])

    return {
        "overall": overall,
        "night_vs_day": night_vs_day,
        "city_overall": city_overall,
        "city_night": city_night,
        "hourly": hourly,
        "weekly": weekly,
        "calendar_summary": {
            "total_store_nights": int(len(calendar_df)),
            "zero_order_store_nights": int(calendar_df["is_zero_order_night"].sum()),
            "total_night_store_cost_inr": float(calendar_df["night_store_cost_inr"].sum()),
            "unallocated_zero_order_cost_inr": unalloc_total,
            "min_orders_per_store_night": int(calendar_df["night_order_count"].min()),
            "max_orders_per_store_night": int(calendar_df["night_order_count"].max()),
            "mean_orders_per_store_night": float(calendar_df["night_order_count"].mean()),
        },
    }

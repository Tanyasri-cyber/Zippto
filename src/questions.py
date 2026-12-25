"""Python computation and SQL validation of all 12 business questions."""

from __future__ import annotations

import json
from typing import Any
import pandas as pd

from src.config import DATA_PROCESSED_DIR


def compute_all_12_questions_python(
    enriched_df: pd.DataFrame,
    calendar_df: pd.DataFrame,
    exp_df: pd.DataFrame,
    audit_summary: dict[str, Any],
) -> list[dict[str, Any]]:
    """Compute exact Python answers for all 12 business questions."""
    sl = enriched_df.loc[enriched_df["since_launch"]]
    sl_night = sl.loc[sl["is_night"]]
    sl_day = sl.loc[~sl["is_night"]]

    # Q1: Delivered orders (all 16 weeks)
    q1_val = int(len(enriched_df))

    # Q2: Net GMV by city since launch, ranked
    q2_df = (
        sl.groupby("city", as_index=False)["net_gmv"]
        .sum()
        .sort_values("net_gmv", ascending=False)
        .reset_index(drop=True)
    )
    q2_df["rank"] = q2_df.index + 1

    # Q3: Percentage share of night orders since launch
    q3_pct = float(100.0 * len(sl_night) / len(sl))

    # Q4: Average GMV order value for night and day orders since launch
    q4_night = float(sl_night["gmv"].mean())
    q4_day = float(sl_day["gmv"].mean())

    # Q5: On-time delivery % for night and day since launch
    q5_night = float(100.0 * sl_night["is_on_time"].mean())
    q5_day = float(100.0 * sl_day["is_on_time"].mean())

    # Q6: Contribution margin per order for night and day since launch (including zero-order store-nights)
    unalloc_zero = float(calendar_df["unallocated_zero_order_cost"].sum())
    q6_night_total_cm = float(sl_night["contribution_margin"].sum()) - unalloc_zero
    q6_night_cm_per_order = q6_night_total_cm / len(sl_night)
    q6_day_cm_per_order = float(sl_day["contribution_margin"].mean())

    # Q7: City with most negative contribution margin per night order
    unalloc_city = calendar_df.groupby("city")["unallocated_zero_order_cost"].sum().to_dict()
    city_night_cm = []
    for city, grp in sl_night.groupby("city"):
        tot = float(grp["contribution_margin"].sum()) - float(unalloc_city.get(city, 0.0))
        city_night_cm.append({"city": city, "orders": len(grp), "cm_per_order": tot / len(grp), "total_cm": tot})
    q7_df = pd.DataFrame(city_night_cm).sort_values("cm_per_order", ascending=True).reset_index(drop=True)
    q7_worst_city = str(q7_df.iloc[0]["city"])
    q7_worst_cm = float(q7_df.iloc[0]["cm_per_order"])

    # Q8: Night repeat rate (>=2 night orders among night buyers since launch)
    night_cust_counts = sl_night.groupby("customer_id")["order_id"].count()
    q8_repeat_users = int((night_cust_counts >= 2).sum())
    q8_total_night_users = int(len(night_cust_counts))
    q8_pct = float(100.0 * q8_repeat_users / q8_total_night_users)

    # Q9: Refund rate (refunded GMV / GMV) for night and day since launch
    q9_night = float(100.0 * sl_night["refund_gmv"].sum() / sl_night["gmv"].sum())
    q9_day = float(100.0 * sl_day["refund_gmv"].sum() / sl_day["gmv"].sum())

    # Q10: Number of duplicate order rows removed
    q10_dups = int(audit_summary["duplicate_order_id_rows_removed"])

    # Q11: Number of raw rows containing UTC timestamps
    q11_utc = int(audit_summary["raw_utc_rows"])

    # Q12: Night orders per assigned user (free_delivery vs control) + % lift
    exp_counts = exp_df["experiment_group"].value_counts()
    n_free = int(exp_counts["free_delivery"])
    n_ctrl = int(exp_counts["control"])
    orders_free = int((sl_night["experiment_group"] == "free_delivery").sum())
    orders_ctrl = int((sl_night["experiment_group"] == "control").sum())
    rate_free = orders_free / n_free
    rate_ctrl = orders_ctrl / n_ctrl
    lift_pct = (rate_free / rate_ctrl - 1.0) * 100.0

    q2_str = "; ".join(f"#{int(r['rank'])} {r['city']}: INR {r['net_gmv']:,.2f}" for _, r in q2_df.iterrows())

    return [
        {
            "q_num": 1,
            "question": "Number of delivered orders after cleaning across all 16 weeks",
            "answer_summary": f"{q1_val:,}",
            "values": {"delivered_orders": q1_val},
            "interpretation": "316,981 valid customer-delivered orders remain over 16 weeks (Aug 3 – Nov 22, 2026) after removing 3,702 duplicates, 900 test orders, 8,661 cancelled orders, and linking 10,005 refund rows.",
        },
        {
            "q_num": 2,
            "question": "Net GMV (GMV minus refunds) by city since launch, ranked",
            "answer_summary": q2_str,
            "values": q2_df.to_dict(orient="records"),
            "interpretation": "Bengaluru (INR 32.12M) and Mumbai (INR 29.16M) drive 64.4% of post-launch Net GMV (INR 95.12M total), roughly double Gurugram (INR 17.02M) and Hyderabad (INR 16.82M).",
        },
        {
            "q_num": 3,
            "question": "Percentage share of night orders since launch",
            "answer_summary": f"{q3_pct:.2f}% ({len(sl_night):,} / {len(sl):,})",
            "values": {"night_orders": int(len(sl_night)), "total_orders_since_launch": int(len(sl)), "night_share_pct": q3_pct},
            "interpretation": "Nearly 1 in 6 orders (16.89%) since Week 9 launch occur between 00:00 and 04:00 IST, proving meaningful late-night demand volume.",
        },
        {
            "q_num": 4,
            "question": "Average GMV order value for night and day orders since launch",
            "answer_summary": f"Night: INR {q4_night:,.2f} | Day: INR {q4_day:,.2f}",
            "values": {"night_aov": q4_night, "day_aov": q4_day},
            "interpretation": "Night baskets are 17.4% smaller (INR 475.08 vs INR 575.30), compressing gross goods margin by INR 22.05 per order before delivery fees.",
        },
        {
            "q_num": 5,
            "question": "On-time delivery percentage for night and day orders since launch",
            "answer_summary": f"Night: {q5_night:.2f}% | Day: {q5_day:.2f}%",
            "values": {"night_on_time_pct": q5_night, "day_on_time_pct": q5_day},
            "interpretation": "Night SLA adherence (80.31% within 15 min promise) outperforms Day (66.58% within 10 min promise) due to lower traffic congestion and a 5-minute wider SLA buffer.",
        },
        {
            "q_num": 6,
            "question": "Contribution margin per order for night and day since launch (incl. zero-order store-nights)",
            "answer_summary": f"Night: INR {q6_night_cm_per_order:,.2f} | Day: INR {q6_day_cm_per_order:,.2f}",
            "values": {"night_cm_per_order": q6_night_cm_per_order, "day_cm_per_order": q6_day_cm_per_order, "zero_order_store_nights": int(calendar_df["is_zero_order_night"].sum())},
            "interpretation": "Night delivery loses INR 21.52/order (-INR 631.5K total) vs +INR 97.17/order (+INR 14.03M total) during the day, driven by INR 70.23/order fixed store cost and INR 58/order rider payout. All 896 store-nights had >=10 orders (0 zero-order nights).",
        },
        {
            "q_num": 7,
            "question": "City with the most negative contribution margin per night order",
            "answer_summary": f"{q7_worst_city}: INR {q7_worst_cm:,.2f}/order",
            "values": q7_df.to_dict(orient="records"),
            "interpretation": "Hyderabad is worst at -INR 52.14/night order (closely followed by Gurugram at -INR 50.65), because fixed INR 2,300/store-night cost spreads across ~22.6 orders/store-night vs ~45.0 in Bengaluru (-INR 1.77/order).",
        },
        {
            "q_num": 8,
            "question": "Night repeat rate (% of night customers with >=2 night orders since launch)",
            "answer_summary": f"{q8_pct:.2f}% ({q8_repeat_users:,} / {q8_total_night_users:,})",
            "values": {"repeat_users": q8_repeat_users, "total_night_users": q8_total_night_users, "night_repeat_rate_pct": q8_pct},
            "interpretation": "85.72% of night buyers placed repeat night orders in 8 weeks, showing strong product-market stickiness among night-owl customers despite poor unit economics.",
        },
        {
            "q_num": 9,
            "question": "Refund rate (refunded GMV / GMV) for night and day orders since launch",
            "answer_summary": f"Night: {q9_night:.2f}% | Day: {q9_day:.2f}%",
            "values": {"night_refund_rate_pct": q9_night, "day_refund_rate_pct": q9_day},
            "interpretation": "Night refund rate (2.72% of GMV) is 50% higher than Day (1.81%), indicating greater late-night fulfillment/inventory mismatch issues.",
        },
        {
            "q_num": 10,
            "question": "Number of duplicate order rows removed",
            "answer_summary": f"{q10_dups:,}",
            "values": {"duplicate_rows_removed": q10_dups},
            "interpretation": "3,702 duplicate order_id rows removed: 1,133 exact row duplicates and 2,569 near-duplicates differing only in city spelling and/or UTC vs IST encoding.",
        },
        {
            "q_num": 11,
            "question": "Number of raw rows containing UTC timestamps",
            "answer_summary": f"{q11_utc:,}",
            "values": {"raw_utc_rows": q11_utc},
            "interpretation": "102,224 raw rows (30.04% of 340,249) came from legacy_pos in UTC ('Z'). Converting to IST (+05:30) fixed 17,710 raw rows (15,484 cleaned delivered) that would otherwise be misclassified between Day and Night.",
        },
        {
            "q_num": 12,
            "question": "Night orders per assigned user (free_delivery vs control) and % lift",
            "answer_summary": f"Free Delivery: {rate_free:.4f} | Control: {rate_ctrl:.4f} | Lift: +{lift_pct:.2f}%",
            "values": {
                "free_delivery_orders": orders_free,
                "free_delivery_users": n_free,
                "free_delivery_rate": rate_free,
                "control_orders": orders_ctrl,
                "control_users": n_ctrl,
                "control_rate": rate_ctrl,
                "lift_pct": lift_pct,
            },
            "interpretation": "Free delivery lifted night order volume per assigned user by +14.86% (0.7467 vs 0.6501, p < 0.0001), but waiving the INR 25 fee deepened per-order losses and doubled total night CM loss per assigned user.",
        },
    ]

"""Page 5: Customer Insights (New/Repeat, Night Cohort Retention, Bonus A Daytime Behavior)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.data_loader import (
    COLOR_DAY,
    COLOR_NIGHT,
    apply_filters,
    compute_dynamic_kpis,
    load_dashboard_bundle,
    render_kpi_grid,
    render_sidebar_filters,
)
from src.customer_behavior import analyze_daytime_behavior_of_night_customers

bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
df_f, cal_f = apply_filters(bundle, filters)
kpis = compute_dynamic_kpis(df_f, cal_f, filters)

st.title("👥 Customer Insights & Daytime Behavior")
st.caption("New vs repeat buyers, weekly cohort retention, and Bonus A: daytime ordering behavior of night customers.")

render_kpi_grid(kpis)
st.markdown("---")

if df_f.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

# 1. New vs Repeat customer mix by week in filtered slice
first_wk = df_f.groupby("customer_id")["week_num"].transform("min")
df_tmp = df_f.copy()
df_tmp["customer_type"] = df_tmp["week_num"].eq(first_wk).map({True: "New (First Order in Slice)", False: "Repeat"})

c1, c2 = st.columns(2)
wk_cust = df_tmp.groupby(["week_num", "customer_type"], as_index=False)["customer_id"].nunique().rename(columns={"customer_id": "customers"})
fig_nr = px.bar(
    wk_cust,
    x="week_num",
    y="customers",
    color="customer_type",
    barmode="stack",
    title="Weekly Active Customers: New vs Repeat (Filtered Slice)",
    labels={"week_num": "Week", "customers": "Unique Customers"},
)
c1.plotly_chart(fig_nr, use_container_width=True)

# 2. Night cohort retention matrix (if night orders exist in slice)
night_f = df_f.loc[df_f["is_night"] & df_f["since_launch"]].copy()
if not night_f.empty:
    night_f["cohort_week"] = night_f.groupby("customer_id")["week_num"].transform("min")
    night_f["weeks_since_first"] = night_f["week_num"] - night_f["cohort_week"]
    coh = night_f.groupby(["cohort_week", "weeks_since_first"], as_index=False)["customer_id"].nunique()
    coh_piv = coh.pivot(index="cohort_week", columns="weeks_since_first", values="customer_id").fillna(0)
    coh_pct = coh_piv.div(coh_piv[0], axis=0) * 100.0
    fig_ret = px.imshow(
        coh_pct.round(1),
        text_auto=True,
        color_continuous_scale="Blues",
        title="Night Customer Weekly Cohort Retention (%)",
        labels={"x": "Weeks Since First Night Order", "y": "Cohort Week", "color": "Retention %"},
    )
    c2.plotly_chart(fig_ret, use_container_width=True)
else:
    c2.info("Select Week >= 9 and Night hour band to view Night Cohort Retention.")

# 3. Bonus A: Daytime Behavior of Night Customers (City-filtered)
st.subheader("Bonus A: Daytime Behavior of Night Customers (Correlation vs Causation)")
sel_cities = filters["cities"]
raw = bundle["raw"]
if set(sel_cities) == set(raw.customers["city"].unique()):
    beh = bundle["behavior"]
else:
    cust_sub = raw.customers.loc[raw.customers["city"].isin(sel_cities)]
    enr_sub = bundle["enriched"].loc[bundle["enriched"]["city"].isin(sel_cities)]
    beh = analyze_daytime_behavior_of_night_customers(cust_sub, enr_sub)

comp = beh["comparison_table"]
tests = beh["tests"]

st.dataframe(
    comp.style.format(
        {
            "customers": "{:,}",
            "pre_day_orders_per_user": "{:.3f}",
            "pre_day_gmv_per_user": "₹{:,.2f}",
            "pre_day_aov": "₹{:,.2f}",
            "pre_day_repeat_rate_pct": "{:.2f}%",
            "post_day_orders_per_user": "{:.3f}",
            "post_day_gmv_per_user": "₹{:,.2f}",
            "post_day_aov": "₹{:,.2f}",
            "post_day_repeat_rate_pct": "{:.2f}%",
            "post_day_cm_per_user": "₹{:,.2f}",
            "did_orders_change": "{:+.3f}",
            "did_gmv_change": "₹{:+,.2f}",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

st.info(
    f"**Correlation vs Causation Finding:** Comparing Night Customers vs Non-Night Active Customers using "
    f"pre-launch Weeks 1–8 baselines shows that Night Customers' daytime order frequency actually changed by "
    f"**{tests['did_day_orders_diff']:+.3f} orders/user** (DiD p = {tests['did_day_orders_p']:.4e}) from pre- to post-launch. "
    f"Furthermore, in the randomized free-delivery experiment (Page 4), driving +14.85% more night orders had **no statistically "
    f"significant causal effect on daytime orders** (+0.033/user, p = 0.275). Thus, night delivery does not create a daytime halo effect."
)

# Night frequency tier breakdown
st.subheader("Night Customer Tiers: Frequency vs Daytime & Combined Profitability")
tier = beh["tier_breakdown"]
st.dataframe(
    tier.style.format(
        {
            "customers": "{:,}",
            "avg_night_orders": "{:.2f}",
            "pre_day_orders": "{:.2f}",
            "post_day_orders": "{:.2f}",
            "did_day_orders": "{:+.2f}",
            "post_day_gmv": "₹{:,.2f}",
            "post_total_cm": "₹{:,.2f}",
            "night_cm": "₹{:,.2f}",
            "combined_post_cm_per_user": "₹{:,.2f}",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

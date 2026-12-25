"""Page 5: Customer Insights (New/Repeat, Night Cohort Retention, Bonus A Daytime Behavior)."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from dashboard.data_loader import (
    apply_filters,
    compute_dynamic_kpis,
    load_dashboard_bundle,
    render_kpi_grid,
    render_sidebar_filters,
)
from dashboard.theme import PALETTE, inject_theme_css, render_callout, render_page_hero, style_plotly
from src.customer_behavior import analyze_daytime_behavior_of_night_customers

inject_theme_css()
bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
df_f, cal_f = apply_filters(bundle, filters)
kpis = compute_dynamic_kpis(df_f, cal_f, filters)

render_page_hero(
    "👥 Customer Insights & Daytime Behavior",
    "New vs repeat customer mix, weekly night cohort retention, and Bonus A: daytime behavior of night customers.",
    filters,
)
render_kpi_grid(kpis)

if df_f.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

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
    color_discrete_map={"New (First Order in Slice)": PALETTE["accent"], "Repeat": PALETTE["night"]},
    title="Weekly Active Customers: New vs Repeat (Filtered Slice)",
    labels={"week_num": "Week", "customers": "Unique Customers"},
)
c1.plotly_chart(style_plotly(fig_nr), use_container_width=True)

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
        color_continuous_scale="PuBu",
        title="Night Customer Weekly Cohort Retention (%)",
        labels={"x": "Weeks Since First Night Order", "y": "Cohort Week", "color": "Retention %"},
    )
    c2.plotly_chart(style_plotly(fig_ret, show_legend=False), use_container_width=True)
else:
    c2.info("Select Week >= 9 and Night hour band to view Night Cohort Retention.")

st.markdown('<div class="section-title">Bonus A: Daytime Behavior of Night Customers (Correlation vs Causation)</div>', unsafe_allow_html=True)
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

render_callout(
    f"<strong>Correlation vs Causation Finding:</strong> Pre-launch Weeks 1–8 baselines show Night Customers' daytime order frequency changed by "
    f"<strong>{tests['did_day_orders_diff']:+.3f} orders/user</strong> (DiD p = {tests['did_day_orders_p']:.4e}) relative to Non-Night Active users. "
    f"Furthermore, in the randomized free-delivery experiment (Page 4), driving +14.85% more night orders had <strong>no statistically "
    f"significant causal effect on daytime orders</strong> (+0.033/user, p = 0.275). Night delivery does not generate a daytime halo effect.",
    variant="info",
)

st.markdown('<div class="section-title">Night Customer Tiers: Frequency vs Daytime & Combined Profitability</div>', unsafe_allow_html=True)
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

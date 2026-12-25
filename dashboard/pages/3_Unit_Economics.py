"""Page 3: Unit Economics."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.data_loader import (
    COLOR_LOSS,
    COLOR_POS,
    apply_filters,
    compute_dynamic_kpis,
    load_dashboard_bundle,
    render_kpi_grid,
    render_sidebar_filters,
)
from dashboard.theme import PALETTE, inject_theme_css, render_callout, render_page_hero, style_plotly

inject_theme_css()
bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
df_f, cal_f = apply_filters(bundle, filters)
kpis = compute_dynamic_kpis(df_f, cal_f, filters)

render_page_hero(
    "💰 Unit Economics & Cost Breakdown",
    "Net Revenue = 22% × (GMV − Discount) + Delivery Fee | Contribution Margin = Net Revenue − Rider − Packaging (₹7) − Store-Night Fixed Cost (₹2,300/night).",
    filters,
)
render_kpi_grid(kpis)

if df_f.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

c1, c2 = st.columns(2)
night_sub = df_f.loc[df_f["is_night"]]

if not night_sub.empty:
    n_rev = night_sub["net_revenue"].mean()
    n_rid = night_sub["rider_cost"].mean()
    n_pkg = night_sub["packaging_cost"].mean()
    n_sto = night_sub["night_store_cost"].mean()
    n_cm = n_rev - n_rid - n_pkg - n_sto
    fig_wf = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=["relative", "relative", "relative", "relative", "total"],
            x=["Net Revenue", "Rider Cost", "Packaging", "Store-Night Cost", "Contribution Margin"],
            y=[n_rev, -n_rid, -n_pkg, -n_sto, n_cm],
            text=[f"₹{n_rev:.2f}", f"-₹{n_rid:.2f}", f"-₹{n_pkg:.2f}", f"-₹{n_sto:.2f}", f"₹{n_cm:.2f}"],
            textposition="outside",
            connector={"line": {"color": "rgba(148,163,184,0.35)"}},
            decreasing={"marker": {"color": COLOR_LOSS}},
            increasing={"marker": {"color": COLOR_POS}},
            totals={"marker": {"color": COLOR_LOSS if n_cm < 0 else COLOR_POS}},
        )
    )
    fig_wf.update_layout(title="Night Order Unit Economics Waterfall (INR / Order)")
    c1.plotly_chart(style_plotly(fig_wf, show_legend=False), use_container_width=True)
else:
    c1.info("No Night orders in the current filter selection for the Night waterfall.")

city_ue = (
    df_f.groupby(["city", "period"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        night_store_cost=("night_store_cost", "sum"),
        total_cm=("contribution_margin", "sum"),
        cm_per_order=("contribution_margin", "mean"),
    )
)
fig_city_cm = px.bar(
    city_ue,
    x="city",
    y="cm_per_order",
    color="period",
    barmode="group",
    color_discrete_map={"Night": PALETTE["night"], "Day": PALETTE["day"]},
    text_auto=".2f",
    title="Contribution Margin per Order by City & Period (INR)",
    labels={"cm_per_order": "CM / Order (INR)", "city": "City"},
)
fig_city_cm.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
c2.plotly_chart(style_plotly(fig_city_cm), use_container_width=True)

st.markdown('<div class="section-title">Hour-Wise Profitability (IST)</div>', unsafe_allow_html=True)
hr_ue = (
    df_f.groupby("hour_ist", as_index=False)
    .agg(
        orders=("order_id", "count"),
        aov=("gmv", "mean"),
        net_rev_per_order=("net_revenue", "mean"),
        rider_per_order=("rider_cost", "mean"),
        store_per_order=("night_store_cost", "mean"),
        cm_per_order=("contribution_margin", "mean"),
        total_cm=("contribution_margin", "sum"),
        cm_per_order_hourly_slot=("contribution_margin_hourly_slot", "mean"),
    )
    .sort_values("hour_ist")
)
hr_ue["Status"] = hr_ue["cm_per_order"].apply(lambda v: "Margin Positive" if v >= 0 else "Margin Negative")
fig_hr_cm = px.bar(
    hr_ue,
    x="hour_ist",
    y="total_cm",
    color="Status",
    color_discrete_map={"Margin Positive": COLOR_POS, "Margin Negative": COLOR_LOSS},
    title="Total Contribution Margin by Hour of Day (INR)",
    labels={"hour_ist": "Hour (IST)", "total_cm": "Total Contribution Margin (INR)"},
)
fig_hr_cm.update_xaxes(dtick=1)
st.plotly_chart(style_plotly(fig_hr_cm, height=370), use_container_width=True)

if not cal_f.empty:
    st.markdown('<div class="section-title">Store-Night Fixed Cost Calendar & City Economics</div>', unsafe_allow_html=True)
    cal_city = (
        cal_f.groupby("city", as_index=False)
        .agg(
            store_nights=("store_id", "count"),
            zero_order_nights=("is_zero_order_night", "sum"),
            total_night_orders=("night_order_count", "sum"),
            avg_orders_per_store_night=("night_order_count", "mean"),
            total_store_cost=("night_store_cost_inr", "sum"),
            unallocated_zero_cost=("unallocated_zero_order_cost", "sum"),
        )
    )
    cal_city["implied_store_cost_per_order"] = cal_city["total_store_cost"] / cal_city["total_night_orders"].clip(lower=1)
    st.dataframe(
        cal_city.style.format(
            {
                "store_nights": "{:,}",
                "zero_order_nights": "{:,}",
                "total_night_orders": "{:,}",
                "avg_orders_per_store_night": "{:.2f}",
                "total_store_cost": "₹{:,.2f}",
                "unallocated_zero_cost": "₹{:,.2f}",
                "implied_store_cost_per_order": "₹{:,.2f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

st.markdown('<div class="section-title">Detailed City & Period Revenue / Cost Table</div>', unsafe_allow_html=True)
st.dataframe(
    city_ue.style.format(
        {
            "orders": "{:,}",
            "net_revenue": "₹{:,.2f}",
            "rider_cost": "₹{:,.2f}",
            "packaging_cost": "₹{:,.2f}",
            "night_store_cost": "₹{:,.2f}",
            "total_cm": "₹{:,.2f}",
            "cm_per_order": "₹{:,.2f}",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

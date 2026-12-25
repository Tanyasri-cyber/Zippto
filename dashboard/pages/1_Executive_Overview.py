"""Page 1: Executive Overview."""

from __future__ import annotations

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
from dashboard.theme import inject_theme_css, render_callout, render_page_hero, style_plotly

inject_theme_css()
bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
df_f, cal_f = apply_filters(bundle, filters)
kpis = compute_dynamic_kpis(df_f, cal_f, filters)

render_page_hero(
    "📊 Executive Overview",
    "Overall Zippto Night Owl business performance, Night vs Day unit economics, and weekly growth trajectory.",
    filters,
)
render_kpi_grid(kpis)

if df_f.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

render_callout(
    "<strong>CFO Strategic Signal:</strong> Night delivery (00:00–04:00 IST) shows strong repeat demand (<strong>85.72%</strong>) "
    "and SLA performance (<strong>80.31%</strong>), but loses <strong>₹21.52/order</strong> overall. "
    "Eliminating free delivery turns <strong>Bengaluru (+₹10.58/order)</strong> and <strong>Mumbai (+₹4.31/order)</strong> profitable in Control, "
    "while <strong>Hyderabad (-₹52.14)</strong> and <strong>Gurugram (-₹50.65)</strong> drive 83.8% of night losses.",
    variant="info",
)

col1, col2 = st.columns(2)

wk_agg = (
    df_f.groupby(["week_num", "period"], as_index=False)
    .agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"), cm=("contribution_margin", "sum"))
    .sort_values("week_num")
)
fig_orders = px.bar(
    wk_agg,
    x="week_num",
    y="orders",
    color="period",
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    barmode="stack",
    title="Weekly Delivered Orders (Night vs Day)",
    labels={"week_num": "Week (W9 = Night Launch)", "orders": "Delivered Orders", "period": "Period"},
)
fig_orders.add_vline(x=8.5, line_dash="dash", line_color="#94A3B8", annotation_text="Night Launch (W9)")
col1.plotly_chart(style_plotly(fig_orders), use_container_width=True)

fig_rev = px.line(
    wk_agg,
    x="week_num",
    y="net_gmv",
    color="period",
    markers=True,
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    title="Weekly Net GMV Trend (INR)",
    labels={"week_num": "Week", "net_gmv": "Net GMV (INR)", "period": "Period"},
)
fig_rev.add_vline(x=8.5, line_dash="dash", line_color="#94A3B8")
col2.plotly_chart(style_plotly(fig_rev), use_container_width=True)

st.markdown('<div class="section-title">Night vs Day Performance Summary (Filtered Slice)</div>', unsafe_allow_html=True)
nv_df = (
    df_f.groupby("period", as_index=False)
    .agg(
        Orders=("order_id", "count"),
        Gross_GMV=("gmv", "sum"),
        Net_GMV=("net_gmv", "sum"),
        AOV=("gmv", "mean"),
        On_Time_Pct=("is_on_time", lambda s: 100.0 * s.mean()),
        Refund_Rate_Pct=("refund_gmv", lambda s: 0.0),
        Net_Revenue=("net_revenue", "sum"),
        Total_CM=("contribution_margin", "sum"),
        CM_per_Order=("contribution_margin", "mean"),
    )
)
for idx, row in nv_df.iterrows():
    sub = df_f.loc[df_f["period"] == row["period"]]
    nv_df.loc[idx, "Refund_Rate_Pct"] = 100.0 * sub["refund_gmv"].sum() / sub["gmv"].sum()

st.dataframe(
    nv_df.style.format(
        {
            "Orders": "{:,}",
            "Gross_GMV": "₹{:,.2f}",
            "Net_GMV": "₹{:,.2f}",
            "AOV": "₹{:,.2f}",
            "On_Time_Pct": "{:.2f}%",
            "Refund_Rate_Pct": "{:.2f}%",
            "Net_Revenue": "₹{:,.2f}",
            "Total_CM": "₹{:,.2f}",
            "CM_per_Order": "₹{:,.2f}",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

city_agg = (
    df_f.groupby(["city", "period"], as_index=False)
    .agg(net_gmv=("net_gmv", "sum"), orders=("order_id", "count"), cm=("contribution_margin", "sum"))
)
fig_city = px.bar(
    city_agg,
    x="city",
    y="net_gmv",
    color="period",
    barmode="group",
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    title="Net GMV by City and Period (INR)",
    labels={"net_gmv": "Net GMV (INR)", "city": "City", "period": "Period"},
)
st.plotly_chart(style_plotly(fig_city, height=360), use_container_width=True)

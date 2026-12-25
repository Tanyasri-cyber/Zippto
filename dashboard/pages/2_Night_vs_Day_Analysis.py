"""Page 2: Night vs Day Analysis."""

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
from dashboard.theme import inject_theme_css, render_page_hero, style_plotly

inject_theme_css()
bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
df_f, cal_f = apply_filters(bundle, filters)
kpis = compute_dynamic_kpis(df_f, cal_f, filters)

render_page_hero(
    "🌙 Night vs Day Analysis",
    "Order distribution, hourly demand shape, AOV compression, SLA adherence, and repeat frequency.",
    filters,
)
render_kpi_grid(kpis)

if df_f.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

hr_agg = (
    df_f.groupby(["hour_ist", "period"], as_index=False)
    .agg(
        orders=("order_id", "count"),
        aov=("gmv", "mean"),
        on_time_pct=("is_on_time", lambda s: 100.0 * s.mean()),
    )
    .sort_values("hour_ist")
)

c1, c2 = st.columns(2)
fig_hr = px.bar(
    hr_agg,
    x="hour_ist",
    y="orders",
    color="period",
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    title="Hourly Order Demand Profile (IST)",
    labels={"hour_ist": "Hour of Day (IST)", "orders": "Delivered Orders"},
)
fig_hr.update_xaxes(dtick=1)
c1.plotly_chart(style_plotly(fig_hr), use_container_width=True)

fig_aov_hr = px.line(
    hr_agg,
    x="hour_ist",
    y="aov",
    color="period",
    markers=True,
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    title="Average Order Value (GMV) by Hour (IST)",
    labels={"hour_ist": "Hour of Day (IST)", "aov": "AOV (INR)"},
)
fig_aov_hr.update_xaxes(dtick=1)
c2.plotly_chart(style_plotly(fig_aov_hr), use_container_width=True)

c3, c4 = st.columns(2)
fig_sla = px.bar(
    hr_agg,
    x="hour_ist",
    y="on_time_pct",
    color="period",
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    title="On-Time Delivery % by Hour (IST)",
    labels={"hour_ist": "Hour of Day (IST)", "on_time_pct": "On-Time %"},
)
fig_sla.update_xaxes(dtick=1)
c3.plotly_chart(style_plotly(fig_sla), use_container_width=True)

freq_rows = []
for p, grp in df_f.groupby("period"):
    cc = grp.groupby("customer_id")["order_id"].count()
    buckets = cc.clip(upper=5).value_counts().sort_index()
    total_u = len(cc)
    for b, cnt in buckets.items():
        lbl = f"{int(b)} order" if b == 1 else (f"{int(b)} orders" if b < 5 else "5+ orders")
        freq_rows.append({"period": p, "bucket": lbl, "users": int(cnt), "share_pct": 100.0 * cnt / total_u})

freq_df = pd.DataFrame(freq_rows)
fig_rep = px.bar(
    freq_df,
    x="bucket",
    y="share_pct",
    color="period",
    barmode="group",
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    title="Customer Order Frequency Distribution (% of Period Buyers)",
    labels={"bucket": "Orders Placed in Filtered Window", "share_pct": "% of Customers"},
)
c4.plotly_chart(style_plotly(fig_rep), use_container_width=True)

dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
dow_df = (
    df_f.groupby(["day_of_week", "period"], as_index=False)["order_id"]
    .count()
    .rename(columns={"order_id": "orders"})
)
dow_df["day_of_week"] = pd.Categorical(dow_df["day_of_week"], categories=dow_order, ordered=True)
dow_df = dow_df.sort_values("day_of_week")
fig_dow = px.bar(
    dow_df,
    x="day_of_week",
    y="orders",
    color="period",
    barmode="group",
    color_discrete_map={"Night": COLOR_NIGHT, "Day": COLOR_DAY},
    title="Order Volume by Day of Week",
    labels={"day_of_week": "Day of Week", "orders": "Delivered Orders"},
)
st.plotly_chart(style_plotly(fig_dow, height=350), use_container_width=True)

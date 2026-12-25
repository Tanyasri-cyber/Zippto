"""Page 4: Experiment Analysis."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.data_loader import (
    COLOR_CTRL,
    COLOR_LOSS,
    COLOR_TREAT,
    apply_filters,
    compute_dynamic_kpis,
    load_dashboard_bundle,
    render_kpi_grid,
    render_sidebar_filters,
)
from src.experiment import run_experiment_analysis

bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
df_f, cal_f = apply_filters(bundle, filters)
kpis = compute_dynamic_kpis(df_f, cal_f, filters)

st.title("🧪 Free-Delivery Experiment Analysis")
st.caption(
    "User-level randomized A/B test (free_delivery vs control). "
    "All inference respects user-level assignment (user-level tests + customer-clustered OLS)."
)

render_kpi_grid(kpis)
st.markdown("---")

# Recompute experiment dynamically for selected cities (keeping full user assignment in those cities)
raw = bundle["raw"]
sel_cities = filters["cities"]
cust_sub = raw.customers.loc[raw.customers["city"].isin(sel_cities)]
exp_sub = raw.experiment_assignment.loc[raw.experiment_assignment["customer_id"].isin(cust_sub["customer_id"])]
enr_sub = bundle["enriched"].loc[bundle["enriched"]["city"].isin(sel_cities)]

if set(sel_cities) == set(raw.customers["city"].unique()):
    exp_res = bundle["experiment"]
else:
    exp_res = run_experiment_analysis(cust_sub, exp_sub, enr_sub)

rand = exp_res["randomization"]
r1, r2, r3, r4 = st.columns(4)
r1.metric("Treatment Users (free_delivery)", f"{rand['n_treatment']:,}")
r2.metric("Control Users", f"{rand['n_control']:,}")
r3.metric("SRM Check p-value", f"{rand['srm_p_value']:.4f}", help="Chi-square test vs 50/50 split")
r4.metric("City Balance p-value", f"{rand['city_p_value']:.4f}", help="Chi-square across cities")

st.subheader("1. Primary & Secondary Metrics (User-Level & Cluster-Robust Inference)")
sum_df = exp_res["summary"].copy()
st.dataframe(
    sum_df[["metric", "denominator", "treatment", "control", "abs_diff", "lift_pct", "ci_low", "ci_high", "p_value", "significant_05", "test"]].style.format(
        {
            "treatment": "{:.4f}",
            "control": "{:.4f}",
            "abs_diff": "{:+.4f}",
            "lift_pct": "{:+.2f}%",
            "ci_low": "{:+.4f}",
            "ci_high": "{:+.4f}",
            "p_value": "{:.4e}",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

c1, c2 = st.columns(2)
# Confidence interval forest plot for percentage lift / key metrics
wk_df = exp_res["weekly_novelty"]
fig_wk = go.Figure()
fig_wk.add_trace(
    go.Scatter(
        x=wk_df["week_num"],
        y=wk_df["treatment_orders_per_user"],
        name="free_delivery",
        mode="lines+markers",
        line={"color": COLOR_TREAT, "width": 3},
    )
)
fig_wk.add_trace(
    go.Scatter(
        x=wk_df["week_num"],
        y=wk_df["control_orders_per_user"],
        name="control",
        mode="lines+markers",
        line={"color": COLOR_CTRL, "width": 3},
    )
)
fig_wk.update_layout(
    title="Weekly Night Orders per Assigned User (Weeks 9–16)",
    xaxis_title="Week Number",
    yaxis_title="Night Orders / Assigned User",
)
c1.plotly_chart(fig_wk, use_container_width=True)

# Novelty effect: weekly lift % with trend
trend = exp_res["novelty_trend"]
fig_nov = px.bar(
    wk_df,
    x="week_num",
    y="lift_pct",
    text_auto=".1f",
    title=f"Weekly Novelty Decay: % Lift in Night Orders/User (Slope = {trend['slope_pct_per_week']:.2f}%/wk, p = {trend['p_value']:.4f})",
    labels={"week_num": "Week Number", "lift_pct": "Lift (%)"},
    color="lift_pct",
    color_continuous_scale="RdYlGn",
)
fig_nov.add_hline(y=0, line_dash="dash", line_color="black")
c2.plotly_chart(fig_nov, use_container_width=True)

# Margin impact vs Order lift
c3, c4 = st.columns(2)
fig_cm_wk = go.Figure()
fig_cm_wk.add_trace(
    go.Scatter(
        x=wk_df["week_num"],
        y=wk_df["treatment_cm_per_user"],
        name="free_delivery CM/user",
        mode="lines+markers",
        line={"color": COLOR_LOSS, "width": 3},
    )
)
fig_cm_wk.add_trace(
    go.Scatter(
        x=wk_df["week_num"],
        y=wk_df["control_cm_per_user"],
        name="control CM/user",
        mode="lines+markers",
        line={"color": COLOR_CTRL, "width": 3},
    )
)
fig_cm_wk.update_layout(
    title="Weekly Night Contribution Margin per Assigned User (INR)",
    xaxis_title="Week Number",
    yaxis_title="Night CM / Assigned User (INR)",
)
c3.plotly_chart(fig_cm_wk, use_container_width=True)

city_exp = exp_res["city_breakdown"]
fig_city_exp = px.bar(
    city_exp,
    x="city",
    y="orders_lift_pct",
    text_auto=".1f",
    color="cm_diff_per_user",
    title="Experiment Order Lift (%) & CM/User Impact by City",
    labels={"orders_lift_pct": "Night Orders/User Lift (%)", "cm_diff_per_user": "CM Diff / User (INR)"},
)
c4.plotly_chart(fig_city_exp, use_container_width=True)

with st.expander("Pre-Experiment Randomization Balance Check (Weeks 1–8)"):
    st.dataframe(
        rand["pre_balance"][["metric", "treatment", "control", "abs_diff", "ci_low", "ci_high", "p_value", "test"]],
        use_container_width=True,
        hide_index=True,
    )

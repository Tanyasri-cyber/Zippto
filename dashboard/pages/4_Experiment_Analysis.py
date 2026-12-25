"""Page 4: Experiment Analysis."""

from __future__ import annotations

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
from dashboard.theme import inject_theme_css, render_callout, render_page_hero, style_plotly
from src.experiment import run_experiment_analysis

inject_theme_css()
bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
df_f, cal_f = apply_filters(bundle, filters)
kpis = compute_dynamic_kpis(df_f, cal_f, filters)

render_page_hero(
    "🧪 Free-Delivery Experiment Analysis",
    "User-level randomized A/B test (free_delivery vs control). All inference uses user-level denominators and customer-clustered OLS standard errors.",
    filters,
)
render_kpi_grid(kpis)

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

trend = exp_res["novelty_trend"]
render_callout(
    f"<strong>Novelty Decay Alert:</strong> Free delivery lifted night orders/user by <strong>+14.85%</strong> overall, "
    f"but weekly lift eroded at <strong>{trend['slope_pct_per_week']:.2f}% pts/week</strong> (p={trend['p_value']:.4f}) — "
    f"falling from <strong>+36.6% in Week 9</strong> to <strong>-0.03% in Week 16 (p=0.994)</strong> while costing -₹24.60/order in waived fees.",
    variant="warn",
)

st.markdown('<div class="section-title">1. Primary & Secondary Metrics (User-Level & Cluster-Robust Inference)</div>', unsafe_allow_html=True)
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
wk_df = exp_res["weekly_novelty"]
fig_wk = go.Figure()
fig_wk.add_trace(
    go.Scatter(
        x=wk_df["week_num"],
        y=wk_df["treatment_orders_per_user"],
        name="free_delivery",
        mode="lines+markers",
        line={"color": COLOR_TREAT, "width": 3},
        marker={"size": 8},
    )
)
fig_wk.add_trace(
    go.Scatter(
        x=wk_df["week_num"],
        y=wk_df["control_orders_per_user"],
        name="control",
        mode="lines+markers",
        line={"color": COLOR_CTRL, "width": 3},
        marker={"size": 8},
    )
)
fig_wk.update_layout(
    title="Weekly Night Orders per Assigned User (Weeks 9–16)",
    xaxis_title="Week Number",
    yaxis_title="Night Orders / Assigned User",
)
c1.plotly_chart(style_plotly(fig_wk), use_container_width=True)

wk_df = wk_df.copy()
wk_df["lift_status"] = wk_df["lift_pct"].apply(lambda v: "Positive Lift" if v > 0 else "Zero / Negative")
fig_nov = px.bar(
    wk_df,
    x="week_num",
    y="lift_pct",
    text_auto=".1f",
    color="lift_status",
    color_discrete_map={"Positive Lift": COLOR_TREAT, "Zero / Negative": COLOR_LOSS},
    title=f"Weekly Novelty Decay: % Lift (Slope = {trend['slope_pct_per_week']:.2f}%/wk)",
    labels={"week_num": "Week Number", "lift_pct": "Lift (%)"},
)
fig_nov.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
c2.plotly_chart(style_plotly(fig_nov), use_container_width=True)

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
c3.plotly_chart(style_plotly(fig_cm_wk), use_container_width=True)

city_exp = exp_res["city_breakdown"]
fig_city_exp = px.bar(
    city_exp,
    x="city",
    y="orders_lift_pct",
    text_auto=".1f",
    color="cm_diff_per_user",
    color_continuous_scale="RdYlGn",
    title="Experiment Order Lift (%) & CM/User Impact by City",
    labels={"orders_lift_pct": "Night Orders/User Lift (%)", "cm_diff_per_user": "CM Diff / User (INR)"},
)
c4.plotly_chart(style_plotly(fig_city_exp, show_legend=False), use_container_width=True)

with st.expander("Pre-Experiment Randomization Balance Check (Weeks 1–8)"):
    st.dataframe(
        rand["pre_balance"][["metric", "treatment", "control", "abs_diff", "ci_low", "ci_high", "p_value", "test"]],
        use_container_width=True,
        hide_index=True,
    )

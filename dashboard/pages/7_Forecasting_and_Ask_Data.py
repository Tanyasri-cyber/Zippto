"""Page 7: Bonus B (4-Week Night Demand Forecast) & Bonus C (Ask the Data Chatbot)."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.data_loader import load_dashboard_bundle, render_sidebar_filters
from dashboard.theme import PALETTE, inject_theme_css, render_callout, render_page_hero, style_plotly
from src.chatbot import ZipptoAnalyticsChatbot

inject_theme_css()
bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)

render_page_hero(
    "🤖 4-Week Night Demand Forecast & Ask the Data",
    "Bonus B: Damped Holt-Winters 28-day demand forecast with prediction intervals | Bonus C: Safe read-only natural-language analytics assistant.",
    filters,
)

tab_fc, tab_chat = st.tabs(["📈 Bonus B: 4-Week Night Demand Forecast", "💬 Bonus C: Ask the Data Assistant"])

with tab_fc:
    fc = bundle["forecast"]
    ev_best = fc["evaluation_metrics"].iloc[0]
    render_callout(
        f"<strong>Selected Model:</strong> {fc['best_model']} — 14-Day Holdout MAPE: <strong>{ev_best['MAPE_pct']:.2f}%</strong>, "
        f"RMSE: <strong>{ev_best['RMSE']:.2f}</strong> orders/day, 95% PI Coverage: <strong>{ev_best['PI95_coverage_pct']:.1f}%</strong>.",
        variant="success",
    )

    ev_df = fc["evaluation_metrics"]
    st.dataframe(
        ev_df[["model", "MAE", "RMSE", "MAPE_pct", "sMAPE_pct", "PI95_coverage_pct"]].style.format(
            {
                "MAE": "{:.2f}",
                "RMSE": "{:.2f}",
                "MAPE_pct": "{:.2f}%",
                "sMAPE_pct": "{:.2f}%",
                "PI95_coverage_pct": "{:.1f}%",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    hist = fc["daily_history"]
    fut = fc["daily_forecast_28d"]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hist["order_date_ist"],
            y=hist["night_orders"],
            name="Actual Daily Night Orders (W9–W16)",
            mode="lines+markers",
            line={"color": PALETTE["night"], "width": 2},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fut["order_date_ist"],
            y=fut["upper_95"],
            mode="lines",
            line={"width": 0},
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fut["order_date_ist"],
            y=fut["lower_95"],
            mode="lines",
            line={"width": 0},
            fill="tonexty",
            fillcolor="rgba(52, 211, 153, 0.18)",
            name="95% Prediction Interval",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fut["order_date_ist"],
            y=fut["forecast"],
            name="28-Day Forecast (W17–W20)",
            mode="lines+markers",
            line={"color": PALETTE["treat"], "width": 3},
        )
    )
    fig.update_layout(
        title="Daily Night Order Demand: 8-Week History + 4-Week Forecast",
        xaxis_title="Date (IST)",
        yaxis_title="Night Orders / Day",
    )
    st.plotly_chart(style_plotly(fig, height=400), use_container_width=True)

    c1, c2 = st.columns(2)
    wf = fc["weekly_forecast_4w"]
    c1.markdown('<div class="section-title">Weekly 4-Week Forecast Summary (Weeks 17–20)</div>', unsafe_allow_html=True)
    c1.dataframe(
        wf[["week_num", "week_start", "forecast_orders", "lower_80", "upper_80", "lower_95", "upper_95"]].style.format(
            {
                "forecast_orders": "{:,.0f}",
                "lower_80": "{:,.0f}",
                "upper_80": "{:,.0f}",
                "lower_95": "{:,.0f}",
                "upper_95": "{:,.0f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    fig_dow = px.bar(
        fc["dow_seasonality"],
        x="day_of_week",
        y="night_orders",
        title="Average Night Orders by Day of Week",
        text_auto=".1f",
        color_discrete_sequence=[PALETTE["accent"]],
    )
    c2.plotly_chart(style_plotly(fig_dow, height=340, show_legend=False), use_container_width=True)

with tab_chat:
    st.markdown('<div class="section-title">Ask the Data (Validated Read-Only Analytics Assistant)</div>', unsafe_allow_html=True)
    st.caption("Ask business questions about profitability, cities, hourly demand, free-delivery experiment, customer behavior, forecasting, or data quality. Arbitrary SQL execution is strictly blocked.")

    if "chatbot" not in st.session_state:
        st.session_state["chatbot"] = ZipptoAnalyticsChatbot(
            enriched_df=bundle["enriched"],
            calendar_df=bundle["calendar"],
            exp_results=bundle["experiment"],
            behavior_results=bundle["behavior"],
            forecast_results=bundle["forecast"],
            audit_summary=bundle["audit"],
            questions_list=bundle["questions"],
        )
    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    samples = [
        "Should Zippto continue night delivery based on unit economics?",
        "How did Hyderabad and Bengaluru perform at night?",
        "Which night hours lose the most money?",
        "What were the free-delivery experiment and novelty effect results?",
        "Do night customers order more during the day (correlation vs causation)?",
        "What is the 4-week night demand forecast?",
    ]
    cols = st.columns(3)
    for i, s in enumerate(samples):
        if cols[i % 3].button(s, key=f"sample_q_{i}", use_container_width=True):
            res = st.session_state["chatbot"].answer(s)
            st.session_state["chat_history"].append({"user": s, "bot": res["answer"], "data": res["data"]})

    user_q = st.chat_input("Ask a question about Zippto Night Owl...")
    if user_q:
        res = st.session_state["chatbot"].answer(user_q)
        st.session_state["chat_history"].append({"user": user_q, "bot": res["answer"], "data": res["data"]})

    for msg in st.session_state["chat_history"]:
        with st.chat_message("user"):
            st.write(msg["user"])
        with st.chat_message("assistant"):
            st.markdown(msg["bot"])
            if msg["data"] is not None:
                st.dataframe(msg["data"], use_container_width=True, hide_index=True)

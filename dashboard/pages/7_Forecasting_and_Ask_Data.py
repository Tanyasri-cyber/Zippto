"""Page 7: Bonus B (4-Week Night Demand Forecast) & Bonus C (Ask the Data Chatbot)."""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

from dashboard.data_loader import load_dashboard_bundle, render_sidebar_filters
from src.chatbot import ZipptoAnalyticsChatbot

bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)

st.title("🤖 4-Week Night Demand Forecast & Ask the Data")

tab_fc, tab_chat = st.tabs(["📈 Bonus B: 4-Week Night Demand Forecast", "💬 Bonus C: Ask the Data Assistant"])

with tab_fc:
    fc = bundle["forecast"]
    st.subheader(f"Best Model: {fc['best_model']} (Selected via 14-Day Time-Based Holdout)")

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
            line={"color": "#6366F1", "width": 2},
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
            fillcolor="rgba(16, 185, 129, 0.18)",
            name="95% Prediction Interval",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=fut["order_date_ist"],
            y=fut["forecast"],
            name="28-Day Forecast (W17–W20)",
            mode="lines+markers",
            line={"color": "#10B981", "width": 3},
        )
    )
    fig.update_layout(
        title="Daily Night Order Demand: 8-Week History + 4-Week Forecast",
        xaxis_title="Date (IST)",
        yaxis_title="Night Orders / Day",
    )
    st.plotly_chart(fig, use_container_width=True)

    c1, c2 = st.columns(2)
    wf = fc["weekly_forecast_4w"]
    c1.subheader("Weekly 4-Week Forecast Summary (Weeks 17–20)")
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
    )
    c2.plotly_chart(fig_dow, use_container_width=True)

with tab_chat:
    st.subheader("Ask the Data (Validated Read-Only Analytics Assistant)")
    st.caption("Ask business questions about profitability, cities, hourly demand, free-delivery experiment, customer behavior, forecasting, or data quality.")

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

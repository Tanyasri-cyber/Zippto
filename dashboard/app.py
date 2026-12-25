"""Zippto Night Owl Business Analytics — Streamlit Dashboard Entrypoint."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
from dashboard.data_loader import load_dashboard_bundle, render_sidebar_filters
from dashboard.theme import inject_theme_css

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme_css()

bundle = load_dashboard_bundle()
filters = render_sidebar_filters(bundle)
st.session_state["bundle"] = bundle
st.session_state["filters"] = filters

pages = [
    st.Page("pages/1_Executive_Overview.py", title="1. Executive Overview", icon="📊", default=True),
    st.Page("pages/2_Night_vs_Day_Analysis.py", title="2. Night vs Day Analysis", icon="🌙"),
    st.Page("pages/3_Unit_Economics.py", title="3. Unit Economics", icon="💰"),
    st.Page("pages/4_Experiment_Analysis.py", title="4. Experiment Analysis", icon="🧪"),
    st.Page("pages/5_Customer_Insights.py", title="5. Customer Insights", icon="👥"),
    st.Page("pages/6_Data_Quality.py", title="6. Data Quality", icon="🧹"),
    st.Page("pages/7_Forecasting_and_Ask_Data.py", title="7. Forecast & Ask the Data", icon="🤖"),
]

nav = st.navigation(pages)
nav.run()

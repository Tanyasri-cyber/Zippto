"""Page 6: Data Quality Audit & SQL Validation."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.data_loader import load_dashboard_bundle, render_sidebar_filters

bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
audit = bundle["audit"]

st.title("🧹 Data Quality Audit & Lineage")
st.caption("Complete audit of raw-to-cleaned transformations, timezone corrections, deduplication, and SQL/Python parity.")

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Raw Order Rows", f"{audit['raw_orders_rows']:,}")
m2.metric("Duplicates Removed", f"{audit['duplicate_order_id_rows_removed']:,}")
m3.metric("UTC Rows Fixed", f"{audit['raw_utc_rows']:,}")
m4.metric("Test Orders Removed", f"{audit['test_orders_removed_post_dedup']:,}")
m5.metric("Clean Delivered Orders", f"{audit['delivered_orders']:,}")

st.markdown("---")
c1, c2 = st.columns(2)

# Funnel chart: Raw -> Dedup -> Non-Test -> Delivered
funnel_df = pd.DataFrame(
    [
        {"Stage": "1. Raw CSV Rows", "Rows": audit["raw_orders_rows"]},
        {"Stage": "2. After Deduplication", "Rows": audit["after_dedup_rows"]},
        {"Stage": "3. After Test Removal", "Rows": audit["cleaned_all_rows"]},
        {"Stage": "4. Valid Delivered Orders", "Rows": audit["delivered_orders"]},
    ]
)
fig_funnel = px.funnel(funnel_df, x="Rows", y="Stage", title="Data Cleaning Funnel (Row Counts)")
c1.plotly_chart(fig_funnel, use_container_width=True)

# Raw city spelling distribution
raw_city_counts = bundle["raw"].orders["city"].value_counts().reset_index()
raw_city_counts.columns = ["Raw City Spelling", "Row Count"]
fig_city_raw = px.bar(
    raw_city_counts,
    x="Raw City Spelling",
    y="Row Count",
    title="Raw City Spelling Variants Before Standardization (9 Variants -> 4 Cities)",
    text_auto=True,
)
c2.plotly_chart(fig_city_raw, use_container_width=True)

# Cleaning audit table
st.subheader("Comprehensive Data Quality Audit Log (9 Audited Dimensions)")
issues_df = pd.DataFrame(audit["issues"])
st.dataframe(issues_df, use_container_width=True, hide_index=True)

# Timestamp conversion impact
st.subheader("Timezone Correction Impact (UTC -> IST +05:30)")
tz_col1, tz_col2, tz_col3 = st.columns(3)
tz_col1.metric("legacy_pos UTC Rows", f"{audit['raw_utc_rows']:,}")
tz_col2.metric("Raw Rows Flipped Day -> Night", f"{audit['utc_flipped_to_night']:,}")
tz_col3.metric("Raw Rows Flipped Night -> Day", f"{audit['utc_flipped_to_day']:,}")

# SQL vs Python validation
if bundle["sql_validation"] is not None:
    st.subheader("PostgreSQL 17 vs Python Parity Validation (All 12 Business Questions)")
    st.dataframe(bundle["sql_validation"], use_container_width=True, hide_index=True)

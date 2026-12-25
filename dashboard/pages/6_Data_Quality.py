"""Page 6: Data Quality Audit & SQL Validation."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.data_loader import load_dashboard_bundle, render_sidebar_filters
from dashboard.theme import PALETTE, inject_theme_css, render_callout, render_page_hero, style_plotly

inject_theme_css()
bundle = st.session_state.get("bundle") or load_dashboard_bundle()
filters = st.session_state.get("filters") or render_sidebar_filters(bundle)
audit = bundle["audit"]

render_page_hero(
    "🧹 Data Quality Audit & Lineage",
    "Complete audit of raw-to-cleaned transformations, UTC/IST timezone corrections, deduplication, and PostgreSQL 17 parity.",
    filters,
)

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Raw Order Rows", f"{audit['raw_orders_rows']:,}")
m2.metric("Duplicates Removed", f"{audit['duplicate_order_id_rows_removed']:,}")
m3.metric("UTC Rows Fixed", f"{audit['raw_utc_rows']:,}")
m4.metric("Test Orders Removed", f"{audit['test_orders_removed_post_dedup']:,}")
m5.metric("Clean Delivered Orders", f"{audit['delivered_orders']:,}")

render_callout(
    f"<strong>Key Audit Discovery:</strong> Naive exact-row deduplication caught only <strong>{audit['exact_duplicate_rows']:,}</strong> rows. "
    f"Standardizing 9 city spelling variants (<strong>{audit['city_spellings_standardized']:,}</strong> rows) and converting <strong>{audit['raw_utc_rows']:,}</strong> "
    f"UTC timestamps to IST (+05:30) before deduplicating on <code>order_id</code> caught all <strong>{audit['duplicate_order_id_rows_removed']:,}</strong> duplicates.",
    variant="success",
)

c1, c2 = st.columns(2)
funnel_df = pd.DataFrame(
    [
        {"Stage": "1. Raw CSV Rows", "Rows": audit["raw_orders_rows"]},
        {"Stage": "2. After Deduplication", "Rows": audit["after_dedup_rows"]},
        {"Stage": "3. After Test Removal", "Rows": audit["cleaned_all_rows"]},
        {"Stage": "4. Valid Delivered Orders", "Rows": audit["delivered_orders"]},
    ]
)
fig_funnel = px.funnel(
    funnel_df,
    x="Rows",
    y="Stage",
    title="Data Cleaning Funnel (Row Counts)",
    color_discrete_sequence=[PALETTE["night"]],
)
c1.plotly_chart(style_plotly(fig_funnel, show_legend=False), use_container_width=True)

raw_city_counts = bundle["raw"].orders["city"].value_counts().reset_index()
raw_city_counts.columns = ["Raw City Spelling", "Row Count"]
fig_city_raw = px.bar(
    raw_city_counts,
    x="Raw City Spelling",
    y="Row Count",
    title="Raw City Variants Before Standardization (9 Variants -> 4 Cities)",
    text_auto=True,
    color_discrete_sequence=[PALETTE["accent"]],
)
c2.plotly_chart(style_plotly(fig_city_raw, show_legend=False), use_container_width=True)

st.markdown('<div class="section-title">Comprehensive Data Quality Audit Log (9 Audited Dimensions)</div>', unsafe_allow_html=True)
issues_df = pd.DataFrame(audit["issues"])
st.dataframe(issues_df, use_container_width=True, hide_index=True)

st.markdown('<div class="section-title">Timezone Correction Impact (UTC -> IST +05:30)</div>', unsafe_allow_html=True)
tz_col1, tz_col2, tz_col3 = st.columns(3)
tz_col1.metric("legacy_pos UTC Rows", f"{audit['raw_utc_rows']:,}")
tz_col2.metric("Raw Rows Flipped Day -> Night", f"{audit['utc_flipped_to_night']:,}")
tz_col3.metric("Raw Rows Flipped Night -> Day", f"{audit['utc_flipped_to_day']:,}")

if bundle["sql_validation"] is not None:
    st.markdown('<div class="section-title">PostgreSQL 17 vs Python Parity Validation (All 12 Business Questions)</div>', unsafe_allow_html=True)
    st.dataframe(bundle["sql_validation"], use_container_width=True, hide_index=True)

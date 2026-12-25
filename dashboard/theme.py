"""Visual theme, CSS components, and unified Plotly styling for Zippto Night Owl."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

PALETTE = {
    "night": "#818CF8",       # Luminous Indigo
    "day": "#FBBF24",         # Warm Amber
    "treat": "#34D399",       # Emerald
    "control": "#94A3B8",     # Slate
    "positive": "#10B981",    # Green
    "negative": "#F43F5E",    # Rose Red
    "accent": "#38BDF8",      # Sky Cyan
    "bg_card": "#111827",
    "border": "rgba(148, 163, 184, 0.18)",
}

CUSTOM_CSS = """
<style>
/* Global layout polish */
.block-container {
    padding-top: 1.4rem;
    padding-bottom: 2.5rem;
    max-width: 1420px;
}

/* Branded sidebar header */
.sidebar-brand {
    background: linear-gradient(135deg, rgba(99,102,241,0.22), rgba(16,185,129,0.12));
    border: 1px solid rgba(129,140,248,0.35);
    border-radius: 12px;
    padding: 0.9rem 1rem;
    margin-bottom: 1rem;
}
.sidebar-brand h2 {
    margin: 0;
    font-size: 1.15rem;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: -0.01em;
}
.sidebar-brand p {
    margin: 0.25rem 0 0 0;
    font-size: 0.78rem;
    color: #CBD5E1;
}

/* Page hero header */
.hero-banner {
    background: linear-gradient(135deg, rgba(30,41,59,0.88), rgba(15,23,42,0.95));
    border: 1px solid rgba(148,163,184,0.20);
    border-left: 4px solid #6366F1;
    border-radius: 14px;
    padding: 1.1rem 1.35rem;
    margin-bottom: 1rem;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.22);
}
.hero-banner h1 {
    margin: 0;
    font-size: 1.65rem;
    font-weight: 750;
    color: #F8FAFC;
    letter-spacing: -0.02em;
}
.hero-banner p {
    margin: 0.3rem 0 0 0;
    font-size: 0.9rem;
    color: #94A3B8;
}
.filter-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin-top: 0.65rem;
}
.filter-pill {
    background: rgba(99,102,241,0.14);
    border: 1px solid rgba(129,140,248,0.30);
    color: #E0E7FF;
    padding: 0.18rem 0.6rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 500;
}

/* Custom KPI Card Grid */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.75rem;
    margin-bottom: 1.1rem;
}
@media (max-width: 1100px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.kpi-card {
    background: linear-gradient(180deg, rgba(30,41,59,0.72), rgba(17,24,39,0.92));
    border: 1px solid rgba(148,163,184,0.18);
    border-radius: 12px;
    padding: 0.85rem 1rem;
    position: relative;
    overflow: hidden;
    transition: transform 0.15s ease, border-color 0.15s ease;
}
.kpi-card:hover {
    transform: translateY(-2px);
    border-color: rgba(129,140,248,0.45);
}
.kpi-accent {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
}
.kpi-label {
    font-size: 0.74rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94A3B8;
    font-weight: 600;
    margin-bottom: 0.25rem;
}
.kpi-value {
    font-size: 1.42rem;
    font-weight: 750;
    color: #F8FAFC;
    line-height: 1.2;
}
.kpi-sub {
    font-size: 0.74rem;
    color: #94A3B8;
    margin-top: 0.22rem;
}

/* Callout cards */
.callout-card {
    border-radius: 12px;
    padding: 0.9rem 1.1rem;
    margin: 0.6rem 0 1rem 0;
    font-size: 0.9rem;
    line-height: 1.5;
}
.callout-info {
    background: rgba(56,189,248,0.09);
    border: 1px solid rgba(56,189,248,0.28);
    border-left: 4px solid #38BDF8;
    color: #E0F2FE;
}
.callout-warn {
    background: rgba(244,63,94,0.09);
    border: 1px solid rgba(244,63,94,0.30);
    border-left: 4px solid #F43F5E;
    color: #FFE4E6;
}
.callout-success {
    background: rgba(16,185,129,0.09);
    border: 1px solid rgba(16,185,129,0.30);
    border-left: 4px solid #10B981;
    color: #D1FAE5;
}

/* Section headers */
.section-title {
    font-size: 1.08rem;
    font-weight: 700;
    color: #F8FAFC;
    margin: 0.9rem 0 0.45rem 0;
    padding-bottom: 0.3rem;
    border-bottom: 1px solid rgba(148,163,184,0.16);
}

/* Chart container wrapper look */
[data-testid="stPlotlyChart"] {
    background: rgba(17, 24, 39, 0.55);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 12px;
    padding: 0.35rem 0.5rem 0.1rem 0.5rem;
}

/* Streamlit metric fallback polish */
[data-testid="stMetric"] {
    background: rgba(30, 41, 59, 0.55);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 12px;
    padding: 0.75rem 0.95rem;
}

/* Tabs polish */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.5rem;
}
.stTabs [data-baseweb="tab"] {
    background: rgba(30, 41, 59, 0.5);
    border-radius: 8px 8px 0 0;
    padding: 0.5rem 1rem;
}
</style>
"""


def inject_theme_css() -> None:
    """Inject custom executive dark UI CSS into the active Streamlit page."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def render_page_hero(title: str, subtitle: str, filters: dict | None = None) -> None:
    """Render polished page header banner with active filter badges."""
    pills_html = ""
    if filters:
        w_min, w_max = filters["week_range"]
        cities_txt = "All Cities" if len(filters["cities"]) == 4 else ", ".join(filters["cities"])
        bands_txt = "All Hours" if len(filters["hour_bands"]) == 5 else f"{len(filters['hour_bands'])} Hour Band(s)"
        exp_txt = "Both Arms" if len(filters["exp_groups"]) == 2 else ", ".join(filters["exp_groups"])
        pills_html = (
            '<div class="filter-pills">'
            f'<span class="filter-pill">📅 Weeks {w_min}–{w_max}</span>'
            f'<span class="filter-pill">📍 {cities_txt}</span>'
            f'<span class="filter-pill">🕒 {bands_txt}</span>'
            f'<span class="filter-pill">🧪 {exp_txt}</span>'
            "</div>"
        )
    st.markdown(
        f'<div class="hero-banner"><h1>{title}</h1><p>{subtitle}</p>{pills_html}</div>',
        unsafe_allow_html=True,
    )


def render_callout(html_body: str, variant: str = "info") -> None:
    """Render styled insight callout card ('info', 'warn', 'success')."""
    cls = f"callout-card callout-{variant}"
    st.markdown(f'<div class="{cls}">{html_body}</div>', unsafe_allow_html=True)


def style_plotly(fig: go.Figure, height: int = 390, show_legend: bool = True) -> go.Figure:
    """Apply consistent midnight-executive styling to any Plotly figure."""
    fig.update_layout(
        template="plotly_dark",
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "size": 12, "color": "#CBD5E1"},
        title={"font": {"size": 15, "color": "#F8FAFC"}, "x": 0.01, "xanchor": "left"},
        margin={"l": 45, "r": 20, "t": 58, "b": 42},
        showlegend=show_legend,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1.0,
            "bgcolor": "rgba(0,0,0,0)",
            "title_text": "",
        },
        hoverlabel={
            "bgcolor": "#0F172A",
            "bordercolor": "#475569",
            "font": {"color": "#F8FAFC", "size": 12},
        },
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor="rgba(148,163,184,0.22)",
        tickfont={"color": "#94A3B8"},
    )
    fig.update_yaxes(
        gridcolor="rgba(148,163,184,0.12)",
        zerolinecolor="rgba(148,163,184,0.28)",
        tickfont={"color": "#94A3B8"},
    )
    return fig

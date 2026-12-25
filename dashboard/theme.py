"""Light-mode executive visual theme, CSS components, and Plotly styling for Zippto Night Owl."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

PALETTE = {
    "night": "#4F46E5",       # Rich Indigo
    "day": "#D97706",         # Rich Amber
    "treat": "#059669",       # Deep Emerald
    "control": "#64748B",     # Cool Slate
    "positive": "#059669",    # Emerald Green
    "negative": "#E11D48",    # Crimson Rose
    "accent": "#0284C7",      # Ocean Blue
    "bg_card": "#FFFFFF",
    "border": "#E2E8F0",
}

CUSTOM_CSS = """
<style>
/* Global layout polish */
.block-container {
    padding-top: 1.4rem;
    padding-bottom: 2.5rem;
    max-width: 1420px;
}

/* Sidebar polish */
[data-testid="stSidebar"] {
    background-color: #F1F5F9;
    border-right: 1px solid #E2E8F0;
}

/* Branded sidebar header */
.sidebar-brand {
    background: linear-gradient(135deg, #EEF2FF, #ECFDF5);
    border: 1px solid #C7D2FE;
    border-radius: 12px;
    padding: 0.9rem 1rem;
    margin-bottom: 1rem;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}
.sidebar-brand h2 {
    margin: 0;
    font-size: 1.15rem;
    font-weight: 750;
    color: #0F172A;
    letter-spacing: -0.01em;
}
.sidebar-brand p {
    margin: 0.25rem 0 0 0;
    font-size: 0.78rem;
    color: #475569;
}

/* Page hero header */
.hero-banner {
    background: linear-gradient(135deg, #FFFFFF 0%, #F8FAFC 100%);
    border: 1px solid #E2E8F0;
    border-left: 5px solid #4F46E5;
    border-radius: 14px;
    padding: 1.1rem 1.35rem;
    margin-bottom: 1rem;
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
}
.hero-banner h1 {
    margin: 0;
    font-size: 1.65rem;
    font-weight: 750;
    color: #0F172A;
    letter-spacing: -0.02em;
}
.hero-banner p {
    margin: 0.3rem 0 0 0;
    font-size: 0.9rem;
    color: #475569;
}
.filter-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin-top: 0.65rem;
}
.filter-pill {
    background: #EEF2FF;
    border: 1px solid #C7D2FE;
    color: #3730A3;
    padding: 0.18rem 0.65rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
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
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.85rem 1rem;
    position: relative;
    overflow: hidden;
    box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
    transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
}
.kpi-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 6px 18px rgba(79, 70, 229, 0.10);
    border-color: #A5B4FC;
}
.kpi-accent {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3.5px;
}
.kpi-label {
    font-size: 0.73rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #64748B;
    font-weight: 700;
    margin-bottom: 0.25rem;
}
.kpi-value {
    font-size: 1.42rem;
    font-weight: 800;
    color: #0F172A;
    line-height: 1.2;
}
.kpi-sub {
    font-size: 0.74rem;
    color: #475569;
    margin-top: 0.22rem;
}

/* Callout cards */
.callout-card {
    border-radius: 12px;
    padding: 0.9rem 1.1rem;
    margin: 0.6rem 0 1rem 0;
    font-size: 0.9rem;
    line-height: 1.5;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}
.callout-info {
    background: #F0F9FF;
    border: 1px solid #BAE6FD;
    border-left: 4px solid #0284C7;
    color: #0C4A6E;
}
.callout-warn {
    background: #FFF1F2;
    border: 1px solid #FECDD3;
    border-left: 4px solid #E11D48;
    color: #881337;
}
.callout-success {
    background: #ECFDF5;
    border: 1px solid #A7F3D0;
    border-left: 4px solid #059669;
    color: #064E3B;
}

/* Section headers */
.section-title {
    font-size: 1.08rem;
    font-weight: 750;
    color: #0F172A;
    margin: 0.95rem 0 0.45rem 0;
    padding-bottom: 0.3rem;
    border-bottom: 1.5px solid #E2E8F0;
}

/* Chart container card */
[data-testid="stPlotlyChart"] {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.35rem 0.5rem 0.1rem 0.5rem;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}

/* Streamlit metric fallback polish */
[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.75rem 0.95rem;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
}

/* Tabs polish */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.5rem;
}
.stTabs [data-baseweb="tab"] {
    background: #F1F5F9;
    border: 1px solid #E2E8F0;
    border-radius: 8px 8px 0 0;
    padding: 0.5rem 1rem;
    color: #334155;
    font-weight: 600;
}
.stTabs [aria-selected="true"] {
    background: #FFFFFF !important;
    color: #4F46E5 !important;
    border-bottom-color: #FFFFFF !important;
}
</style>
"""


def inject_theme_css() -> None:
    """Inject custom executive light UI CSS into the active Streamlit page."""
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
    """Apply consistent crisp light-mode executive styling to any Plotly figure."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, Segoe UI, sans-serif", "size": 12, "color": "#334155"},
        title={"font": {"size": 15, "color": "#0F172A"}, "x": 0.01, "xanchor": "left"},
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
            "bgcolor": "#FFFFFF",
            "bordercolor": "#CBD5E1",
            "font": {"color": "#0F172A", "size": 12},
        },
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor="#CBD5E1",
        tickfont={"color": "#475569"},
    )
    fig.update_yaxes(
        gridcolor="#F1F5F9",
        zerolinecolor="#CBD5E1",
        tickfont={"color": "#475569"},
    )
    return fig

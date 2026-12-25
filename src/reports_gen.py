"""Generate publication-grade charts and PDF reports (including strictly 1-page CFO Memo)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import DATA_PROCESSED_DIR, REPORTS_DIR, SQL_DIR
from src.db import parse_named_queries

FIG_DIR = REPORTS_DIR / "figures"


def _setup_styles():
    styles = getSampleStyleSheet()
    custom = {
        "Title": ParagraphStyle(
            "ZTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18,
            leading=22, textColor=colors.HexColor("#1E293B"), spaceAfter=6, alignment=TA_LEFT,
        ),
        "Subtitle": ParagraphStyle(
            "ZSubtitle", parent=styles["Normal"], fontName="Helvetica", fontSize=10,
            leading=13, textColor=colors.HexColor("#475569"), spaceAfter=10,
        ),
        "H1": ParagraphStyle(
            "ZH1", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=13,
            leading=16, textColor=colors.HexColor("#0F172A"), spaceBefore=10, spaceAfter=4,
        ),
        "H2": ParagraphStyle(
            "ZH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10.5,
            leading=13, textColor=colors.HexColor("#1E40AF"), spaceBefore=7, spaceAfter=3,
        ),
        "Body": ParagraphStyle(
            "ZBody", parent=styles["Normal"], fontName="Helvetica", fontSize=9.2,
            leading=12.5, textColor=colors.HexColor("#1E293B"), spaceAfter=4,
        ),
        "Small": ParagraphStyle(
            "ZSmall", parent=styles["Normal"], fontName="Helvetica", fontSize=8.0,
            leading=10.5, textColor=colors.HexColor("#334155"), spaceAfter=3,
        ),
        "Code": ParagraphStyle(
            "ZCode", parent=styles["Code"], fontName="Courier", fontSize=7.2,
            leading=9.2, textColor=colors.HexColor("#0F172A"), backColor=colors.HexColor("#F8FAFC"),
            leftIndent=4, rightIndent=4, spaceBefore=2, spaceAfter=4,
        ),
        "Callout": ParagraphStyle(
            "ZCallout", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=9.5,
            leading=12.5, textColor=colors.HexColor("#991B1B"), backColor=colors.HexColor("#FEF2F2"),
            borderPadding=6, spaceBefore=4, spaceAfter=6,
        ),
    }
    return custom


def _styled_table(data: list[list[Any]], col_widths: list[float] | None = None, font_size: float = 8.0) -> Table:
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), font_size),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("ALIGN", (0, 0), (-1, 0), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def generate_all_charts(processed_dir: Path = DATA_PROCESSED_DIR) -> dict[str, Path]:
    """Generate clean, high-DPI matplotlib charts for PDF reports."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#CBD5E1", "axes.linewidth": 0.8})

    enriched = pd.read_parquet(processed_dir / "orders_enriched.parquet")
    ue_city_n = pd.read_csv(processed_dir / "ue_city_night.csv")
    ue_hr = pd.read_csv(processed_dir / "ue_hourly.csv")
    exp_wk = pd.read_csv(processed_dir / "exp_weekly_novelty.csv")
    fc_hist = pd.read_parquet(processed_dir / "orders_enriched.parquet")
    fc_28d = pd.read_csv(processed_dir / "bonus_forecast_28d.csv")
    beh_comp = pd.read_csv(processed_dir / "bonus_daytime_comparison.csv")
    with open(processed_dir / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)

    paths: dict[str, Path] = {}

    # 1. Data Quality Funnel
    fig, ax = plt.subplots(figsize=(6.8, 3.0))
    stages = ["Raw CSV\nRows", "After\nDeduplication", "After Test\nRemoval", "Valid\nDelivered"]
    vals = [audit["raw_orders_rows"], audit["after_dedup_rows"], audit["cleaned_all_rows"], audit["delivered_orders"]]
    bars = ax.bar(stages, vals, color=["#64748B", "#3B82F6", "#6366F1", "#10B981"], width=0.55)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 3500, f"{v:,}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_ylim(0, max(vals) * 1.15)
    ax.set_title("Data Cleaning Funnel: Raw to Delivered Orders", fontweight="bold")
    ax.set_ylabel("Row Count")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    p1 = FIG_DIR / "dq_funnel.png"
    fig.tight_layout()
    fig.savefig(p1, dpi=180)
    plt.close(fig)
    paths["dq_funnel"] = p1

    # 2. Night CM per Order by City & Experiment Group (Control vs Free Delivery vs Overall)
    sl_n = enriched.loc[enriched["since_launch"] & enriched["is_night"]]
    grp_city = sl_n.groupby(["city", "experiment_group"])["contribution_margin"].mean().unstack()
    overall_city = sl_n.groupby("city")["contribution_margin"].mean()
    cities_ord = overall_city.sort_values().index.tolist()

    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    x = np.arange(len(cities_ord))
    w = 0.26
    b1 = ax.bar(x - w, [grp_city.loc[c, "control"] for c in cities_ord], width=w, label="Control (INR 25 Fee)", color="#10B981")
    b2 = ax.bar(x, [overall_city.loc[c] for c in cities_ord], width=w, label="Blended Overall", color="#6366F1")
    b3 = ax.bar(x + w, [grp_city.loc[c, "free_delivery"] for c in cities_ord], width=w, label="Free Delivery (INR 0 Fee)", color="#EF4444")
    ax.axhline(0, color="#0F172A", linewidth=1)
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + (1.5 if h >= 0 else -4.5), f"INR {h:.1f}", ha="center", fontsize=7.5)
    ax.set_xticks(x)
    ax.set_xticklabels(cities_ord)
    ax.set_ylabel("Contribution Margin / Night Order (INR)")
    ax.set_title("Night Contribution Margin per Order by City & Fee Tier", fontweight="bold")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    p2 = FIG_DIR / "ue_city_night_cm.png"
    fig.tight_layout()
    fig.savefig(p2, dpi=180)
    plt.close(fig)
    paths["ue_city_night_cm"] = p2

    # 3. Hourly CM (Canonical vs Hourly Slot for Night + Day comparison)
    fig, ax = plt.subplots(figsize=(7.0, 3.2))
    hr_n = ue_hr.loc[ue_hr["is_night"]].sort_values("hour_ist")
    xh = np.arange(len(hr_n))
    ax.bar(xh - 0.18, hr_n["contribution_margin"] / 1000.0, width=0.36, label="Store-Night Equal Split (INR K)", color="#6366F1")
    ax.bar(xh + 0.18, hr_n["cm_hourly_slot"] / 1000.0, width=0.36, label="Hourly Slot Split INR 575/hr (INR K)", color="#F59E0B")
    ax.axhline(0, color="#0F172A", linewidth=1)
    ax.set_xticks(xh)
    ax.set_xticklabels([f"{int(h):02d}:00–{int(h)+1:02d}:00\n({int(o):,} ord)" for h, o in zip(hr_n["hour_ist"], hr_n["orders"])])
    ax.set_ylabel("Total Night CM (INR Thousands)")
    ax.set_title("Night Hour-Wise Contribution Margin: Canonical vs Hourly-Slot Allocation", fontweight="bold")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    p3 = FIG_DIR / "ue_night_hourly.png"
    fig.tight_layout()
    fig.savefig(p3, dpi=180)
    plt.close(fig)
    paths["ue_night_hourly"] = p3

    # 4. Experiment Weekly Novelty Decay
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.1))
    ax1.plot(exp_wk["week_num"], exp_wk["treatment_orders_per_user"], marker="o", color="#10B981", lw=2, label="free_delivery")
    ax1.plot(exp_wk["week_num"], exp_wk["control_orders_per_user"], marker="s", color="#64748B", lw=2, label="control")
    ax1.set_title("Night Orders / Assigned User", fontweight="bold")
    ax1.set_xlabel("Week")
    ax1.set_ylabel("Orders / User")
    ax1.legend(frameon=False, fontsize=8)
    ax1.grid(linestyle="--", alpha=0.4)

    bar_cols = ["#10B981" if v > 0 else "#EF4444" for v in exp_wk["lift_pct"]]
    b_nov = ax2.bar(exp_wk["week_num"], exp_wk["lift_pct"], color=bar_cols, width=0.6)
    ax2.axhline(0, color="#0F172A", lw=0.9)
    for b, v in zip(b_nov, exp_wk["lift_pct"]):
        ax2.text(b.get_x() + b.get_width() / 2, v + (0.8 if v >= 0 else -2.5), f"{v:+.1f}%", ha="center", fontsize=7.2)
    ax2.set_title("Weekly Lift % (Novelty Decay)", fontweight="bold")
    ax2.set_xlabel("Week")
    ax2.set_ylabel("Lift (%)")
    ax2.set_ylim(-6, 44)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    p4 = FIG_DIR / "exp_novelty.png"
    fig.tight_layout()
    fig.savefig(p4, dpi=180)
    plt.close(fig)
    paths["exp_novelty"] = p4

    # 5. Bonus B: 4-Week Demand Forecast
    daily_h = (
        sl_n.groupby("order_date_ist", as_index=False)["order_id"]
        .count()
        .rename(columns={"order_id": "night_orders"})
        .sort_values("order_date_ist")
    )
    fc_28d["order_date_ist"] = pd.to_datetime(fc_28d["order_date_ist"])
    fig, ax = plt.subplots(figsize=(7.2, 3.1))
    ax.plot(daily_h["order_date_ist"], daily_h["night_orders"], color="#6366F1", lw=1.6, label="Actual (W9–W16)")
    ax.plot(fc_28d["order_date_ist"], fc_28d["forecast"], color="#10B981", lw=2.0, label="Forecast (W17–W20)")
    ax.fill_between(fc_28d["order_date_ist"], fc_28d["lower_95"], fc_28d["upper_95"], color="#10B981", alpha=0.18, label="95% PI")
    ax.set_title("4-Week Night Demand Forecast (Damped Holt-Winters, Holdout MAPE = 3.12%)", fontweight="bold")
    ax.set_ylabel("Night Orders / Day")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(linestyle="--", alpha=0.4)
    fig.autofmt_xdate(rotation=25)
    p5 = FIG_DIR / "bonus_forecast.png"
    fig.tight_layout()
    fig.savefig(p5, dpi=180)
    plt.close(fig)
    paths["bonus_forecast"] = p5

    # 6. Bonus A: Daytime Orders Pre vs Post
    fig, ax = plt.subplots(figsize=(6.6, 2.9))
    segs = ["Night Customers\n(n=8,968)", "Non-Night Active\n(n=28,612)", "All Non-Night\n(n=33,032)"]
    x = np.arange(len(segs))
    w = 0.32
    ax.bar(x - w / 2, beh_comp["pre_day_orders_per_user"], width=w, label="Pre-Launch (W1–W8)", color="#94A3B8")
    ax.bar(x + w / 2, beh_comp["post_day_orders_per_user"], width=w, label="Post-Launch (W9–W16)", color="#3B82F6")
    for i, (pr, po) in enumerate(zip(beh_comp["pre_day_orders_per_user"], beh_comp["post_day_orders_per_user"])):
        ax.text(i - w / 2, pr + 0.06, f"{pr:.2f}", ha="center", fontsize=7.5)
        ax.text(i + w / 2, po + 0.06, f"{po:.2f}", ha="center", fontsize=7.5)
    ax.set_xticks(x)
    ax.set_xticklabels(segs)
    ax.set_ylim(0, 4.6)
    ax.set_ylabel("Day Orders / Customer")
    ax.set_title("Daytime Order Frequency: Pre-Launch vs Post-Launch (No Daytime Halo Effect)", fontweight="bold")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    p6 = FIG_DIR / "bonus_daytime_behavior.png"
    fig.tight_layout()
    fig.savefig(p6, dpi=180)
    plt.close(fig)
    paths["bonus_daytime_behavior"] = p6

    return paths


def _build_cfo_memo_pdf(charts: dict[str, Path], processed_dir: Path, out_path: Path) -> None:
    """Build strictly one-page executive CFO Memo PDF."""
    ue_nv = pd.read_csv(processed_dir / "ue_night_vs_day.csv").set_index("is_night")
    ue_cn = pd.read_csv(processed_dir / "ue_city_night.csv").set_index("city")
    exp_sum = pd.read_csv(processed_dir / "exp_summary.csv").set_index("metric")
    exp_wk = pd.read_csv(processed_dir / "exp_weekly_novelty.csv")

    night_cm_tot = float(ue_nv.loc[True, "contribution_margin"])
    night_cm_ord = float(ue_nv.loc[True, "cm_per_order"])
    day_cm_ord = float(ue_nv.loc[False, "cm_per_order"])
    day_cm_tot = float(ue_nv.loc[False, "contribution_margin"])
    n_ord = int(ue_nv.loc[True, "orders"])
    w9_lift = float(exp_wk.iloc[0]["lift_pct"])
    w16_lift = float(exp_wk.iloc[-1]["lift_pct"])
    cm_user_diff = float(exp_sum.loc["Night Contribution Margin per Assigned User (INR)", "abs_diff"])

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.45 * inch,
        rightMargin=0.45 * inch,
        topMargin=0.38 * inch,
        bottomMargin=0.35 * inch,
    )
    st_header = ParagraphStyle("H", fontName="Helvetica-Bold", fontSize=14, leading=16, textColor=colors.HexColor("#0F172A"))
    st_meta = ParagraphStyle("M", fontName="Helvetica", fontSize=8.2, leading=10.5, textColor=colors.HexColor("#475569"))
    st_sec = ParagraphStyle("S", fontName="Helvetica-Bold", fontSize=9.3, leading=11.5, textColor=colors.HexColor("#1E3A8A"), spaceBefore=4, spaceAfter=1.5)
    st_p = ParagraphStyle("P", fontName="Helvetica", fontSize=8.1, leading=10.4, textColor=colors.HexColor("#1E293B"), spaceAfter=2)
    st_rec = ParagraphStyle(
        "R", fontName="Helvetica-Bold", fontSize=8.5, leading=11.0,
        textColor=colors.HexColor("#7F1D1D"), backColor=colors.HexColor("#FEF2F2"), borderPadding=4.5, spaceBefore=3, spaceAfter=3,
    )

    story = [
        Paragraph("EXECUTIVE MEMORANDUM — ZIPPTO NIGHT OWL (00:00–04:00 IST)", st_header),
        Paragraph("<b>TO:</b> Chief Financial Officer | <b>FROM:</b> Senior Analytics & Data Science | <b>DATE:</b> Dec 25, 2026 | <b>SCOPE:</b> 316,981 Cleaned Orders (16 Weeks; 8 Weeks Post-Launch)", st_meta),
        Spacer(1, 3),
        Paragraph(
            "DECISION RECOMMENDATION: DO NOT CONTINUE UNCHANGED. Pivot immediately to a RESTRUCTURED NIGHT MODEL — "
            "(1) Terminate Free Delivery immediately, (2) Exit or consolidate Gurugram & Hyderabad night stores, and "
            "(3) Trim operating window to 00:00–02:00 IST while retaining Bengaluru & Mumbai on a INR 25 delivery fee.",
            st_rec,
        ),
        Paragraph("1. Three Strongest Evidence-Based Findings", st_sec),
        Paragraph(
            f"• <b>Night Delivery Is Structurally Margin-Negative Today:</b> Across {n_ord:,} night orders (Weeks 9–16), Night lost "
            f"<b>INR {night_cm_tot:,.0f}</b> (<b>INR {night_cm_ord:,.2f}/order</b>) vs Day's <b>+INR {day_cm_ord:,.2f}/order</b> "
            f"(<b>+INR {day_cm_tot/1e6:,.2f}M</b>). Lower night AOV (INR 475.08 vs 575.30), higher rider cost (INR 58 vs 34.81), and "
            f"INR 2,300/store-night fixed costs (INR 70.23/order across 896 store-nights) erase unit margins.",
            st_p,
        ),
        Paragraph(
            f"• <b>Free Delivery Destroyed Margin & Showed 100% Novelty Decay:</b> Waiving the INR 25 fee lifted overall night orders/user by "
            f"+14.85% (p&lt;0.0001), but weekly lift decayed from <b>+{w9_lift:.1f}% (W9)</b> to <b>{w16_lift:+.2f}% (W16, p=0.994)</b>. "
            f"Free delivery worsened night CM/order from -INR 8.31 to -INR 32.91 and reduced total CM by <b>INR {cm_user_diff:.2f}/assigned user</b> (p=8.4e-6).",
            st_p,
        ),
        Paragraph(
            "• <b>Geographic & Hourly Bifurcation Masks Viable Core:</b> In Control (paying INR 25 fee), <b>Bengaluru (+INR 10.58/order)</b> and "
            "<b>Mumbai (+INR 4.31/order)</b> are already margin-positive! Losses concentrate in <b>Hyderabad (-INR 52.14/order)</b> and "
            "<b>Gurugram (-INR 50.65/order)</b> (83.8% of total loss on 35.1% of volume), and in 02:00–04:00 IST (28.2% of night orders).",
            st_p,
        ),
        Paragraph("2. Customer Behavior & Spillover Reality Check", st_sec),
        Paragraph(
            "Night repeat rate is very strong at <b>85.72%</b> (7,687/8,968 buyers placed 2+ orders) and on-time SLA is <b>80.31%</b> (vs 66.58% day), "
            "confirming genuine product-market fit. However, refund rate is 50% higher at night (<b>2.72% vs 1.81%</b>), and pre-launch DiD analysis + "
            "randomized experiment results confirm <b>zero daytime halo effect</b> (treatment daytime orders +0.033/user, p=0.275). Night cannot be subsidized as a daytime acquisition loss-leader.",
            st_p,
        ),
        Paragraph("3. Financial & Strategic Action Plan", st_sec),
    ]

    action_tbl = _styled_table(
        [
            ["Lever", "Current Baseline (W9–16)", "Recommended Action", "Expected Financial & Operational Impact"],
            ["Free Delivery Promo", "INR 0 fee on 50% users (-INR 32.91 CM/ord)", "End free delivery; charge INR 25 fee (+AOV min)", "Saves ~INR 24.60/order; flips BLR & MUM Control cohorts positive"],
            ["City Footprint", "BLR -INR 1.77, MUM -INR 9.41, GUR -INR 50.65, HYD -INR 52.14", "Keep BLR & MUM (4 stores each); pause/hub GUR & HYD", "Eliminates 83.8% of losses (-INR 529K/8wks); breakeven >=38 ord/store-night"],
            ["Operating Hours", "00–04 IST (02–04 = 28% vol, -INR 595K slot loss)", "Trim to 00:00–02:00 IST (71.8% of night orders)", "Retains 21,077/29,343 orders while halving late-night idle fixed burn"],
            ["Quality / Refunds", "Night refund rate 2.72% vs 1.81% day", "Tighten late-night cold-chain & stock sync", "Recovers ~0.9% GMV leakage (~INR 125K/8wks at full scale)"],
        ],
        col_widths=[1.1 * inch, 1.8 * inch, 2.0 * inch, 2.7 * inch],
        font_size=7.4,
    )
    story.append(action_tbl)
    story.append(Spacer(1, 4))
    story.append(Paragraph("4. Key Business Risks & Final Decision", st_sec))
    story.append(
        Paragraph(
            "<b>Risks:</b> (1) Post-experiment demand plateau (~3,539 orders/wk forecast for W17–20) means organic volume will not rescue low-density stores; "
            "(2) Reinstating INR 25 fee on treatment users may trigger ~10–15% initial churn in price-sensitive cohorts; (3) Fixed INR 2,300/night store lease/staffing "
            "contracts require renegotiation before cutting 02:00–04:00 shifts. <b>Final Actionable Decision:</b> Approve a 4-week restructuring sprint effective Week 17: "
            "sunset free delivery immediately, restrict night hours to 00:00–02:00 IST in Bengaluru & Mumbai (target >=+INR 15/order CM), and suspend Gurugram & Hyderabad "
            "night operations unless consolidated to 1 hub store exceeding 40 orders/night.",
            st_p,
        )
    )
    doc.build(story)


def generate_all_reports(processed_dir: Path = DATA_PROCESSED_DIR, reports_dir: Path = REPORTS_DIR) -> list[Path]:
    """Build all charts and all 6 required PDF deliverables."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    charts = generate_all_charts(processed_dir)
    styles = _setup_styles()

    with open(processed_dir / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(processed_dir / "questions_answers_python.json", "r", encoding="utf-8") as f:
        questions = json.load(f)
    sql_queries = parse_named_queries(SQL_DIR / "business_questions.sql")

    ue_nv = pd.read_csv(processed_dir / "ue_night_vs_day.csv")
    ue_city = pd.read_csv(processed_dir / "ue_city_overall.csv")
    ue_cn = pd.read_csv(processed_dir / "ue_city_night.csv")
    ue_hr = pd.read_csv(processed_dir / "ue_hourly.csv")
    exp_sum = pd.read_csv(processed_dir / "exp_summary.csv")
    exp_wk = pd.read_csv(processed_dir / "exp_weekly_novelty.csv")
    exp_pre = pd.read_csv(processed_dir / "exp_pre_balance.csv")
    beh_comp = pd.read_csv(processed_dir / "bonus_daytime_comparison.csv")
    fc_eval = pd.read_csv(processed_dir / "bonus_forecast_eval.csv")
    fc_4w = pd.read_csv(processed_dir / "bonus_forecast_4w.csv")
    sql_val = pd.read_csv(processed_dir / "sql_vs_python_validation.csv")

    generated: list[Path] = []

    # 1. CFO Memo (Strictly 1 page)
    cfo_path = reports_dir / "cfo_memo.pdf"
    _build_cfo_memo_pdf(charts, processed_dir, cfo_path)
    n_pages = len(PdfReader(str(cfo_path)).pages)
    if n_pages != 1:
        raise RuntimeError(f"CFO memo must be 1 page, got {n_pages} pages!")
    generated.append(cfo_path)

    # Helper to build multi-section PDFs
    def build_pdf(filename: str, story: list[Any]) -> Path:
        p = reports_dir / filename
        doc = SimpleDocTemplate(str(p), pagesize=A4, leftMargin=0.55 * inch, rightMargin=0.55 * inch, topMargin=0.55 * inch, bottomMargin=0.55 * inch)
        doc.build(story)
        generated.append(p)
        return p

    # 2. Data Quality Audit Report
    dq_rows = [["ID", "Category", "Affected", "Before -> After", "Methodology & Validation"]]
    for item in audit["issues"]:
        dq_rows.append([
            item["issue_id"],
            Paragraph(item["category"], styles["Small"]),
            f"{item['affected_rows']:,}",
            f"{item['before_count']:,} -> {item['after_count']:,}",
            Paragraph(f"{item['methodology']} <b>Validation:</b> {item['validation_result']}", styles["Small"]),
        ])
    dq_story = [
        Paragraph("Data Quality Audit Report — Zippto Night Owl", styles["Title"]),
        Paragraph(f"Raw rows: {audit['raw_orders_rows']:,} | Cleaned all-status rows: {audit['cleaned_all_rows']:,} | Valid delivered orders: {audit['delivered_orders']:,}", styles["Subtitle"]),
        Image(str(charts["dq_funnel"]), width=6.6 * inch, height=2.9 * inch),
        Spacer(1, 8),
        Paragraph("Audit Summary of All 9 Identified Data Quality Issues", styles["H1"]),
        _styled_table(dq_rows, col_widths=[0.55 * inch, 1.35 * inch, 0.7 * inch, 1.15 * inch, 3.4 * inch], font_size=7.6),
        Spacer(1, 8),
        Paragraph(
            f"<b>Critical Ordering Dependency:</b> Naive exact-row deduplication removed only {audit['exact_duplicate_rows']:,} rows. "
            f"Standardizing 9 city spelling variants ({audit['city_spellings_standardized']:,} rows) and converting {audit['raw_utc_rows']:,} UTC timestamps "
            f"from legacy_pos to IST (+05:30) BEFORE deduplicating on order_id uncovered all {audit['duplicate_order_id_rows_removed']:,} duplicate order_ids.",
            styles["Body"],
        ),
    ]
    build_pdf("data_quality_audit_report.pdf", dq_story)

    # 3. Unit Economics Report
    nv_tbl_data = [["Period", "Orders", "AOV", "Net Rev/Ord", "Rider/Ord", "Pkg/Ord", "Store/Ord", "CM/Ord", "Total CM"]]
    for _, r in ue_nv.iterrows():
        nv_tbl_data.append([
            r["period"], f"{int(r['orders']):,}", f"INR {r['aov']:,.2f}", f"INR {r['net_rev_per_order']:,.2f}",
            f"INR {r['rider_cost_per_order']:,.2f}", f"INR {r['packaging_cost_per_order']:,.2f}", f"INR {r['store_cost_per_order']:,.2f}",
            f"INR {r['cm_per_order']:,.2f}", f"INR {r['contribution_margin']:,.2f}",
        ])
    cn_tbl_data = [["City", "Night Orders", "AOV", "Net Rev/Ord", "Store Cost/Ord", "CM/Order", "Total Night CM", "Refund-Adj CM/Ord"]]
    for _, r in ue_cn.iterrows():
        cn_tbl_data.append([
            r["city"], f"{int(r['orders']):,}", f"INR {r['aov']:,.2f}", f"INR {r['net_rev_per_order']:,.2f}",
            f"INR {r['store_cost_per_order']:,.2f}", f"INR {r['cm_per_order']:,.2f}", f"INR {r['contribution_margin']:,.2f}", f"INR {r['cm_per_order_refund_adj']:,.2f}",
        ])
    ue_story = [
        Paragraph("Unit Economics Report — Zippto Night Owl (Since Launch)", styles["Title"]),
        Paragraph("Net Revenue = 22% × (GMV − Discount) + Delivery Fee | CM = Net Revenue − Rider − Packaging (INR 7) − Night Store Cost (INR 2,300/store-night).", styles["Subtitle"]),
        Paragraph("1. Night vs Day Profitability", styles["H1"]),
        _styled_table(nv_tbl_data, col_widths=[1.25 * inch, 0.65 * inch, 0.65 * inch, 0.72 * inch, 0.68 * inch, 0.62 * inch, 0.68 * inch, 0.68 * inch, 1.05 * inch], font_size=7.4),
        Spacer(1, 8),
        Paragraph("2. Night Profitability by City & Fee Structure", styles["H1"]),
        _styled_table(cn_tbl_data, col_widths=[0.85 * inch, 0.75 * inch, 0.68 * inch, 0.78 * inch, 0.88 * inch, 0.78 * inch, 1.15 * inch, 1.05 * inch], font_size=7.4),
        Spacer(1, 6),
        Image(str(charts["ue_city_night_cm"]), width=6.6 * inch, height=3.1 * inch),
        Spacer(1, 6),
        Paragraph("3. Hour-Wise Profitability & Store-Night Calendar Methodology", styles["H1"]),
        Paragraph(
            "A complete 896-store-night calendar (16 night-enabled stores × 56 nights, Sep 28 – Nov 22, 2026) was constructed. "
            "Every store-night had between 10 and 66 orders (0 zero-order nights), yielding INR 2,060,800 total night store cost. "
            "Under equal per-order allocation within each store-night, all 4 night hours average ~-INR 21.5/order; under hourly-slot allocation (INR 575/store-hour), "
            "Hour 00 is margin-positive (+INR 6.90/order) while Hour 03 loses -INR 116.10/order.",
            styles["Body"],
        ),
        Image(str(charts["ue_night_hourly"]), width=6.6 * inch, height=2.9 * inch),
    ]
    build_pdf("unit_economics_report.pdf", ue_story)

    # 4. Experiment Analysis Report
    exp_tbl_data = [["Metric", "Treatment", "Control", "Diff", "Lift %", "95% CI (Diff)", "p-value", "Sig"]]
    for _, r in exp_sum.iterrows():
        exp_tbl_data.append([
            Paragraph(r["metric"], styles["Small"]),
            f"{r['treatment']:.4f}", f"{r['control']:.4f}", f"{r['abs_diff']:+.4f}", f"{r['lift_pct']:+.2f}%",
            f"[{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]", f"{r['p_value']:.2e}", "Yes" if r["significant_05"] else "No",
        ])
    wk_tbl_data = [["Week", "Treat Ord", "Ctrl Ord", "Treat/User", "Ctrl/User", "Lift %", "p-value", "Treat CM/User", "Ctrl CM/User"]]
    for _, r in exp_wk.iterrows():
        wk_tbl_data.append([
            f"W{int(r['week_num'])}", f"{int(r['treatment_orders']):,}", f"{int(r['control_orders']):,}",
            f"{r['treatment_orders_per_user']:.4f}", f"{r['control_orders_per_user']:.4f}",
            f"{r['lift_pct']:+.2f}%", f"{r['p_value']:.3e}", f"INR {r['treatment_cm_per_user']:.2f}", f"INR {r['control_cm_per_user']:.2f}",
        ])
    exp_story = [
        Paragraph("Free-Delivery Experiment Analysis Report", styles["Title"]),
        Paragraph("User-level randomized experiment: 21,098 free_delivery vs 20,902 control assigned users (SRM p = 0.339, City chi-sq p = 0.371).", styles["Subtitle"]),
        Paragraph("1. Experiment Summary (User-Level & Customer-Clustered Inference)", styles["H1"]),
        _styled_table(exp_tbl_data, col_widths=[1.85 * inch, 0.72 * inch, 0.72 * inch, 0.68 * inch, 0.68 * inch, 1.35 * inch, 0.68 * inch, 0.38 * inch], font_size=7.1),
        Spacer(1, 8),
        Paragraph("2. Weekly Novelty Effect Decay (Weeks 9–16)", styles["H1"]),
        Image(str(charts["exp_novelty"]), width=6.8 * inch, height=2.85 * inch),
        Spacer(1, 4),
        _styled_table(wk_tbl_data, col_widths=[0.48 * inch, 0.72 * inch, 0.72 * inch, 0.8 * inch, 0.8 * inch, 0.7 * inch, 0.82 * inch, 0.95 * inch, 0.95 * inch], font_size=7.4),
    ]
    build_pdf("experiment_analysis_report.pdf", exp_story)

    # 5. AI Judgment Report
    ai_story = [
        Paragraph("AI Judgment & Verification Report", styles["Title"]),
        Paragraph("Transparent documentation of AI assistance, multi-layer verification, and real errors encountered and resolved.", styles["Subtitle"]),
        Paragraph("1. Where AI Assisted Across the Workflow", styles["H1"]),
        Paragraph(
            "• <b>Data Cleaning & EDA:</b> Authored profiling scripts that uncovered hidden near-duplicate order_ids differing by city spelling/UTC encoding, and automated UTC-to-IST timezone standardization.<br/>"
            "• <b>SQL & PostgreSQL Engineering:</b> Generated the normalized DDL schema, bulk-loading pipeline, store-night calendar table, and all 12 PostgreSQL queries.<br/>"
            "• <b>Statistical Experimentation & Forecasting:</b> Implemented user-level Welch/z-tests, customer-clustered OLS standard errors (statsmodels), pre-launch DiD analysis, and Holt-Winters / OLS 4-week demand forecasting.<br/>"
            "• <b>Interactive Dashboard & Reporting:</b> Built the 7-page Plotly/Streamlit dashboard, safe intent-routed 'Ask the Data' assistant, and automated ReportLab PDF reports.",
            styles["Body"],
        ),
        Paragraph("2. How AI Outputs Were Verified", styles["H1"]),
        Paragraph(
            "• <b>Cross-Engine Parity (PostgreSQL 17 vs Python):</b> Every single one of the 12 business questions was executed independently in PostgreSQL 17 and Python/Pandas and asserted to match within rounding tolerance (100% pass across all 19 validation checks).<br/>"
            "• <b>Domain & Conservation Checks:</b> Verified 0 orphan foreign keys after test-order removal, 100% refund-to-parent linkage (10,005/10,005), 0 pre-launch night orders after IST conversion, and exact store-night fixed cost conservation (896 × INR 2,300 = INR 2,060,800).<br/>"
            "• <b>Automated Unit Tests:</b> Built a pytest suite covering cleaning idempotency, unit economics formulas, SQL/Python parity, experiment inference, and chatbot safety guardrails.",
            styles["Body"],
        ),
        Paragraph("3. Actual AI Errors Encountered & How They Were Corrected", styles["H1"]),
        Paragraph(
            "• <b>Error 1 — Naive Deduplication Assumption & Pandas Mixed Datetime Parsing Error:</b> An initial pandas EDA script called <i>pd.to_datetime()</i> without <i>format='ISO8601'</i>, raising a <i>ValueError</i> on mixed UTC ('...T...Z') and naive IST ('... ...') strings in pandas 3.1. Furthermore, initial raw duplicate checking showed 1,133 exact duplicate rows, whereas deep key profiling revealed 3,702 duplicate <i>order_id</i>s (2,569 differed in city spelling and/or UTC vs IST encoding). <b>Correction:</b> Standardized city names and converted UTC timestamps to IST with <i>format='ISO8601'</i> BEFORE deduplicating on <i>order_id</i>.<br/>"
            "• <b>Error 2 — Incorrect Column Name in Summary Verification Script:</b> An intermediate reporting check referenced <i>total_cm</i> instead of <i>contribution_margin</i> in <i>ue_city_night.csv</i>, causing a <i>KeyError</i>. <b>Correction:</b> Inspected exact schema columns and standardized column naming across <i>unit_economics.py</i> and report generators.<br/>"
            "• <b>Error 3 — PowerShell Inline Quote-Escaping Error:</b> Inline Python diagnostic one-liners failed syntax parsing due to PowerShell double-quote stripping inside <i>-c</i> commands. <b>Correction:</b> Moved logic into clean versioned modules (<i>src/pipeline.py</i>, <i>src/verify_postgres.py</i>) executed via <i>python -m</i>.",
            styles["Body"],
        ),
    ]
    build_pdf("ai_judgment_report.pdf", ai_story)

    # 6. Complete Business Analysis PDF (Master Deliverable)
    q_tbl_data = [["Q#", "Business Question", "Exact Answer", "Business Interpretation"]]
    for q in questions:
        q_tbl_data.append([
            f"Q{q['q_num']}",
            Paragraph(q["question"], styles["Small"]),
            Paragraph(q["answer_summary"], styles["Small"]),
            Paragraph(q["interpretation"], styles["Small"]),
        ])
    sql_val_data = [["Metric", "PostgreSQL 17", "Python", "Match"]]
    for _, r in sql_val.iterrows():
        sql_val_data.append([r["metric"], str(r["postgres_sql"]), str(r["python_value"]), "PASS" if r["exact_match"] else "FAIL"])

    beh_tbl_data = [["Segment", "Users", "Pre Day Ord/U", "Post Day Ord/U", "DiD Change", "Post Day AOV", "Post Day CM/U"]]
    for _, r in beh_comp.iterrows():
        beh_tbl_data.append([
            Paragraph(r["segment"], styles["Small"]), f"{int(r['customers']):,}",
            f"{r['pre_day_orders_per_user']:.3f}", f"{r['post_day_orders_per_user']:.3f}",
            f"{r['did_orders_change']:+.3f}", f"INR {r['post_day_aov']:.2f}", f"INR {r['post_day_cm_per_user']:.2f}",
        ])

    fc_tbl_data = [["Week", "Week Start", "Forecast Orders", "80% PI", "95% PI"]]
    for _, r in fc_4w.iterrows():
        fc_tbl_data.append([
            f"Week {int(r['week_num'])}", str(r["week_start"])[:10], f"{r['forecast_orders']:,.0f}",
            f"[{r['lower_80']:,.0f}, {r['upper_80']:,.0f}]", f"[{r['lower_95']:,.0f}, {r['upper_95']:,.0f}]",
        ])

    master_story = [
        Paragraph("Zippto Night Owl Business Analytics — Complete Technical & Executive Report", styles["Title"]),
        Paragraph("End-to-End Analytics Solution: Data Quality, Unit Economics, 12 Business Questions (PostgreSQL + Python), Experiment Evaluation, Bonus Analyses, and CFO Recommendation.", styles["Subtitle"]),
        Paragraph("Executive Summary & Final Decision", styles["H1"]),
        Paragraph(
            "Across 316,981 cleaned delivered orders (173,726 post-launch in Weeks 9–16), Night Owl (00:00–04:00 IST) generated 29,343 orders (16.89% share) "
            "with an 85.72% customer repeat rate and 80.31% on-time delivery rate, but lost <b>INR 631,513 (-INR 21.52/order)</b> vs Day's <b>+INR 14.03M (+INR 97.17/order)</b>. "
            "Crucially, Bengaluru (+INR 10.58/order) and Mumbai (+INR 4.31/order) are profitable in the Control group (INR 25 fee), whereas Free Delivery (-INR 24.60/order incremental hit) "
            "and low-density cities Hyderabad (-INR 52.14/order) and Gurugram (-INR 50.65/order) drive the losses. We recommend restructuring: eliminate free delivery, restrict hours to 00:00–02:00 IST, "
            "and exit/consolidate Gurugram & Hyderabad.",
            styles["Body"],
        ),
        Paragraph("Section 1: All 12 Mandatory Business Questions & Answers", styles["H1"]),
        _styled_table(q_tbl_data, col_widths=[0.38 * inch, 1.85 * inch, 1.85 * inch, 3.05 * inch], font_size=7.2),
        Spacer(1, 6),
        Paragraph("PostgreSQL 17 vs Python Cross-Validation Summary", styles["H2"]),
        _styled_table(sql_val_data, col_widths=[2.4 * inch, 1.5 * inch, 1.5 * inch, 0.7 * inch], font_size=7.3),
        PageBreak(),
        Paragraph("Section 2: Data Quality Audit", styles["H1"]),
        Image(str(charts["dq_funnel"]), width=6.4 * inch, height=2.7 * inch),
        _styled_table(dq_rows, col_widths=[0.55 * inch, 1.35 * inch, 0.7 * inch, 1.15 * inch, 3.4 * inch], font_size=7.2),
        PageBreak(),
        Paragraph("Section 3: Unit Economics & Store-Night Cost Allocation", styles["H1"]),
        _styled_table(nv_tbl_data, col_widths=[1.25 * inch, 0.65 * inch, 0.65 * inch, 0.72 * inch, 0.68 * inch, 0.62 * inch, 0.68 * inch, 0.68 * inch, 1.05 * inch], font_size=7.3),
        Spacer(1, 6),
        Image(str(charts["ue_city_night_cm"]), width=6.4 * inch, height=2.9 * inch),
        Image(str(charts["ue_night_hourly"]), width=6.4 * inch, height=2.7 * inch),
        PageBreak(),
        Paragraph("Section 4: Experiment Analysis & Novelty Effect", styles["H1"]),
        _styled_table(exp_tbl_data, col_widths=[1.85 * inch, 0.72 * inch, 0.72 * inch, 0.68 * inch, 0.68 * inch, 1.35 * inch, 0.68 * inch, 0.38 * inch], font_size=7.0),
        Spacer(1, 6),
        Image(str(charts["exp_novelty"]), width=6.6 * inch, height=2.7 * inch),
        _styled_table(wk_tbl_data, col_widths=[0.48 * inch, 0.72 * inch, 0.72 * inch, 0.8 * inch, 0.8 * inch, 0.7 * inch, 0.82 * inch, 0.95 * inch, 0.95 * inch], font_size=7.2),
        PageBreak(),
        Paragraph("Section 5: Bonus Analyses (Daytime Behavior & 4-Week Demand Forecast)", styles["H1"]),
        Paragraph("Bonus A: Daytime Behavior of Night Customers (Correlation vs Causation)", styles["H2"]),
        _styled_table(beh_tbl_data, col_widths=[1.75 * inch, 0.65 * inch, 0.95 * inch, 0.95 * inch, 0.85 * inch, 0.95 * inch, 0.95 * inch], font_size=7.3),
        Image(str(charts["bonus_daytime_behavior"]), width=6.2 * inch, height=2.6 * inch),
        Paragraph("Bonus B: 4-Week Night Demand Forecast (Weeks 17–20)", styles["H2"]),
        Image(str(charts["bonus_forecast"]), width=6.4 * inch, height=2.7 * inch),
        _styled_table(fc_tbl_data, col_widths=[0.9 * inch, 1.1 * inch, 1.2 * inch, 1.7 * inch, 1.7 * inch], font_size=7.4),
        PageBreak(),
        Paragraph("Appendix: Exact PostgreSQL Queries (Q1–Q12)", styles["H1"]),
    ]
    for q_key, sql_txt in sql_queries.items():
        master_story.append(Paragraph(f"<b>{q_key}</b>", styles["H2"]))
        safe_sql = sql_txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        master_story.append(Paragraph(safe_sql, styles["Code"]))

    build_pdf("zippto_complete_business_analysis.pdf", master_story)
    return generated


if __name__ == "__main__":
    paths = generate_all_reports()
    for p in paths:
        pages = len(PdfReader(str(p)).pages)
        print(f"Generated {p.name} ({pages} page(s), {p.stat().st_size:,} bytes)")

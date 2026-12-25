"""Comprehensive automated tests for Zippto Night Owl analytics solution."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import pytest
from pypdf import PdfReader

from dashboard.data_loader import apply_filters, compute_dynamic_kpis
from src.chatbot import ZipptoAnalyticsChatbot
from src.config import DATA_PROCESSED_DIR, REPORTS_DIR
from src.customer_behavior import analyze_daytime_behavior_of_night_customers
from src.experiment import run_experiment_analysis
from src.forecasting import run_night_demand_forecast
from src.ingestion import load_raw_dataset


@pytest.fixture(scope="module")
def processed_artifacts():
    raw = load_raw_dataset()
    enriched = pd.read_parquet(DATA_PROCESSED_DIR / "orders_enriched.parquet")
    calendar = pd.read_parquet(DATA_PROCESSED_DIR / "store_night_calendar.parquet")
    orders_all = pd.read_parquet(DATA_PROCESSED_DIR / "orders_cleaned_all.parquet")
    refunds = pd.read_parquet(DATA_PROCESSED_DIR / "refunds.parquet")
    with open(DATA_PROCESSED_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(DATA_PROCESSED_DIR / "questions_answers_python.json", "r", encoding="utf-8") as f:
        questions = json.load(f)
    return {
        "raw": raw,
        "enriched": enriched,
        "calendar": calendar,
        "orders_all": orders_all,
        "refunds": refunds,
        "audit": audit,
        "questions": questions,
    }


def test_data_cleaning_invariants(processed_artifacts):
    audit = processed_artifacts["audit"]
    enriched = processed_artifacts["enriched"]
    refunds = processed_artifacts["refunds"]
    raw = processed_artifacts["raw"]

    assert audit["raw_orders_rows"] == 340249
    assert audit["raw_utc_rows"] == 102224
    assert audit["duplicate_order_id_rows_removed"] == 3702
    assert audit["test_orders_removed_post_dedup"] == 900
    assert audit["delivered_orders"] == 316981
    assert len(enriched) == 316981

    # No duplicate order_ids, no test orders, no orphan FKs
    assert enriched["order_id"].is_unique
    assert not enriched["is_test"].any()
    assert enriched["customer_id"].isin(raw.customers["customer_id"]).all()
    assert enriched["store_id"].isin(raw.stores["store_id"]).all()
    assert enriched["rider_id"].isin(raw.riders["rider_id"]).all()

    # Canonical cities only
    assert set(enriched["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}

    # Zero pre-launch night orders after IST conversion
    assert ((~enriched["since_launch"]) & enriched["is_night"]).sum() == 0

    # All 10,005 refunds linked to delivered orders
    assert len(refunds) == 10005
    assert refunds["parent_order_id"].isin(enriched["order_id"]).all()


def test_unit_economics_and_calendar(processed_artifacts):
    enriched = processed_artifacts["enriched"]
    cal = processed_artifacts["calendar"]

    assert len(cal) == 16 * 56  # 16 night-enabled stores x 56 nights
    assert cal["night_store_cost_inr"].sum() == pytest.approx(896 * 2300.0)
    assert enriched.loc[enriched["since_launch"] & enriched["is_night"], "night_store_cost"].sum() == pytest.approx(896 * 2300.0)

    # Verify net revenue formula on sample
    sample = enriched.iloc[:100]
    expected_nr = 0.22 * (sample["gmv"] - sample["discount"]) + sample["delivery_fee"]
    assert (sample["net_revenue"] - expected_nr).abs().max() < 1e-9

    sl_night = enriched.loc[enriched["since_launch"] & enriched["is_night"]]
    sl_day = enriched.loc[enriched["since_launch"] & ~enriched["is_night"]]
    assert sl_night["contribution_margin"].mean() == pytest.approx(-21.52, abs=0.01)
    assert sl_day["contribution_margin"].mean() == pytest.approx(97.17, abs=0.01)


def test_sql_vs_python_parity():
    val_df = pd.read_csv(DATA_PROCESSED_DIR / "sql_vs_python_validation.csv")
    assert len(val_df) == 19
    assert val_df["exact_match"].all()


def test_experiment_and_bonus_modules(processed_artifacts):
    raw = processed_artifacts["raw"]
    enriched = processed_artifacts["enriched"]
    cal = processed_artifacts["calendar"]

    exp = run_experiment_analysis(raw.customers, raw.experiment_assignment, enriched)
    assert exp["randomization"]["n_total"] == 42000
    assert exp["randomization"]["srm_p_value"] > 0.05
    assert len(exp["weekly_novelty"]) == 8
    assert exp["novelty_trend"]["slope_pct_per_week"] < 0  # Novelty decay

    beh = analyze_daytime_behavior_of_night_customers(raw.customers, enriched)
    assert len(beh["comparison_table"]) == 3

    fc = run_night_demand_forecast(enriched, holdout_days=14)
    assert len(fc["daily_forecast_28d"]) == 28
    assert len(fc["weekly_forecast_4w"]) == 4
    assert fc["evaluation_metrics"].iloc[0]["MAPE_pct"] < 10.0

    bot = ZipptoAnalyticsChatbot(
        enriched, cal, exp, beh, fc, processed_artifacts["audit"], processed_artifacts["questions"]
    )
    res_sql_block = bot.answer("DROP TABLE orders_delivered; SELECT * FROM raw_orders")
    assert "disabled" in res_sql_block["answer"].lower()
    res_city = bot.answer("How is Hyderabad performing at night?")
    assert "Hyderabad" in res_city["answer"] and res_city["data"] is not None


def test_dashboard_filters_and_kpis(processed_artifacts):
    bundle = {
        "enriched": processed_artifacts["enriched"],
        "calendar": processed_artifacts["calendar"].assign(
            week_num=((pd.to_datetime(processed_artifacts["calendar"]["order_date_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
        ),
    }
    filters = {
        "week_range": (9, 16),
        "cities": ["Bengaluru"],
        "hour_bands": ["00:00-03:59 (Night)"],
        "exp_groups": ["control"],
    }
    df_f, cal_f = apply_filters(bundle, filters)
    kpis = compute_dynamic_kpis(df_f, cal_f, filters)
    assert kpis["total_orders"] == 4731
    assert kpis["night_order_share"] == pytest.approx(100.0)
    assert kpis["margin_per_order"] == pytest.approx(10.58, abs=0.05)


def test_pdf_deliverables():
    expected_pdfs = [
        "cfo_memo.pdf",
        "data_quality_audit_report.pdf",
        "unit_economics_report.pdf",
        "experiment_analysis_report.pdf",
        "ai_judgment_report.pdf",
        "zippto_complete_business_analysis.pdf",
    ]
    for name in expected_pdfs:
        p = REPORTS_DIR / name
        assert p.exists(), f"Missing PDF: {name}"
        assert p.stat().st_size > 2000
    cfo_pages = len(PdfReader(str(REPORTS_DIR / "cfo_memo.pdf")).pages)
    assert cfo_pages == 1, f"CFO Memo must be 1 page, got {cfo_pages}"

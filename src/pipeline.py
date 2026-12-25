"""End-to-end execution pipeline for Zippto Night Owl analytics."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import pandas as pd

from src.cleaning import run_cleaning_pipeline
from src.config import DATA_PROCESSED_DIR, REPORTS_DIR
from src.customer_behavior import analyze_daytime_behavior_of_night_customers
from src.experiment import run_experiment_analysis
from src.forecasting import run_night_demand_forecast
from src.ingestion import load_raw_dataset
from src.questions import compute_all_12_questions_python
from src.unit_economics import compute_unit_economics_tables, enrich_orders_with_unit_economics


def run_full_pipeline(
    processed_dir: Path = DATA_PROCESSED_DIR,
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, Any]:
    """Execute cleaning, unit economics, 12 questions, experiment, and bonus modules."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    raw = load_raw_dataset()
    clean_res = run_cleaning_pipeline(raw=raw, output_dir=processed_dir, save_outputs=True)

    enriched, calendar = enrich_orders_with_unit_economics(
        clean_res["orders_delivered"],
        raw.stores,
        raw.cost_rider_by_hour,
        raw.cost_sheet,
    )
    enriched.to_parquet(processed_dir / "orders_enriched.parquet", index=False)
    calendar.to_parquet(processed_dir / "store_night_calendar.parquet", index=False)

    ue_tables = compute_unit_economics_tables(enriched, calendar, since_launch_only=True)
    exp_results = run_experiment_analysis(raw.customers, raw.experiment_assignment, enriched)
    behavior_results = analyze_daytime_behavior_of_night_customers(raw.customers, enriched)
    forecast_results = run_night_demand_forecast(enriched, holdout_days=14)
    questions = compute_all_12_questions_python(
        enriched, calendar, raw.experiment_assignment, clean_res["audit"]
    )

    # Persist key tables for reporting & verification
    ue_tables["night_vs_day"].to_csv(processed_dir / "ue_night_vs_day.csv", index=False)
    ue_tables["city_overall"].to_csv(processed_dir / "ue_city_overall.csv", index=False)
    ue_tables["city_night"].to_csv(processed_dir / "ue_city_night.csv", index=False)
    ue_tables["hourly"].to_csv(processed_dir / "ue_hourly.csv", index=False)
    ue_tables["weekly"].to_csv(processed_dir / "ue_weekly.csv", index=False)

    exp_results["summary"].to_csv(processed_dir / "exp_summary.csv", index=False)
    exp_results["weekly_novelty"].to_csv(processed_dir / "exp_weekly_novelty.csv", index=False)
    exp_results["city_breakdown"].to_csv(processed_dir / "exp_city_breakdown.csv", index=False)
    exp_results["randomization"]["pre_balance"].to_csv(processed_dir / "exp_pre_balance.csv", index=False)

    behavior_results["comparison_table"].to_csv(processed_dir / "bonus_daytime_comparison.csv", index=False)
    behavior_results["tier_breakdown"].to_csv(processed_dir / "bonus_night_tiers.csv", index=False)

    forecast_results["evaluation_metrics"].to_csv(processed_dir / "bonus_forecast_eval.csv", index=False)
    forecast_results["daily_forecast_28d"].to_csv(processed_dir / "bonus_forecast_28d.csv", index=False)
    forecast_results["weekly_forecast_4w"].to_csv(processed_dir / "bonus_forecast_4w.csv", index=False)

    with open(processed_dir / "questions_answers_python.json", "w", encoding="utf-8") as f:
        json.dump(questions, f, indent=2, default=str)

    return {
        "raw": raw,
        "clean": clean_res,
        "enriched": enriched,
        "calendar": calendar,
        "unit_economics": ue_tables,
        "experiment": exp_results,
        "behavior": behavior_results,
        "forecast": forecast_results,
        "questions": questions,
    }


if __name__ == "__main__":
    results = run_full_pipeline()
    print("Pipeline completed successfully.")
    for q in results["questions"]:
        print(f"Q{q['q_num']:02d}: {q['answer_summary']}")

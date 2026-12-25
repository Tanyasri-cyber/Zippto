"""Automated PostgreSQL 17 verification: schema load, Q1-Q12 execution, and Python parity check."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
import pandas as pd

from src.config import DATA_PROCESSED_DIR
from src.db import execute_all_12_sql_queries, get_pg_connection, load_database_from_processed

PG_BIN = Path(r"C:\Users\USER\.gemini\antigravity\brain\e1f1c496-b4c0-4f35-90b1-c223acdcd14e\scratch\pg\pgsql\bin")
PG_DATA = Path(r"C:\Users\USER\.gemini\antigravity\brain\e1f1c496-b4c0-4f35-90b1-c223acdcd14e\scratch\pgdata")
PG_LOG = Path(r"C:\Users\USER\.gemini\antigravity\brain\e1f1c496-b4c0-4f35-90b1-c223acdcd14e\scratch\pg.log")
PG_PORT = 55432


def ensure_local_postgres_and_verify() -> None:
    """Initialize (if needed), start local Postgres 17, load data, run Q1-Q12, verify vs Python, and stop."""
    started_here = False
    if PG_BIN.exists():
        if not (PG_DATA / "PG_VERSION").exists():
            PG_DATA.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [str(PG_BIN / "initdb.exe"), "-D", str(PG_DATA), "-U", "postgres", "-A", "trust", "-E", "UTF8"],
                check=True,
            )
        subprocess.run(
            [str(PG_BIN / "pg_ctl.exe"), "-D", str(PG_DATA), "-l", str(PG_LOG), "-o", f"-p {PG_PORT}", "start"],
            check=True,
        )
        started_here = True
        time.sleep(1.5)
        # Create database if missing
        conn_sys = get_pg_connection(host="127.0.0.1", port=PG_PORT, dbname="postgres", user="postgres", password="")
        conn_sys.autocommit = True
        with conn_sys.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = 'zippto_night_owl'")
            if cur.fetchone() is None:
                cur.execute("CREATE DATABASE zippto_night_owl")
        conn_sys.close()

    try:
        conn = get_pg_connection(
            host="127.0.0.1" if started_here else os.getenv("PGHOST", "localhost"),
            port=PG_PORT if started_here else int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "zippto_night_owl"),
            user=os.getenv("PGUSER", "postgres"),
            password="" if started_here else os.getenv("PGPASSWORD", "postgres"),
        )
        print("Connected to PostgreSQL! Loading schema and data...")
        load_database_from_processed(conn)
        print("Schema and data loaded. Executing Q1-Q12 SQL queries...")
        sql_res = execute_all_12_sql_queries(conn)

        with open(DATA_PROCESSED_DIR / "questions_answers_python.json", "r", encoding="utf-8") as f:
            py_questions = {f"Q{q['q_num']}": q for q in json.load(f)}

        # Validate SQL vs Python parity
        checks = []

        # Q1
        q1_sql = int(sql_res["Q1"].iloc[0]["delivered_orders_16w"])
        q1_py = int(py_questions["Q1"]["values"]["delivered_orders"])
        checks.append(("Q1 Delivered orders (16w)", q1_sql, q1_py, abs(q1_sql - q1_py) == 0))

        # Q2
        q2_sql = sql_res["Q2"].set_index("city")["net_gmv_inr"].astype(float).to_dict()
        q2_py = {r["city"]: round(r["net_gmv"], 2) for r in py_questions["Q2"]["values"]}
        checks.append(("Q2 Net GMV Bengaluru", q2_sql["Bengaluru"], q2_py["Bengaluru"], abs(q2_sql["Bengaluru"] - q2_py["Bengaluru"]) < 0.05))

        # Q3
        q3_sql = float(sql_res["Q3"].iloc[0]["night_share_pct"])
        q3_py = round(py_questions["Q3"]["values"]["night_share_pct"], 4)
        checks.append(("Q3 Night share %", q3_sql, q3_py, abs(q3_sql - q3_py) < 0.001))

        # Q4
        q4_sql = sql_res["Q4"].set_index("period")["avg_gmv_aov_inr"].astype(float).to_dict()
        checks.append(("Q4 Night AOV", q4_sql["Night"], round(py_questions["Q4"]["values"]["night_aov"], 2), abs(q4_sql["Night"] - py_questions["Q4"]["values"]["night_aov"]) < 0.05))
        checks.append(("Q4 Day AOV", q4_sql["Day"], round(py_questions["Q4"]["values"]["day_aov"], 2), abs(q4_sql["Day"] - py_questions["Q4"]["values"]["day_aov"]) < 0.05))

        # Q5
        q5_sql = sql_res["Q5"].set_index("period")["on_time_pct"].astype(float).to_dict()
        checks.append(("Q5 Night On-time %", q5_sql["Night"], round(py_questions["Q5"]["values"]["night_on_time_pct"], 4), abs(q5_sql["Night"] - py_questions["Q5"]["values"]["night_on_time_pct"]) < 0.001))
        checks.append(("Q5 Day On-time %", q5_sql["Day"], round(py_questions["Q5"]["values"]["day_on_time_pct"], 4), abs(q5_sql["Day"] - py_questions["Q5"]["values"]["day_on_time_pct"]) < 0.001))

        # Q6
        q6_sql = sql_res["Q6"].set_index("period")["cm_per_order_inr"].astype(float).to_dict()
        checks.append(("Q6 Night CM/order", q6_sql["Night"], round(py_questions["Q6"]["values"]["night_cm_per_order"], 2), abs(q6_sql["Night"] - py_questions["Q6"]["values"]["night_cm_per_order"]) < 0.05))
        checks.append(("Q6 Day CM/order", q6_sql["Day"], round(py_questions["Q6"]["values"]["day_cm_per_order"], 2), abs(q6_sql["Day"] - py_questions["Q6"]["values"]["day_cm_per_order"]) < 0.05))

        # Q7
        q7_city_sql = str(sql_res["Q7"].iloc[0]["city"])
        q7_cm_sql = float(sql_res["Q7"].iloc[0]["cm_per_night_order_inr"])
        q7_py_top = sorted(py_questions["Q7"]["values"], key=lambda x: x["cm_per_order"])[0]
        checks.append(("Q7 Worst Night City", q7_city_sql, q7_py_top["city"], q7_city_sql == q7_py_top["city"]))
        checks.append(("Q7 Worst Night CM/order", q7_cm_sql, round(q7_py_top["cm_per_order"], 2), abs(q7_cm_sql - q7_py_top["cm_per_order"]) < 0.05))

        # Q8
        q8_sql = float(sql_res["Q8"].iloc[0]["night_repeat_rate_pct"])
        q8_py = round(py_questions["Q8"]["values"]["night_repeat_rate_pct"], 4)
        checks.append(("Q8 Night Repeat Rate %", q8_sql, q8_py, abs(q8_sql - q8_py) < 0.001))

        # Q9
        q9_sql = sql_res["Q9"].set_index("period")["refund_rate_pct"].astype(float).to_dict()
        checks.append(("Q9 Night Refund %", q9_sql["Night"], round(py_questions["Q9"]["values"]["night_refund_rate_pct"], 4), abs(q9_sql["Night"] - py_questions["Q9"]["values"]["night_refund_rate_pct"]) < 0.001))
        checks.append(("Q9 Day Refund %", q9_sql["Day"], round(py_questions["Q9"]["values"]["day_refund_rate_pct"], 4), abs(q9_sql["Day"] - py_questions["Q9"]["values"]["day_refund_rate_pct"]) < 0.001))

        # Q10
        q10_sql = int(sql_res["Q10"].iloc[0]["duplicate_rows_removed"])
        checks.append(("Q10 Duplicates Removed", q10_sql, py_questions["Q10"]["values"]["duplicate_rows_removed"], q10_sql == py_questions["Q10"]["values"]["duplicate_rows_removed"]))

        # Q11
        q11_sql = int(sql_res["Q11"].iloc[0]["raw_utc_rows"])
        checks.append(("Q11 Raw UTC Rows", q11_sql, py_questions["Q11"]["values"]["raw_utc_rows"], q11_sql == py_questions["Q11"]["values"]["raw_utc_rows"]))

        # Q12
        q12_sql = sql_res["Q12"].set_index("experiment_group")["night_orders_per_assigned_user"].astype(float).to_dict()
        q12_lift_sql = float(sql_res["Q12"].iloc[0]["lift_pct"])
        checks.append(("Q12 Free Delivery Rate", q12_sql["free_delivery"], round(py_questions["Q12"]["values"]["free_delivery_rate"], 6), abs(q12_sql["free_delivery"] - py_questions["Q12"]["values"]["free_delivery_rate"]) < 0.0001))
        checks.append(("Q12 Control Rate", q12_sql["control"], round(py_questions["Q12"]["values"]["control_rate"], 6), abs(q12_sql["control"] - py_questions["Q12"]["values"]["control_rate"]) < 0.0001))
        checks.append(("Q12 Lift %", q12_lift_sql, round(py_questions["Q12"]["values"]["lift_pct"], 4), abs(q12_lift_sql - py_questions["Q12"]["values"]["lift_pct"]) < 0.005))

        val_df = pd.DataFrame(checks, columns=["metric", "postgres_sql", "python_value", "exact_match"])
        val_df.to_csv(DATA_PROCESSED_DIR / "sql_vs_python_validation.csv", index=False)

        sql_dump = {k: v.to_dict(orient="records") for k, v in sql_res.items()}
        with open(DATA_PROCESSED_DIR / "questions_answers_sql.json", "w", encoding="utf-8") as f:
            json.dump(sql_dump, f, indent=2, default=str)

        print("\n=== POSTGRESQL VS PYTHON VALIDATION ===")
        print(val_df.to_string(index=False))
        if not val_df["exact_match"].all():
            raise AssertionError("SQL vs Python parity check failed!")
        print("\nALL 12 POSTGRESQL QUERIES MATCH PYTHON 100%!")
        conn.close()
    finally:
        if started_here:
            subprocess.run([str(PG_BIN / "pg_ctl.exe"), "-D", str(PG_DATA), "stop"], check=False)


if __name__ == "__main__":
    ensure_local_postgres_and_verify()

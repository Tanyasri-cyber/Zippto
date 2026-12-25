"""PostgreSQL schema setup, data loading, and SQL execution helpers."""

from __future__ import annotations

import io
import os
import re
from pathlib import Path
from typing import Any
import pandas as pd
import psycopg2
from dotenv import load_dotenv

from src.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, SQL_DIR
from src.ingestion import load_raw_dataset

load_dotenv()


def get_pg_connection(
    host: str | None = None,
    port: int | None = None,
    dbname: str | None = None,
    user: str | None = None,
    password: str | None = None,
):
    """Open a psycopg2 connection using explicit args or environment variables."""
    return psycopg2.connect(
        host=host or os.getenv("PGHOST", "localhost"),
        port=int(port or os.getenv("PGPORT", "5432")),
        dbname=dbname or os.getenv("PGDATABASE", "zippto_night_owl"),
        user=user or os.getenv("PGUSER", "postgres"),
        password=password or os.getenv("PGPASSWORD", "postgres"),
    )


def _copy_df(conn, df: pd.DataFrame, table_name: str, columns: list[str]) -> None:
    buf = io.StringIO()
    df[columns].to_csv(buf, index=False, header=False, na_rep="\\N")
    buf.seek(0)
    with conn.cursor() as cur:
        cur.copy_from(buf, table_name, sep=",", null="\\N", columns=columns)


def load_database_from_processed(
    conn,
    raw_dir: Path = DATA_RAW_DIR,
    processed_dir: Path = DATA_PROCESSED_DIR,
    schema_path: Path = SQL_DIR / "schema.sql",
) -> None:
    """Create PostgreSQL schema and bulk-load raw + cleaned tables."""
    raw = load_raw_dataset(raw_dir)
    orders_all = pd.read_parquet(processed_dir / "orders_cleaned_all.parquet")
    delivered = pd.read_parquet(processed_dir / "orders_delivered.parquet")
    refunds = pd.read_parquet(processed_dir / "refunds.parquet")
    calendar = pd.read_parquet(processed_dir / "store_night_calendar.parquet")

    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    with conn.cursor() as cur:
        cur.execute(schema_sql)
    conn.commit()

    # Load dimensions & cost tables
    _copy_df(conn, raw.stores, "stores", ["store_id", "city", "night_enabled"])
    _copy_df(conn, raw.riders, "riders", ["rider_id", "city"])
    cust = raw.customers.copy()
    cust["signup_date"] = pd.to_datetime(cust["signup_date"]).dt.strftime("%Y-%m-%d")
    _copy_df(conn, cust, "customers", ["customer_id", "city", "signup_date"])

    exp = raw.experiment_assignment.copy()
    exp["assigned_at"] = pd.to_datetime(exp["assigned_at"]).dt.strftime("%Y-%m-%d")
    _copy_df(conn, exp, "experiment_assignment", ["customer_id", "experiment_group", "assigned_at"])

    rc = raw.cost_rider_by_hour.rename(columns={"hour": "hour_ist"})
    _copy_df(conn, rc, "cost_rider_by_hour", ["hour_ist", "rider_cost_per_order"])

    cp_df = pd.DataFrame(
        [
            {"param_key": "gross_margin_on_goods", "param_value": raw.cost_sheet["gross_margin_on_goods"]},
            {"param_key": "packaging_cost_per_order", "param_value": raw.cost_sheet["packaging_cost_per_order"]},
            {
                "param_key": "night_store_cost_per_store_per_night_inr",
                "param_value": raw.cost_sheet["night_store_cost_per_store_per_night_inr"],
            },
        ]
    )
    _copy_df(conn, cp_df, "cost_parameters", ["param_key", "param_value"])

    # Raw orders for Q10 & Q11 SQL auditability
    raw_o = raw.orders.copy()
    raw_o["promised_minutes"] = raw_o["promised_minutes"].astype("int64")
    _copy_df(
        conn,
        raw_o,
        "raw_orders",
        [
            "order_id", "customer_id", "store_id", "rider_id", "city", "created_at",
            "source_system", "status", "gmv", "discount", "delivery_fee", "promo_code",
            "promised_minutes", "delivered_minutes", "is_test",
        ],
    )

    # Cleaned orders_all
    oa = orders_all.copy()
    oa["created_at_ist"] = pd.to_datetime(oa["created_at_ist"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    oa["order_date_ist"] = pd.to_datetime(oa["order_date_ist"]).dt.strftime("%Y-%m-%d")
    _copy_df(
        conn,
        oa,
        "orders_cleaned_all",
        [
            "order_id", "customer_id", "store_id", "rider_id", "city",
            "created_at_ist", "order_date_ist", "hour_ist", "week_num",
            "is_night", "since_launch", "was_utc", "source_system", "status",
            "gmv", "discount", "delivery_fee", "promo_code", "promised_minutes", "delivered_minutes",
        ],
    )

    # Delivered orders
    od = delivered.copy()
    od["created_at_ist"] = pd.to_datetime(od["created_at_ist"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    od["order_date_ist"] = pd.to_datetime(od["order_date_ist"]).dt.strftime("%Y-%m-%d")
    _copy_df(
        conn,
        od,
        "orders_delivered",
        [
            "order_id", "customer_id", "store_id", "rider_id", "city",
            "created_at_ist", "order_date_ist", "hour_ist", "week_num",
            "is_night", "since_launch", "was_utc", "source_system",
            "gmv", "discount", "delivery_fee", "refund_gmv", "net_gmv",
            "is_refunded", "promo_code", "promised_minutes", "delivered_minutes", "is_on_time",
        ],
    )

    # Refunds
    rf = refunds.copy()
    rf = rf.rename(columns={"order_id": "refund_order_id", "created_at_ist": "refunded_at_ist"})
    rf["refunded_at_ist"] = pd.to_datetime(rf["refunded_at_ist"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    _copy_df(
        conn,
        rf,
        "refunds",
        ["refund_order_id", "parent_order_id", "customer_id", "store_id", "city", "refunded_at_ist", "refund_gmv"],
    )

    # Store-night calendar
    cal = calendar.copy()
    cal["order_date_ist"] = pd.to_datetime(cal["order_date_ist"]).dt.strftime("%Y-%m-%d")
    _copy_df(
        conn,
        cal,
        "store_night_calendar",
        [
            "store_id", "order_date_ist", "city", "night_order_count",
            "night_store_cost_inr", "is_zero_order_night", "allocated_cost_per_order",
            "unallocated_zero_order_cost",
        ],
    )
    conn.commit()


def parse_named_queries(sql_path: Path = SQL_DIR / "business_questions.sql") -> dict[str, str]:
    """Parse `-- [Q1]` .. `-- [Q12]` query blocks from SQL file."""
    with open(sql_path, "r", encoding="utf-8") as f:
        text = f.read()
    pattern = re.compile(r"-- \[(Q\d+)\]\s*(.*?)(?=-- \[Q\d+\]|\Z)", re.DOTALL)
    queries = {}
    for match in pattern.finditer(text):
        q_key = match.group(1)
        q_sql = match.group(2).strip().rstrip(";")
        queries[q_key] = q_sql
    return queries


def execute_all_12_sql_queries(conn, sql_path: Path = SQL_DIR / "business_questions.sql") -> dict[str, pd.DataFrame]:
    """Execute Q1..Q12 against PostgreSQL and return result DataFrames."""
    queries = parse_named_queries(sql_path)
    results: dict[str, pd.DataFrame] = {}
    for q_key, sql in queries.items():
        with conn.cursor() as cur:
            cur.execute(sql)
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
            results[q_key] = pd.DataFrame(rows, columns=cols)
    return results

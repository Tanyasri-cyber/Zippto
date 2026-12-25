"""Data ingestion utilities for loading raw Zippto Night Owl datasets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pandas as pd

from src.config import DATA_RAW_DIR


@dataclass
class RawDataset:
    """Container for all raw input tables."""

    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: dict


def load_raw_dataset(raw_dir: Path = DATA_RAW_DIR) -> RawDataset:
    """Load all raw CSV and JSON files without mutating original sources."""
    from src.config import load_cost_sheet

    orders = pd.read_csv(
        raw_dir / "orders.csv",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "gmv": "float64",
            "discount": "float64",
            "delivery_fee": "float64",
            "promo_code": "string",
            "promised_minutes": "float64",
            "delivered_minutes": "float64",
            "is_test": "bool",
        },
    )
    customers = pd.read_csv(
        raw_dir / "customers.csv",
        dtype={"customer_id": "string", "city": "string"},
        parse_dates=["signup_date"],
    )
    stores = pd.read_csv(
        raw_dir / "stores.csv",
        dtype={"store_id": "string", "city": "string", "night_enabled": "bool"},
    )
    riders = pd.read_csv(
        raw_dir / "riders.csv",
        dtype={"rider_id": "string", "city": "string"},
    )
    experiment_assignment = pd.read_csv(
        raw_dir / "experiment_assignment.csv",
        dtype={"customer_id": "string", "experiment_group": "string"},
        parse_dates=["assigned_at"],
    )
    cost_rider_by_hour = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    cost_sheet = load_cost_sheet()

    return RawDataset(
        orders=orders,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_rider_by_hour=cost_rider_by_hour,
        cost_sheet=cost_sheet,
    )

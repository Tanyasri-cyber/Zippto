"""Central configuration, constants, and cost structure loaders for Zippto Night Owl."""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_DIR = PROJECT_ROOT / "sql"

LAUNCH_TIMESTAMP_STR = "2026-09-28 00:00:00"
WEEK1_START_STR = "2026-08-03 00:00:00"
LAST_DATE_STR = "2026-11-22"

NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4  # exclusive: [00:00, 04:00) IST

CITY_STANDARDIZATION = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def load_cost_sheet() -> dict:
    """Load unit economics cost parameters from cost_sheet.json."""
    with open(DATA_RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        return json.load(f)


def load_rider_cost_by_hour() -> pd.DataFrame:
    """Load hourly rider cost table from cost_rider_by_hour.csv."""
    return pd.read_csv(DATA_RAW_DIR / "cost_rider_by_hour.csv")

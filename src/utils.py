"""
utils.py
--------
Shared constants and path helpers for the employee scraper project.

All other modules (scraper, transformer, validator, main) may import
from this module to avoid duplicating path logic.

Author : Data Engineering Team
Date   : 2026-07-04
"""

import os

# ---------------------------------------------------------------------------
# Path Constants
# ---------------------------------------------------------------------------

# Project root is one level up from the src/ directory that contains this file
_MODULE_DIR: str = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT: str = os.path.dirname(_MODULE_DIR)

DATA_DIR: str = os.path.join(PROJECT_ROOT, "data")
LOG_DIR: str = os.path.join(PROJECT_ROOT, "logs")

# Raw downloaded JSON from the API
OUTPUT_JSON: str = os.path.join(DATA_DIR, "employees.json")

# Final cleaned output CSV
OUTPUT_CSV: str = os.path.join(DATA_DIR, "employees_cleaned.csv")

# ---------------------------------------------------------------------------
# Data Schema Constants
# ---------------------------------------------------------------------------

# All fields that must be present in the raw employee data for the pipeline
# to proceed correctly.  Missing fields are logged as warnings; the pipeline
# continues but downstream quality may be reduced.
REQUIRED_COLUMNS: list = [
    "id",
    "first_name",
    "last_name",
    "email",
    "phone",
    "job_title",
    "gender",
    "age",
    "department",
    "salary",
    "years_of_experience",
]

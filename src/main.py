"""
main.py
-------
Single entry point for the Employee Scraper pipeline.

Run from the project root:
    python src/main.py

Pipeline Steps
--------------
1.  Set up the shared logger (file + console).
2.  Download employee data from the Sling Academy API (with retries).
3.  Save the raw response as ``data/employees.json``.
4.  Parse the response into a pandas DataFrame (handles both array and
    wrapped-object API formats).
5.  Validate required columns and log missing values.
6.  Run the full transformation pipeline:
        - Create Full Name
        - Assign designation based on experience
        - Validate phone numbers
        - Cast columns to correct dtypes
        - Format date columns
        - Save as ``data/employees_cleaned.csv``
7.  Log successful completion.

Author : Data Engineering Team
Date   : 2026-07-04
"""

import os
import sys

# ---------------------------------------------------------------------------
# Path bootstrap
# Adds the project root (one level above src/) to sys.path so that
# ``from src.xxx import`` works regardless of the current working directory.
# ---------------------------------------------------------------------------

_SRC_DIR: str = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT: str = os.path.dirname(_SRC_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import pandas as pd  # noqa: E402

from src.scraper import (  # noqa: E402
    fetch_employee_data,
    save_json,
    setup_logger,
    API_URL,
    DATA_DIR,
    OUTPUT_FILE,
)
from src.transformer import run_pipeline  # noqa: E402
from src.validator import (  # noqa: E402
    validate_required_columns,
    handle_missing_values,
    validate_records,
    DataValidationError,
)
from src.utils import OUTPUT_CSV  # noqa: E402


# ---------------------------------------------------------------------------
# Helper — normalise the API response
# ---------------------------------------------------------------------------

def extract_employee_list(data) -> list:
    """
    Return a plain Python list of employee records from the API response,
    regardless of the response envelope format.

    Supported formats
    -----------------
    - **Plain array** (actual live API):
      ``[{"id": 1, ...}, {"id": 2, ...}, ...]``

    - **Wrapped object** (some mock/staging environments):
      ``{"employees": [...]}`` / ``{"users": [...]}`` /
      ``{"data": [...]}`` / ``{"records": [...]}``

    Parameters
    ----------
    data : list or dict
        The parsed JSON returned by ``fetch_employee_data``.

    Returns
    -------
    list
        Flat list of employee record dicts.  Empty list if the format is
        unrecognised.
    """
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("employees", "users", "data", "records"):
            if key in data and isinstance(data[key], list):
                return data[key]

    return []


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Orchestrate the end-to-end employee data pipeline.

    Exits with status code 1 on any unrecoverable error so the pipeline
    can be integrated into CI/CD workflows that check the exit code.
    """
    # ── Setup ────────────────────────────────────────────────────────────
    logger = setup_logger()
    logger.info("=" * 60)
    logger.info("Employee Scraper Pipeline - Started")
    logger.info("=" * 60)

    # Ensure output directories exist before writing anything
    os.makedirs(DATA_DIR, exist_ok=True)

    # ── Step 1: Download API data ─────────────────────────────────────────
    logger.info("Step 1/5 — Fetching employee data from API ...")
    employee_data = fetch_employee_data(url=API_URL, logger=logger)
    if employee_data is None:
        logger.error("Failed to fetch employee data. Aborting pipeline.")
        sys.exit(1)

    # ── Step 2: Save employees.json ───────────────────────────────────────
    logger.info("Step 2/5 — Saving employees.json ...")
    saved = save_json(data=employee_data, filepath=OUTPUT_FILE, logger=logger)
    if not saved:
        logger.error("Failed to save employees.json. Aborting pipeline.")
        sys.exit(1)
    logger.info("employees.json saved to: %s", OUTPUT_FILE)

    # ── Step 3: Parse into DataFrame ─────────────────────────────────────
    logger.info("Step 3/5 — Parsing and validating employee records ...")
    employee_list = extract_employee_list(employee_data)
    if not employee_list:
        logger.error(
            "No employee records could be extracted from the API response. "
            "Aborting pipeline."
        )
        sys.exit(1)

    df = pd.DataFrame(employee_list)
    logger.info("Parsed %d employee records into a DataFrame.", len(df))

    # ── Step 4: Validate ─────────────────────────────────────────────────
    logger.info("Step 4/5 — Validating data ...")

    # Column presence check — log a warning but do not abort; the transformer
    # handles missing columns gracefully.
    try:
        validate_required_columns(df)
    except DataValidationError as exc:
        logger.warning(
            "Column validation warning (pipeline continues): %s", exc
        )

    # Log missing-value counts per column (no rows dropped here)
    df = handle_missing_values(df)

    # Drop records where EVERY critical identity field is simultaneously null
    df = validate_records(df)
    logger.info("Validation complete — %d valid records remaining.", len(df))

    # ── Step 5: Transform and save employees_cleaned.csv ─────────────────
    logger.info("Step 5/5 — Running transformation pipeline ...")
    try:
        run_pipeline(
            input_json_path=OUTPUT_FILE,
            output_csv_path=OUTPUT_CSV,
        )
        logger.info("employees_cleaned.csv saved to: %s", OUTPUT_CSV)
    except Exception as exc:
        logger.error("Transformation pipeline failed: %s", exc, exc_info=True)
        sys.exit(1)

    # ── Done ─────────────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("Employee Scraper Pipeline - Completed Successfully")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()

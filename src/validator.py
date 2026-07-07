"""
validator.py
------------
Data validation layer for the employee scraper project.

Responsibilities
----------------
- Define the project-wide ``DataValidationError`` exception so it can be
  imported by both ``transformer.py`` and the test suite without creating
  circular dependencies.
- Validate that all required columns are present in a DataFrame.
- Log and report missing values (without dropping rows by default).
- Drop records where ALL critical identity fields are simultaneously null.

Design Notes
------------
- This module uses ``logging.getLogger(__name__)`` only.  It does NOT call
  ``logging.basicConfig()``.  The application root logger is configured once
  by ``scraper.setup_logger()`` which is called from ``main.py``.
- Functions are intentionally small and composable so they can be reused
  independently in tests and the main pipeline.

Author : Data Engineering Team
Date   : 2026-07-04
"""

import logging
import pandas as pd

# ---------------------------------------------------------------------------
# Logger
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Custom Exception
# ---------------------------------------------------------------------------


class DataValidationError(Exception):
    """
    Raised when employee data fails a validation check.

    Centralising the exception here means both ``transformer.py`` and the
    test suite can import it from a single, stable location.
    """
    pass


# ---------------------------------------------------------------------------
# Required Columns
# ---------------------------------------------------------------------------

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

# ---------------------------------------------------------------------------
# Validation Functions
# ---------------------------------------------------------------------------


def validate_required_columns(
    df: pd.DataFrame,
    required: list = None,
) -> None:
    """
    Verify that every required column is present in the DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        The employee DataFrame to validate.
    required : list, optional
        Custom list of required column names.  Defaults to
        ``REQUIRED_COLUMNS`` defined at module level.

    Raises
    ------
    DataValidationError
        If one or more required columns are absent.
    """
    if required is None:
        required = REQUIRED_COLUMNS

    missing = [col for col in required if col not in df.columns]
    if missing:
        logger.error("Missing required columns: %s", missing)
        raise DataValidationError(f"Missing required columns: {missing}")

    logger.info("Column validation passed — all %d required columns present.", len(required))


def handle_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """
    Log the count of missing values per column and return the DataFrame.

    This function does **not** drop or fill any rows; it only surfaces
    quality information through the logger so operators are aware of gaps.
    Downstream transformation steps (e.g. ``convert_datatypes``) handle
    nulls using pandas nullable dtypes.

    Parameters
    ----------
    df : pd.DataFrame
        Input employee DataFrame.

    Returns
    -------
    pd.DataFrame
        The same DataFrame (unmodified).
    """
    df = df.copy()
    has_nulls = False
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        if null_count > 0:
            logger.warning(
                "Column '%s' has %d missing value(s) out of %d records.",
                col,
                null_count,
                len(df),
            )
            has_nulls = True

    if not has_nulls:
        logger.info("No missing values detected in any column.")

    return df


def validate_records(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove records where **all** critical identity fields are simultaneously
    null.

    A record where every one of ``id``, ``first_name``, ``last_name``, and
    ``email`` is null is considered unidentifiable and is dropped.  Records
    missing only *some* of these fields are retained (and warned about via
    ``handle_missing_values``).

    Parameters
    ----------
    df : pd.DataFrame
        Input employee DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with unidentifiable records removed.
    """
    critical_cols = ["id", "first_name", "last_name", "email"]
    available = [c for c in critical_cols if c in df.columns]

    if not available:
        logger.warning(
            "None of the critical identity columns (%s) found. "
            "Skipping record validation.",
            critical_cols,
        )
        return df

    before = len(df)
    # Only drop rows where EVERY available critical field is NaN
    df = df.dropna(subset=available, how="all").reset_index(drop=True)
    dropped = before - len(df)

    if dropped > 0:
        logger.warning(
            "Dropped %d record(s) with all critical identity fields missing.",
            dropped,
        )
    else:
        logger.info("Record validation passed — no fully-null identity records found.")

    return df

"""
transformer.py
--------------
Employee Data Transformer Module.

Handles loading, validating, transforming, and saving employee data from
JSON to CSV format, conforming to strict data engineering standards.

Changes from the internship version
------------------------------------
1. Removed ``logging.basicConfig()`` — the application root logger is
   configured once by ``scraper.setup_logger()`` called from ``main.py``.
   Using ``logging.getLogger(__name__)`` is sufficient here.
2. ``DataValidationError`` is now imported from ``src.validator`` instead of
   being defined locally.  This removes duplication and gives the entire
   project a single, stable exception class.
3. A ``sys.path`` guard is added so this module can be imported correctly
   regardless of the current working directory.

Design Note — phone column dtype
---------------------------------
The phone column is kept as ``string`` (object) rather than a numeric type
because the validation step may replace values with the sentinel string
``"Invalid Number"``.  Converting such a mixed column to a numeric dtype
would either coerce valid numbers silently or raise an error.  This is
documented in the project README.

Author : Data Engineering Team
Date   : 2026-07-04
"""

import os
import sys
import logging
from typing import Optional

import pandas as pd

# ---------------------------------------------------------------------------
# Path guard — ensure the project root is on sys.path so that
# ``src.validator`` can be resolved regardless of how this module is imported.
# ---------------------------------------------------------------------------

_MODULE_DIR: str = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT: str = os.path.dirname(_MODULE_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# Import the shared exception from validator (single source of truth)
from src.validator import DataValidationError  # noqa: E402

# ---------------------------------------------------------------------------
# Logger
# Do NOT call logging.basicConfig() here — the root logger is configured
# by setup_logger() in scraper.py, which is invoked from main.py.
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data Loading
# ---------------------------------------------------------------------------


def load_data(file_path: str) -> pd.DataFrame:
    """
    Read raw employee data from a JSON file into a DataFrame.

    The JSON file may contain either:
    - A JSON array of records (the format returned by the live API).
    - Any other structure that ``pd.read_json`` can infer as a table.

    Parameters
    ----------
    file_path : str
        Absolute or relative path to the JSON data file.

    Returns
    -------
    pd.DataFrame
        Raw employee records.

    Raises
    ------
    DataValidationError
        If the file does not exist, is not valid JSON, or contains an
        invalid data structure.
    """
    logger.info("Loading raw employee data from: %s", file_path)

    if not os.path.exists(file_path):
        raise DataValidationError(f"Input file not found at path: {file_path}")

    try:
        # pd.read_json handles both plain arrays and records-oriented objects.
        # An empty file raises ValueError which we catch below.
        df = pd.read_json(file_path)

        if not isinstance(df, pd.DataFrame):
            raise DataValidationError(
                "JSON data is not structured as a list of records."
            )

        logger.info("Loaded %d records with %d columns.", len(df), len(df.columns))
        return df

    except ValueError as exc:
        raise DataValidationError(
            f"Invalid JSON format or empty file: {exc}"
        ) from exc
    except Exception as exc:
        raise DataValidationError(
            f"Unexpected error while loading data: {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# Transformation Functions
# ---------------------------------------------------------------------------


def create_full_name(df: pd.DataFrame) -> pd.DataFrame:
    """
    Combine ``first_name`` and ``last_name`` into a new ``Full Name`` column.

    Missing name parts are treated as empty strings so the concatenation
    always produces a clean result (e.g. ``"Jane"`` when last_name is null).

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with the ``Full Name`` column added.
    """
    logger.info("Creating 'Full Name' column.")
    df = df.copy()

    if "first_name" not in df.columns:
        logger.warning("'first_name' column missing — defaulting to empty string.")
        df["first_name"] = ""
    if "last_name" not in df.columns:
        logger.warning("'last_name' column missing — defaulting to empty string.")
        df["last_name"] = ""

    first = df["first_name"].fillna("").astype(str).str.strip()
    last = df["last_name"].fillna("").astype(str).str.strip()

    # str.strip() removes the leading/trailing space when one name part is empty
    df["Full Name"] = (first + " " + last).str.strip()
    return df


def assign_designation(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create a ``designation`` column based on ``years_of_experience``.

    Mapping rules
    -------------
    - < 3 years          → "System Engineer"
    - 3 ≤ years < 5      → "Data Engineer"
    - 5 ≤ years ≤ 10     → "Senior Data Engineer"
    - > 10 years         → "Lead"
    - null / invalid     → "Unknown"

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with the ``designation`` column added.
    """
    logger.info("Assigning employee designations based on years_of_experience.")
    df = df.copy()

    if "years_of_experience" not in df.columns:
        logger.warning(
            "'years_of_experience' column missing. "
            "All designations will be set to 'Unknown'."
        )
        df["designation"] = "Unknown"
        return df

    def _get_role(exp) -> str:
        """Map a single experience value to the corresponding designation."""
        if pd.isna(exp) or exp is None:
            return "Unknown"
        try:
            val = float(exp)
        except (ValueError, TypeError):
            return "Unknown"

        if val < 0:
            return "Unknown"
        elif val < 3:
            return "System Engineer"
        elif 3 <= val < 5:
            return "Data Engineer"
        elif 5 <= val <= 10:
            return "Senior Data Engineer"
        else:  # val > 10
            return "Lead"

    df["designation"] = df["years_of_experience"].apply(_get_role)
    return df


def validate_phone(df: pd.DataFrame) -> pd.DataFrame:
    """
    Flag phone numbers that contain the extension separator character ``x``.

    Any phone value (case-insensitive) that contains the letter ``x`` is
    replaced with the sentinel string ``"Invalid Number"``.  Null values are
    preserved as-is.

    Design note
    -----------
    The phone column remains a *string* type after this step because it may
    contain the non-numeric sentinel value.  See the project README for a
    full explanation of this design decision.

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with the ``phone`` column validated.
    """
    logger.info("Validating 'phone' column.")
    df = df.copy()

    if "phone" not in df.columns:
        logger.warning("'phone' column missing — skipping phone validation.")
        return df

    df["phone"] = df["phone"].apply(
        lambda val: "Invalid Number"
        if pd.notna(val) and "x" in str(val).lower()
        else val
    )
    return df


def convert_datatypes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Cast columns to their target data types.

    Target types
    ------------
    - ``Full Name``, ``email``, ``gender``, ``job_title``, ``department``,
      ``phone``  → pandas ``string`` (nullable)
    - ``age``, ``years_of_experience``, ``salary``                 → ``Int64``
      (pandas nullable integer — handles NaN without casting to float)

    Non-convertible values are coerced to ``<NA>`` rather than raising an
    exception.

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with updated dtypes.
    """
    logger.info("Converting columns to target data types.")
    df = df.copy()

    # String columns (nullable pandas StringDtype)
    string_cols = ["Full Name", "email", "gender", "job_title", "department"]
    for col in string_cols:
        if col in df.columns:
            df[col] = df[col].astype("string")

    # Nullable integer columns (handles missing values gracefully)
    int_cols = ["age", "years_of_experience", "salary"]
    for col in int_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    # Phone stays as string because it may contain "Invalid Number"
    if "phone" in df.columns:
        df["phone"] = df["phone"].astype("string")

    return df


def format_dates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Format any date columns to the ISO ``YYYY-MM-DD`` string representation.

    Currently handles the ``hire_date`` column if present.  Invalid or null
    dates are coerced to ``<NA>`` (NaT) and serialised as an empty/null
    string in the CSV.

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with formatted date columns.
    """
    logger.info("Formatting date columns.")
    df = df.copy()

    if "hire_date" in df.columns:
        # ``format="mixed"`` handles varying input formats (slashes, dashes …)
        # ``utc=True`` resolves mixed timezone-aware/naive issues
        df["hire_date"] = pd.to_datetime(
            df["hire_date"], errors="coerce", format="mixed", utc=True
        )
        df["hire_date"] = (
            df["hire_date"].dt.strftime("%Y-%m-%d").astype("string")
        )
        logger.info("'hire_date' column formatted to YYYY-MM-DD.")
    else:
        logger.warning("'hire_date' column not present in the dataset — skipping date formatting.")

    return df


def convert_salary_currency(
    df: pd.DataFrame,
    exchange_rate: float,
) -> pd.DataFrame:
    """
    Apply an exchange rate to the ``salary`` column and store the result in
    a new ``salary_converted`` column.

    This step is only executed when ``exchange_rate`` is explicitly provided
    by the caller (i.e. it is not ``None``).  When the salary is already in
    the desired currency, simply omit this call.

    Parameters
    ----------
    df : pd.DataFrame
        Input DataFrame.
    exchange_rate : float
        Multiplicative conversion factor (e.g. 0.92 for USD → EUR).

    Returns
    -------
    pd.DataFrame
        DataFrame with the ``salary_converted`` column added.
    """
    logger.info("Converting salary using exchange rate: %.4f", exchange_rate)
    df = df.copy()

    if "salary" in df.columns:
        df["salary_converted"] = df["salary"] * exchange_rate
    else:
        logger.warning("'salary' column missing — cannot perform salary conversion.")
        df["salary_converted"] = pd.Series(dtype="float64")

    return df


def save_data(df: pd.DataFrame, file_path: str) -> None:
    """
    Persist the cleaned DataFrame as a CSV file.

    Parameters
    ----------
    df : pd.DataFrame
        The cleaned employee DataFrame.
    file_path : str
        Destination CSV path (directories are created if missing).

    Raises
    ------
    DataValidationError
        If the file cannot be written.
    """
    logger.info("Saving cleaned data to: %s", file_path)
    try:
        output_dir = os.path.dirname(file_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        df.to_csv(file_path, index=False)
        logger.info("Cleaned CSV saved successfully.")
    except Exception as exc:
        raise DataValidationError(
            f"Failed to save output CSV to '{file_path}': {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# Pipeline Orchestrator
# ---------------------------------------------------------------------------


def run_pipeline(
    input_json_path: str,
    output_csv_path: str,
    exchange_rate: Optional[float] = None,
) -> pd.DataFrame:
    """
    Execute the complete data transformation pipeline.

    Steps
    -----
    1. Load raw JSON into a DataFrame.
    2. Create the ``Full Name`` derived column.
    3. Assign the ``designation`` based on experience.
    4. Validate and clean the ``phone`` column.
    5. Cast all columns to their target data types.
    6. Format date columns (``hire_date`` if present).
    7. Optionally convert salary currency.
    8. Save the result as a CSV file.

    Parameters
    ----------
    input_json_path : str
        Path to the raw ``employees.json`` file.
    output_csv_path : str
        Path where ``employees_cleaned.csv`` will be written.
    exchange_rate : float, optional
        If provided, a ``salary_converted`` column is added using this rate.

    Returns
    -------
    pd.DataFrame
        The fully processed, cleaned DataFrame.
    """
    logger.info("=" * 50)
    logger.info("Employee Data Transformation Pipeline — Starting")
    logger.info("=" * 50)

    df = load_data(input_json_path)
    df = create_full_name(df)
    df = assign_designation(df)
    df = validate_phone(df)
    df = convert_datatypes(df)
    df = format_dates(df)

    if exchange_rate is not None:
        df = convert_salary_currency(df, exchange_rate)

    save_data(df, output_csv_path)

    logger.info("=" * 50)
    logger.info("Employee Data Transformation Pipeline — Completed")
    logger.info("=" * 50)
    return df


# ---------------------------------------------------------------------------
# Module entry point (for standalone testing)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(script_dir)

    input_path = os.path.join(project_root, "data", "employees.json")
    output_path = os.path.join(project_root, "data", "employees_cleaned.csv")

    try:
        run_pipeline(input_path, output_path)
    except Exception as exc:
        logger.exception("Transformer standalone run failed: %s", exc)

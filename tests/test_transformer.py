"""
test_transformer.py
-------------------
Unit tests for the src.transformer module.

Covers all 10 required test cases defined in the project specification.

Test Cases
----------
TC-02  Verify JSON extraction into a DataFrame.
TC-04  Validate that the processed DataFrame has all expected columns and types.
TC-05  Handle missing/invalid data gracefully.
TC-06  Verify Full Name creation from first_name and last_name.
TC-07  Verify designation mapping based on years_of_experience.
TC-08  Verify phone number validation (numbers with 'x' → "Invalid Number").
TC-09  Verify datatype conversion to correct pandas dtypes.
TC-10  Verify that the cleaned CSV is generated correctly.

Run from project root:
    python -m unittest discover -s tests -v
    python -m pytest tests/ -v

Author : Data Engineering Team
Date   : 2026-07-04
"""

import json
import os
import sys
import tempfile
import unittest

import pandas as pd

# ---------------------------------------------------------------------------
# Ensure the project root is on sys.path
# ---------------------------------------------------------------------------
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_TESTS_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.transformer import (  # noqa: E402
    assign_designation,
    convert_datatypes,
    convert_salary_currency,
    create_full_name,
    format_dates,
    load_data,
    run_pipeline,
    validate_phone,
)
from src.validator import DataValidationError  # noqa: E402


# ---------------------------------------------------------------------------
# Shared fixture
# ---------------------------------------------------------------------------

def _make_sample_df() -> pd.DataFrame:
    """Return a small representative DataFrame used across multiple tests."""
    return pd.DataFrame([
        {
            "id": 1,
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@example.com",
            "gender": "Male",
            "age": 30,
            "job_title": "Software Developer",
            "phone": "123-456-7890",
            "years_of_experience": 2,
            "salary": 80000,
            "department": "Engineering",
            "hire_date": "2024-01-15",
        },
        {
            "id": 2,
            "first_name": "Jane",
            "last_name": "Smith",
            "email": "jane.smith@example.com",
            "gender": "Female",
            "age": "35",              # String number → tests type conversion
            "job_title": "Data Engineer",
            "phone": "987-654-3210x999",  # Contains 'x' → Invalid Number
            "years_of_experience": 4,
            "salary": "100000",       # String number → tests type conversion
            "department": "Data",
            "hire_date": "2021/05/20",
        },
        {
            "id": 3,
            "first_name": "Missing",
            "last_name": "Date",
            "email": "missing.date@example.com",
            "gender": "Male",
            "age": None,              # Null → tests missing value handling
            "job_title": "Architect",
            "phone": "555-555-5555",
            "years_of_experience": 11,
            "salary": 150000,
            "department": "IT",
            "hire_date": None,        # Null date → tests date formatting
        },
    ])


# ---------------------------------------------------------------------------
# Test Class
# ---------------------------------------------------------------------------

class TestEmployeeTransformer(unittest.TestCase):
    """Tests for all transformation functions in src.transformer."""

    def setUp(self) -> None:
        self.mock_df = _make_sample_df()

    # ------------------------------------------------------------------
    # TC-02: Verify JSON extraction
    # ------------------------------------------------------------------

    def test_tc02_json_extraction(self) -> None:
        """
        TC-02 — Verify that a JSON file is correctly read into a DataFrame
        with the expected number of records and key columns.
        """
        sample_records = [
            {
                "id": 1,
                "first_name": "Test",
                "last_name": "User",
                "email": "test@example.com",
                "phone": "123-000-0000",
                "job_title": "Developer",
                "gender": "Male",
                "age": 25,
                "department": "Engineering",
                "salary": 50000,
                "years_of_experience": 2,
            }
        ]
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".json", mode="w", encoding="utf-8"
        ) as fh:
            json.dump(sample_records, fh)
            tmp_path = fh.name

        try:
            df = load_data(tmp_path)
            self.assertIsInstance(df, pd.DataFrame)
            self.assertEqual(len(df), 1, "Should load exactly 1 record.")
            self.assertIn("first_name", df.columns)
            self.assertIn("salary", df.columns)
            self.assertIn("years_of_experience", df.columns)
        finally:
            os.remove(tmp_path)

    # ------------------------------------------------------------------
    # TC-04: Validate expected columns and data types
    # ------------------------------------------------------------------

    def test_tc04_validate_data_structure(self) -> None:
        """
        TC-04 — Verify that the processed DataFrame contains all expected
        columns and that each column has the correct pandas dtype.
        """
        df = create_full_name(self.mock_df)
        df = assign_designation(df)
        df = validate_phone(df)
        df = convert_datatypes(df)
        df = format_dates(df)
        df = convert_salary_currency(df, 0.90)

        expected_columns = [
            "id", "first_name", "last_name", "Full Name",
            "email", "gender", "age", "job_title", "phone",
            "years_of_experience", "salary", "department",
            "hire_date", "designation", "salary_converted",
        ]
        for col in expected_columns:
            self.assertIn(col, df.columns, f"Expected column '{col}' missing.")

        # String columns must use pandas StringDtype
        string_cols = [
            "Full Name", "email", "gender", "job_title",
            "department", "phone", "hire_date",
        ]
        for col in string_cols:
            self.assertEqual(
                df[col].dtype.name,
                "string",
                f"Column '{col}' should be pandas 'string' dtype.",
            )

        # Numeric columns must use nullable Int64
        int_cols = ["age", "years_of_experience", "salary"]
        for col in int_cols:
            self.assertEqual(
                df[col].dtype.name,
                "Int64",
                f"Column '{col}' should be pandas 'Int64' dtype.",
            )

    # ------------------------------------------------------------------
    # TC-05: Handle missing or invalid data
    # ------------------------------------------------------------------

    def test_tc05_handle_missing_or_invalid_data(self) -> None:
        """
        TC-05 — Verify robustness with missing files, invalid JSON,
        bad numeric values, and null dates.
        """
        # 1. Non-existent file raises DataValidationError
        with self.assertRaises(DataValidationError):
            load_data("non_existent_file_xyz.json")

        # 2. Invalid JSON content raises DataValidationError
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".json", mode="w"
        ) as fh:
            fh.write("{invalid_json_here}")
            bad_json_path = fh.name
        try:
            with self.assertRaises(DataValidationError):
                load_data(bad_json_path)
        finally:
            os.remove(bad_json_path)

        # 3. Non-numeric values in numeric columns → coerced to <NA>
        bad_df = pd.DataFrame([
            {"age": "unknown", "years_of_experience": None, "salary": "N/A"}
        ])
        converted = convert_datatypes(bad_df)
        self.assertTrue(pd.isna(converted.loc[0, "age"]))
        self.assertTrue(pd.isna(converted.loc[0, "years_of_experience"]))
        self.assertTrue(pd.isna(converted.loc[0, "salary"]))
        self.assertEqual(converted["age"].dtype.name, "Int64")

        # 4. Null hire_date → stays NA after formatting
        df_dates = format_dates(self.mock_df)
        self.assertTrue(pd.isna(df_dates.loc[2, "hire_date"]))

        # 5. Valid ISO date kept unchanged
        self.assertEqual(df_dates.loc[0, "hire_date"], "2024-01-15")

        # 6. Slash-separated date reformatted to YYYY-MM-DD
        self.assertEqual(df_dates.loc[1, "hire_date"], "2021-05-20")

    # ------------------------------------------------------------------
    # TC-06: Verify Full Name creation
    # ------------------------------------------------------------------

    def test_tc06_full_name_creation(self) -> None:
        """
        TC-06 — Verify Full Name is correctly built from first_name and
        last_name, including handling of null values.
        """
        names_df = pd.DataFrame([
            {"first_name": "John",  "last_name": "Doe"},    # both present
            {"first_name": "Jane",  "last_name": None},     # null last name
            {"first_name": None,    "last_name": "Smith"},  # null first name
            {"first_name": None,    "last_name": None},     # both null
        ])
        result = create_full_name(names_df)

        self.assertEqual(result.loc[0, "Full Name"], "John Doe")
        self.assertEqual(result.loc[1, "Full Name"], "Jane")
        self.assertEqual(result.loc[2, "Full Name"], "Smith")
        self.assertEqual(result.loc[3, "Full Name"], "")

    # ------------------------------------------------------------------
    # TC-07: Verify designation mapping
    # ------------------------------------------------------------------

    def test_tc07_designation_assignment(self) -> None:
        """
        TC-07 — Verify that designation boundaries are applied correctly
        for all experience levels, including edge cases and null values.
        """
        exp_df = pd.DataFrame([
            {"years_of_experience": 0},    # < 3   → System Engineer
            {"years_of_experience": 2.9},  # < 3   → System Engineer
            {"years_of_experience": 3},    # 3–5   → Data Engineer
            {"years_of_experience": 4.5},  # 3–5   → Data Engineer
            {"years_of_experience": 5},    # 5–10  → Senior Data Engineer
            {"years_of_experience": 10},   # 5–10  → Senior Data Engineer
            {"years_of_experience": 11},   # > 10  → Lead
            {"years_of_experience": None}, # null  → Unknown
        ])
        result = assign_designation(exp_df)

        expected = [
            "System Engineer",
            "System Engineer",
            "Data Engineer",
            "Data Engineer",
            "Senior Data Engineer",
            "Senior Data Engineer",
            "Lead",
            "Unknown",
        ]
        self.assertEqual(list(result["designation"]), expected)

    # ------------------------------------------------------------------
    # TC-08: Verify phone number validation (standalone)
    # ------------------------------------------------------------------

    def test_tc08_phone_validation(self) -> None:
        """
        TC-08 — Verify that phone numbers containing the extension
        character 'x' (any case) are replaced with 'Invalid Number',
        while valid numbers and nulls are left unchanged.
        """
        phone_df = pd.DataFrame([
            {"phone": "123-456-7890"},         # valid — no x
            {"phone": "987-654-3210x999"},     # invalid — lowercase x
            {"phone": "001-966-861-0065x493"}, # invalid — lowercase x
            {"phone": "+1-971-533-4552X1542"}, # invalid — uppercase X
            {"phone": "881.633.0107"},         # valid — no x
            {"phone": None},                   # null — must stay null
        ])
        result = validate_phone(phone_df)

        self.assertEqual(result.loc[0, "phone"], "123-456-7890")
        self.assertEqual(result.loc[1, "phone"], "Invalid Number")
        self.assertEqual(result.loc[2, "phone"], "Invalid Number")
        self.assertEqual(result.loc[3, "phone"], "Invalid Number")
        self.assertEqual(result.loc[4, "phone"], "881.633.0107")
        self.assertTrue(pd.isna(result.loc[5, "phone"]))

    # ------------------------------------------------------------------
    # TC-09: Verify datatype conversion (standalone)
    # ------------------------------------------------------------------

    def test_tc09_datatype_conversion(self) -> None:
        """
        TC-09 — Verify that string-encoded numbers are cast to Int64,
        that null numerics become <NA>, and that text columns become
        the pandas string dtype.
        """
        df = create_full_name(self.mock_df)
        df = convert_datatypes(df)

        # age "35" (string) → Int64(35)
        self.assertEqual(df["age"].dtype.name, "Int64")
        self.assertEqual(df.loc[1, "age"], 35)

        # salary "100000" (string) → Int64(100000)
        self.assertEqual(df["salary"].dtype.name, "Int64")
        self.assertEqual(df.loc[1, "salary"], 100000)

        # None age → <NA>
        self.assertTrue(pd.isna(df.loc[2, "age"]))

        # String columns use pandas StringDtype
        self.assertEqual(df["email"].dtype.name, "string")
        self.assertEqual(df["Full Name"].dtype.name, "string")
        self.assertEqual(df["phone"].dtype.name, "string")

    # ------------------------------------------------------------------
    # TC-10: Verify cleaned CSV generation
    # ------------------------------------------------------------------

    def test_tc10_csv_generation(self) -> None:
        """
        TC-10 — Run the full ``run_pipeline`` and verify that the output
        CSV file exists, is non-empty, and contains the expected derived
        columns with correct values.
        """
        sample_records = [
            {
                "id": 1,
                "first_name": "Alice",
                "last_name": "Brown",
                "email": "alice@example.com",
                "phone": "555-1234",
                "job_title": "Engineer",
                "gender": "Female",
                "age": 28,
                "department": "IT",
                "salary": 70000,
                "years_of_experience": 6,
            }
        ]
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".json", mode="w", encoding="utf-8"
        ) as fh:
            json.dump(sample_records, fh)
            json_path = fh.name

        # NamedTemporaryFile on Windows can't be re-opened while open,
        # so we close it first then use the path.
        csv_path = json_path.replace(".json", "_cleaned.csv")

        try:
            run_pipeline(input_json_path=json_path, output_csv_path=csv_path)

            # File must exist and be non-empty
            self.assertTrue(os.path.isfile(csv_path), "Cleaned CSV file must exist.")
            self.assertGreater(
                os.path.getsize(csv_path), 0, "Cleaned CSV must not be empty."
            )

            # Load and validate content
            result_df = pd.read_csv(csv_path)
            self.assertGreater(len(result_df), 0, "CSV must contain at least one row.")
            self.assertIn("Full Name", result_df.columns)
            self.assertIn("designation", result_df.columns)
            self.assertEqual(result_df.loc[0, "Full Name"], "Alice Brown")
            # 6 years_of_experience → Senior Data Engineer
            self.assertEqual(result_df.loc[0, "designation"], "Senior Data Engineer")

        finally:
            for path in (json_path, csv_path):
                if os.path.exists(path):
                    os.remove(path)

    # ------------------------------------------------------------------
    # Additional functional tests
    # ------------------------------------------------------------------

    def test_salary_conversion(self) -> None:
        """Verify salary currency conversion preserves nulls."""
        salary_df = pd.DataFrame([
            {"salary": 100000},
            {"salary": None},
        ])
        result = convert_salary_currency(salary_df, 0.90)

        self.assertAlmostEqual(result.loc[0, "salary_converted"], 90000.0)
        self.assertTrue(pd.isna(result.loc[1, "salary_converted"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)

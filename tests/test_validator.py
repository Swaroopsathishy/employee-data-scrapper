"""
test_validator.py
-----------------
Unit tests for the src.validator module.

Covers:
- DataValidationError exception class
- validate_required_columns()
- handle_missing_values()
- validate_records()

Run from project root:
    python -m unittest discover -s tests -v
    python -m pytest tests/ -v

Author : Data Engineering Team
Date   : 2026-07-04
"""

import os
import sys
import unittest

import pandas as pd

# ---------------------------------------------------------------------------
# Ensure the project root is on sys.path
# ---------------------------------------------------------------------------
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_TESTS_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.validator import (  # noqa: E402
    DataValidationError,
    REQUIRED_COLUMNS,
    handle_missing_values,
    validate_records,
    validate_required_columns,
)


class TestValidator(unittest.TestCase):
    """Tests for the data validation layer."""

    def setUp(self) -> None:
        """A minimal DataFrame that satisfies all required columns."""
        self.valid_df = pd.DataFrame([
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
        ])

    # ------------------------------------------------------------------
    # DataValidationError
    # ------------------------------------------------------------------

    def test_data_validation_error_is_exception(self) -> None:
        """DataValidationError must be a subclass of Exception."""
        self.assertTrue(issubclass(DataValidationError, Exception))

    def test_data_validation_error_message(self) -> None:
        """DataValidationError preserves its message correctly."""
        exc = DataValidationError("test error message")
        self.assertEqual(str(exc), "test error message")

    # ------------------------------------------------------------------
    # validate_required_columns
    # ------------------------------------------------------------------

    def test_required_columns_valid(self) -> None:
        """No exception is raised when all required columns are present."""
        try:
            validate_required_columns(self.valid_df)
        except DataValidationError:
            self.fail("validate_required_columns raised unexpectedly on a valid DataFrame.")

    def test_required_columns_missing_one(self) -> None:
        """DataValidationError is raised when a single column is missing."""
        df = self.valid_df.drop(columns=["email"])
        with self.assertRaises(DataValidationError) as ctx:
            validate_required_columns(df)
        self.assertIn("email", str(ctx.exception))

    def test_required_columns_missing_multiple(self) -> None:
        """DataValidationError is raised when multiple columns are missing."""
        df = self.valid_df.drop(columns=["salary", "years_of_experience"])
        with self.assertRaises(DataValidationError):
            validate_required_columns(df)

    def test_required_columns_empty_dataframe(self) -> None:
        """An empty DataFrame (no columns) raises DataValidationError."""
        df = pd.DataFrame()
        with self.assertRaises(DataValidationError):
            validate_required_columns(df)

    def test_required_columns_custom_list(self) -> None:
        """A custom required list can be passed instead of the default."""
        df = pd.DataFrame([{"name": "Alice", "age": 30}])
        # Should pass when checking only ["name", "age"]
        validate_required_columns(df, required=["name", "age"])
        # Should fail when checking for "email"
        with self.assertRaises(DataValidationError):
            validate_required_columns(df, required=["name", "email"])

    # ------------------------------------------------------------------
    # handle_missing_values
    # ------------------------------------------------------------------

    def test_handle_missing_values_returns_dataframe(self) -> None:
        """handle_missing_values must return a pd.DataFrame."""
        result = handle_missing_values(self.valid_df)
        self.assertIsInstance(result, pd.DataFrame)

    def test_handle_missing_values_does_not_drop_rows(self) -> None:
        """handle_missing_values must NOT drop any rows."""
        df = pd.DataFrame([
            {"id": 1, "name": None},
            {"id": 2, "name": "Alice"},
            {"id": 3, "name": None},
        ])
        result = handle_missing_values(df)
        self.assertEqual(len(result), 3, "No rows should be dropped by handle_missing_values.")

    def test_handle_missing_values_no_mutation(self) -> None:
        """The original DataFrame must not be modified in place."""
        df = pd.DataFrame([{"id": 1, "name": None}])
        original_len = len(df)
        handle_missing_values(df)
        self.assertEqual(len(df), original_len)

    # ------------------------------------------------------------------
    # validate_records
    # ------------------------------------------------------------------

    def test_validate_records_drops_all_null_identity(self) -> None:
        """
        Rows where all of id, first_name, last_name, email are null
        must be dropped.
        """
        df = pd.DataFrame([
            {
                "id": None,
                "first_name": None,
                "last_name": None,
                "email": None,
            },  # all null — should be dropped
            {
                "id": 1,
                "first_name": "Alice",
                "last_name": "B",
                "email": "a@b.com",
            },  # valid — kept
        ])
        result = validate_records(df)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["first_name"], "Alice")

    def test_validate_records_keeps_partial_identity(self) -> None:
        """
        Rows with at least one non-null critical field are kept.
        """
        df = pd.DataFrame([
            {"id": 1, "first_name": None, "last_name": None, "email": None},
            {"id": None, "first_name": None, "last_name": None, "email": "x@y.com"},
        ])
        result = validate_records(df)
        self.assertEqual(len(result), 2, "Partial identity rows must not be dropped.")

    def test_validate_records_no_changes_when_all_valid(self) -> None:
        """No rows are dropped when all records have at least one identity field."""
        result = validate_records(self.valid_df)
        self.assertEqual(len(result), len(self.valid_df))

    def test_validate_records_returns_dataframe(self) -> None:
        """validate_records must return a pd.DataFrame."""
        result = validate_records(self.valid_df)
        self.assertIsInstance(result, pd.DataFrame)

    def test_validate_records_missing_critical_columns(self) -> None:
        """
        When none of the critical columns exist, no rows are dropped
        (function skips gracefully).
        """
        df = pd.DataFrame([{"foo": 1}, {"foo": 2}])
        result = validate_records(df)
        self.assertEqual(len(result), 2)

    # ------------------------------------------------------------------
    # REQUIRED_COLUMNS constant
    # ------------------------------------------------------------------

    def test_required_columns_constant_has_expected_fields(self) -> None:
        """REQUIRED_COLUMNS must include all 11 fields from the spec."""
        expected_fields = [
            "id", "first_name", "last_name", "email", "phone",
            "job_title", "gender", "age", "department",
            "salary", "years_of_experience",
        ]
        for field in expected_fields:
            self.assertIn(
                field,
                REQUIRED_COLUMNS,
                f"'{field}' must be in REQUIRED_COLUMNS.",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""
test_scraper.py
---------------
Unit tests for the src.scraper module.

Tests are written with Python's built-in ``unittest`` framework and
use ``unittest.mock`` to avoid hitting the live network during CI runs.

Test Cases
----------
TC-01  Verify that a successful API call returns HTTP 200 and valid data.
TC-02  Verify that employees.json is created and contains valid JSON.
TC-03  Verify that the saved file is non-empty.
Extra  Error-path scenarios (ConnectionError, Timeout, 404, bad path).
Extra  ``setup_logger`` sanity checks.

Run from project root:
    python -m unittest discover -s tests -v
    python -m pytest tests/ -v

Author : Data Engineering Team
Date   : 2026-07-01  (updated 2026-07-04 for integrated project)
"""

import json
import logging
import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

# ---------------------------------------------------------------------------
# Ensure the project root is on sys.path so imports work regardless of CWD
# ---------------------------------------------------------------------------
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_TESTS_DIR)

if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from src.scraper import (  # noqa: E402
    API_URL,
    fetch_employee_data,
    save_json,
    setup_logger,
)

# ---------------------------------------------------------------------------
# Shared fixture data
# ---------------------------------------------------------------------------

SAMPLE_EMPLOYEE_PAYLOAD: dict = {
    "success": True,
    "total_employees": 2,
    "employees": [
        {
            "id": 1,
            "first_name": "Alice",
            "last_name": "Smith",
            "email": "alice.smith@example.com",
            "department": "Engineering",
            "salary": 95000,
        },
        {
            "id": 2,
            "first_name": "Bob",
            "last_name": "Jones",
            "email": "bob.jones@example.com",
            "department": "Marketing",
            "salary": 72000,
        },
    ],
}


# ---------------------------------------------------------------------------
# Helper — build a mock requests.Response
# ---------------------------------------------------------------------------

def _make_mock_response(
    status_code: int = 200,
    json_payload: dict = None,
    raise_for_status_exc=None,
) -> Mock:
    """
    Construct a :class:`unittest.mock.Mock` that mimics a
    :class:`requests.Response` object.

    Parameters
    ----------
    status_code : int
        HTTP status code to return.
    json_payload : dict, optional
        Data returned by ``.json()``.  Defaults to ``SAMPLE_EMPLOYEE_PAYLOAD``.
    raise_for_status_exc : Exception or None
        If provided, ``.raise_for_status()`` will raise this exception.

    Returns
    -------
    Mock
    """
    if json_payload is None:
        json_payload = SAMPLE_EMPLOYEE_PAYLOAD

    mock_resp = Mock()
    mock_resp.status_code = status_code

    if raise_for_status_exc is not None:
        mock_resp.raise_for_status.side_effect = raise_for_status_exc
    else:
        mock_resp.raise_for_status.return_value = None

    mock_resp.json.return_value = json_payload
    return mock_resp


# ---------------------------------------------------------------------------
# Test Suite
# ---------------------------------------------------------------------------

class TestFetchEmployeeData(unittest.TestCase):
    """Tests for :func:`src.scraper.fetch_employee_data`."""

    def setUp(self) -> None:
        """Silence the scraper logger during tests to keep output clean."""
        self.logger = logging.getLogger("employee_scraper_test")
        self.logger.addHandler(logging.NullHandler())
        self.logger.propagate = False

    # ------------------------------------------------------------------
    # TC-01: Successful request → HTTP 200 + valid JSON payload
    # ------------------------------------------------------------------

    @patch("src.scraper.requests.get")
    def test_tc01_api_returns_http_200(self, mock_get: MagicMock) -> None:
        """
        TC-01 — Verify that a successful API request returns status 200
        and that ``fetch_employee_data`` returns a non-None dictionary.
        """
        mock_get.return_value = _make_mock_response(status_code=200)

        result = fetch_employee_data(url=API_URL, logger=self.logger)

        # The function must have called requests.get exactly once
        mock_get.assert_called_once_with(API_URL, timeout=unittest.mock.ANY)

        # The status code of the mock response must be 200
        self.assertEqual(mock_get.return_value.status_code, 200)

        # The returned value must be a non-None dictionary
        self.assertIsNotNone(result, "fetch_employee_data should return data on HTTP 200")
        self.assertIsInstance(result, dict)

    @patch("src.scraper.requests.get")
    def test_tc01_returned_payload_has_expected_keys(
        self, mock_get: MagicMock
    ) -> None:
        """
        TC-01 (extended) — The returned JSON payload must contain the
        keys present in the sample fixture.
        """
        mock_get.return_value = _make_mock_response(status_code=200)

        result = fetch_employee_data(url=API_URL, logger=self.logger)

        self.assertIn("success", result)
        self.assertIn("employees", result)
        self.assertTrue(result["success"])

    # ------------------------------------------------------------------
    # TC-02: employees.json is created and contains valid JSON
    # ------------------------------------------------------------------

    def test_tc02_employees_json_created_with_valid_json(self) -> None:
        """
        TC-02 — Verify that ``save_json`` creates the output file and
        that the file contains syntactically valid JSON matching the
        input data.
        """
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = os.path.join(tmp_dir, "employees.json")

            success = save_json(
                data=SAMPLE_EMPLOYEE_PAYLOAD,
                filepath=output_path,
                logger=self.logger,
            )

            # save_json must return True on success
            self.assertTrue(success, "save_json should return True on success")

            # The file must exist on disk
            self.assertTrue(
                os.path.isfile(output_path),
                f"Expected output file to exist at: {output_path}",
            )

            # The file must contain syntactically valid JSON
            with open(output_path, "r", encoding="utf-8") as fh:
                try:
                    loaded = json.load(fh)
                except json.JSONDecodeError as exc:
                    self.fail(f"employees.json is not valid JSON: {exc}")

            # The loaded data must match what was saved
            self.assertEqual(
                loaded,
                SAMPLE_EMPLOYEE_PAYLOAD,
                "Saved JSON does not match the original payload",
            )

    @patch("src.scraper.requests.get")
    def test_tc02_full_pipeline_creates_valid_json(
        self, mock_get: MagicMock
    ) -> None:
        """
        TC-02 (integration) — Run fetch + save together and confirm the
        file produced is valid JSON.
        """
        mock_get.return_value = _make_mock_response(status_code=200)

        fetched = fetch_employee_data(url=API_URL, logger=self.logger)
        self.assertIsNotNone(fetched)

        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = os.path.join(tmp_dir, "employees.json")
            save_json(data=fetched, filepath=output_path, logger=self.logger)

            with open(output_path, "r", encoding="utf-8") as fh:
                try:
                    json.load(fh)  # must not raise
                except json.JSONDecodeError as exc:
                    self.fail(f"Pipeline output is not valid JSON: {exc}")

    # ------------------------------------------------------------------
    # TC-03: Downloaded file is valid JSON, has .json extension, and is NOT empty
    # ------------------------------------------------------------------

    def test_tc03_saved_file_is_not_empty(self) -> None:
        """
        TC-03 - Verify that the file written by ``save_json`` is not
        empty (i.e. has non-zero byte size, ends with '.json' extension,
        is a valid JSON format, and can be parsed successfully).
        """
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = os.path.join(tmp_dir, "employees.json")

            save_json(
                data=SAMPLE_EMPLOYEE_PAYLOAD,
                filepath=output_path,
                logger=self.logger,
            )

            # 1. Validate file extension
            _, ext = os.path.splitext(output_path)
            self.assertEqual(
                ext.lower(),
                ".json",
                f"File extension must be '.json', got '{ext}'"
            )

            # 2. File size must be greater than zero bytes
            file_size = os.path.getsize(output_path)
            self.assertGreater(
                file_size,
                0,
                "employees.json must not be an empty file",
            )

            # 3. Validate valid JSON format and successful parsing
            with open(output_path, "r", encoding="utf-8") as fh:
                try:
                    content = json.load(fh)
                    parsing_success = True
                except json.JSONDecodeError as exc:
                    parsing_success = False
                    self.fail(f"File content is not a valid JSON: {exc}")

            self.assertTrue(parsing_success, "JSON parsing should complete successfully")
            self.assertTrue(
                len(content) > 0,
                "employees.json must contain at least one JSON key",
            )

    def test_tc03_saved_file_employees_list_non_empty(self) -> None:
        """
        TC-03 (extended) — The 'employees' list inside the saved file
        must contain at least one record.
        """
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_path = os.path.join(tmp_dir, "employees.json")
            save_json(
                data=SAMPLE_EMPLOYEE_PAYLOAD,
                filepath=output_path,
                logger=self.logger,
            )

            with open(output_path, "r", encoding="utf-8") as fh:
                content = json.load(fh)

            employees = content.get("employees", [])
            self.assertGreater(
                len(employees),
                0,
                "The 'employees' list in the saved JSON must not be empty",
            )

    # ------------------------------------------------------------------
    # Error handling / retry tests
    # ------------------------------------------------------------------

    @patch("src.scraper.time.sleep", return_value=None)   # skip real waits
    @patch("src.scraper.requests.get")
    def test_connection_error_triggers_retry(
        self, mock_get: MagicMock, _mock_sleep: MagicMock
    ) -> None:
        """
        A ConnectionError on every attempt should exhaust retries and
        return None without crashing.
        """
        from requests.exceptions import ConnectionError as ReqConnError

        mock_get.side_effect = ReqConnError("Network unreachable")

        result = fetch_employee_data(url=API_URL, logger=self.logger)

        self.assertIsNone(result, "Should return None after exhausting retries")
        # requests.get should have been called MAX_RETRIES times
        from src.scraper import MAX_RETRIES
        self.assertEqual(mock_get.call_count, MAX_RETRIES)

    @patch("src.scraper.time.sleep", return_value=None)
    @patch("src.scraper.requests.get")
    def test_timeout_error_triggers_retry(
        self, mock_get: MagicMock, _mock_sleep: MagicMock
    ) -> None:
        """
        A Timeout on every attempt should exhaust retries and return None.
        """
        from requests.exceptions import Timeout as ReqTimeout

        mock_get.side_effect = ReqTimeout("Request timed out")

        result = fetch_employee_data(url=API_URL, logger=self.logger)

        self.assertIsNone(result)

    @patch("src.scraper.requests.get")
    def test_404_does_not_retry(self, mock_get: MagicMock) -> None:
        """
        A client-side HTTP error (404) is not retryable and should
        cause an immediate return of None after the first attempt.
        """
        from requests.exceptions import HTTPError

        mock_response = _make_mock_response(
            status_code=404,
            raise_for_status_exc=HTTPError(
                response=Mock(status_code=404)
            ),
        )
        mock_get.return_value = mock_response

        result = fetch_employee_data(url=API_URL, logger=self.logger)

        self.assertIsNone(result)
        # Must have attempted only once (no retry for client errors)
        mock_get.assert_called_once()

    def test_save_json_returns_false_on_bad_path(self) -> None:
        """
        ``save_json`` should return False gracefully when the destination
        path is invalid (e.g., points to a location that cannot be created).
        """
        bad_path = os.path.join("\0invalid", "employees.json")

        result = save_json(
            data=SAMPLE_EMPLOYEE_PAYLOAD,
            filepath=bad_path,
            logger=self.logger,
        )

        self.assertFalse(result, "save_json should return False for invalid paths")


# ---------------------------------------------------------------------------
# Logger sanity checks
# ---------------------------------------------------------------------------

class TestSetupLogger(unittest.TestCase):
    """Sanity checks for :func:`src.scraper.setup_logger`."""

    def test_logger_returns_logger_instance(self) -> None:
        """setup_logger must return a logging.Logger."""
        logger = setup_logger(name="test_setup_logger_unique")
        self.assertIsInstance(logger, logging.Logger)

    def test_logger_idempotent(self) -> None:
        """Calling setup_logger twice with the same name must not
        duplicate handlers."""
        name = "test_idempotent_logger"
        logger1 = setup_logger(name=name)
        initial_handler_count = len(logger1.handlers)
        logger2 = setup_logger(name=name)

        self.assertIs(logger1, logger2)
        self.assertEqual(len(logger2.handlers), initial_handler_count)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""
scraper.py
----------
Employee data scraper module.

Downloads employee JSON data from the Sling Academy sample API,
handles errors gracefully, and persists the result to the local
data directory.

Author : Data Engineering Team
Date   : 2026-07-01
"""

import json
import logging
import os
import time
from typing import Optional

import requests
from requests.exceptions import (
    ConnectionError,
    HTTPError,
    RequestException,
    Timeout,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

API_URL: str = (
    "https://api.slingacademy.com/v1/sample-data/files/employees.json"
)

# Resolve paths relative to the project root (two levels up from src/)
_PROJECT_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR: str = os.path.join(_PROJECT_ROOT, "data")
LOG_DIR: str = os.path.join(_PROJECT_ROOT, "logs")
OUTPUT_FILE: str = os.path.join(DATA_DIR, "employees.json")
LOG_FILE: str = os.path.join(LOG_DIR, "scraper.log")

MAX_RETRIES: int = 3
RETRY_DELAY: int = 2          # seconds between retry attempts
REQUEST_TIMEOUT: int = 30     # seconds before a request times out
JSON_INDENT: int = 4          # indentation level for saved JSON

# HTTP status codes that warrant an automatic retry
RETRYABLE_STATUS_CODES: tuple = (500, 502, 503, 504)


# ---------------------------------------------------------------------------
# Logger Setup
# ---------------------------------------------------------------------------

def setup_logger(name: str = "employee_scraper") -> logging.Logger:
    """
    Configure and return a logger that writes to both the console
    and a rotating log file.

    Parameters
    ----------
    name : str
        Name of the logger instance.

    Returns
    -------
    logging.Logger
        Fully configured logger object.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers when the function is called multiple times
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    # Common formatter
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # File handler — captures DEBUG and above
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    # Console handler — captures INFO and above
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


# ---------------------------------------------------------------------------
# Core Functions
# ---------------------------------------------------------------------------

def fetch_employee_data(
    url: str = API_URL,
    logger: Optional[logging.Logger] = None,
) -> Optional[dict]:
    """
    Send a GET request to the employee data API and return the parsed JSON.

    Implements a retry mechanism for transient network errors and
    server-side failures (5xx).  Raises no exceptions — all failures are
    caught, logged, and expressed as a ``None`` return value.

    Parameters
    ----------
    url : str
        The full URL of the API endpoint to query.
    logger : logging.Logger, optional
        Logger to use. Creates a new one if not provided.

    Returns
    -------
    dict or None
        Parsed JSON payload on success; ``None`` on failure.
    """
    if logger is None:
        logger = setup_logger()

    logger.info("Sending API request to: %s", url)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.debug("Attempt %d of %d ...", attempt, MAX_RETRIES)

            response = requests.get(url, timeout=REQUEST_TIMEOUT)

            logger.info(
                "Status code received: %d (attempt %d)",
                response.status_code,
                attempt,
            )

            # Raise an HTTPError for 4xx / 5xx responses
            response.raise_for_status()

            # Parse and return the JSON body
            data = response.json()
            logger.info("Employee data fetched successfully.")
            return data

        except HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            logger.error("HTTP error on attempt %d: %s", attempt, exc)

            # Only retry on server errors; stop immediately for client errors
            if status_code is not None and status_code not in RETRYABLE_STATUS_CODES:
                logger.error(
                    "Non-retryable HTTP error (%s). Aborting.", status_code
                )
                return None

        except ConnectionError as exc:
            logger.error(
                "Connection error on attempt %d: %s", attempt, exc
            )

        except Timeout as exc:
            logger.error(
                "Request timed out on attempt %d after %ds: %s",
                attempt,
                REQUEST_TIMEOUT,
                exc,
            )

        except RequestException as exc:
            logger.error(
                "Unexpected request error on attempt %d: %s", attempt, exc
            )
            # Non-transient — no point retrying
            return None

        # If this was not the last attempt, wait before retrying
        if attempt < MAX_RETRIES:
            logger.warning(
                "Retrying in %d second(s) ... (attempt %d/%d failed)",
                RETRY_DELAY,
                attempt,
                MAX_RETRIES,
            )
            time.sleep(RETRY_DELAY)

    logger.error(
        "All %d retry attempts exhausted. Could not fetch employee data.",
        MAX_RETRIES,
    )
    return None


def save_json(
    data: dict,
    filepath: str = OUTPUT_FILE,
    indent: int = JSON_INDENT,
    logger: Optional[logging.Logger] = None,
) -> bool:
    """
    Persist a Python dictionary (or list) to a JSON file on disk.

    Parameters
    ----------
    data : dict
        The data to serialise as JSON.
    filepath : str
        Absolute or relative path to the output file.
    indent : int
        Number of spaces used for JSON indentation.
    logger : logging.Logger, optional
        Logger to use. Creates a new one if not provided.

    Returns
    -------
    bool
        ``True`` if the file was written successfully; ``False`` otherwise.
    """
    if logger is None:
        logger = setup_logger()

    try:
        # Ensure the parent directory exists
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        with open(filepath, "w", encoding="utf-8") as file_handle:
            json.dump(data, file_handle, indent=indent, ensure_ascii=False)

        logger.info("File saved successfully -> %s", filepath)
        return True

    except OSError as exc:
        logger.error("Failed to write file '%s': %s", filepath, exc)
        return False

    except (TypeError, ValueError) as exc:
        logger.error("JSON serialisation error for '%s': %s", filepath, exc)
        return False


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    """
    Orchestrate the employee data download pipeline.

    Steps
    -----
    1. Set up the logger.
    2. Fetch employee data from the remote API (with retries).
    3. Save the data to disk as a formatted JSON file.
    4. Log the outcome and exit.
    """
    logger = setup_logger()
    logger.info("=" * 60)
    logger.info("Employee Scraper - Application Started")
    logger.info("=" * 60)

    # Ensure the data output directory exists
    os.makedirs(DATA_DIR, exist_ok=True)

    # Step 1 — Fetch data
    employee_data = fetch_employee_data(url=API_URL, logger=logger)

    if employee_data is None:
        logger.error(
            "Data fetch failed. No file will be written. Application terminating."
        )
        return

    # Step 2 — Persist data
    success = save_json(data=employee_data, filepath=OUTPUT_FILE, logger=logger)

    if success:
        logger.info("Successful download: employees.json written to '%s'.", DATA_DIR)
    else:
        logger.error("File save failed. Application terminating.")

    logger.info("=" * 60)
    logger.info("Employee Scraper - Application Completed")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()

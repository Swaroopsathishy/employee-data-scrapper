# Employee Scraper — Integrated Project

<!-- Feature branch: employee-scraper -->

> **Data Engineering Assignment — Integrated Pipeline**
>
> Downloads employee data from a public REST API, normalises and transforms
> it, validates the records, and saves the cleaned result as a CSV file.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Project Structure](#project-structure)
3. [Installation](#installation)
4. [How to Run](#how-to-run)
5. [Module Reference](#module-reference)
6. [Data Transformations](#data-transformations)
7. [Design Decisions](#design-decisions)
8. [Unit Testing](#unit-testing)
9. [Libraries Used](#libraries-used)

---

## Project Overview

`final_employee_scrapper` is a production-ready Python data pipeline that:

1. Downloads employee records from the Sling Academy sample API.
2. Saves the raw response as `data/employees.json`.
3. Validates required columns and logs missing values.
4. Normalises the data (Full Name, designation, phone, date formatting, dtype casting).
5. Saves the cleaned result as `data/employees_cleaned.csv`.

### API Endpoint

```
GET https://api.slingacademy.com/v1/sample-data/files/employees.json
```

---

## Project Structure

```
final_employee_scrapper/
│
├── data/
│   ├── employees.json          ← downloaded by scraper
│   └── employees_cleaned.csv   ← produced by transformer
│
├── logs/
│   └── scraper.log             ← full pipeline log with timestamps
│
├── src/
│   ├── __init__.py
│   ├── scraper.py              ← API download, retry, JSON persistence
│   ├── transformer.py          ← data normalisation pipeline
│   ├── validator.py            ← column checks, DataValidationError, record filtering
│   ├── utils.py                ← shared path constants and REQUIRED_COLUMNS
│   └── main.py                 ← single entry point (run this)
│
├── tests/
│   ├── __init__.py
│   ├── test_scraper.py         ← 12 tests covering TC-01 / TC-02 / TC-03
│   ├── test_transformer.py     ← TC-02/04/05/06/07/08/09/10
│   └── test_validator.py       ← validator module tests
│
├── requirements.txt
├── README.md
└── .gitignore
```

---

## Installation

### Prerequisites

| Requirement | Version   |
|-------------|-----------|
| Python      | >= 3.8    |
| pip         | latest    |

### Steps

```bash
# 1. Navigate to the project directory
cd final_employee_scrapper

# 2. Create and activate a virtual environment (recommended)
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

---

## How to Run

From the **project root** (`final_employee_scrapper/`):

```bash
python src/main.py
```

### Expected Console Output

```
2026-07-04 20:00:00 | INFO     | ============================================================
2026-07-04 20:00:00 | INFO     | Employee Scraper Pipeline - Started
2026-07-04 20:00:00 | INFO     | ============================================================
2026-07-04 20:00:00 | INFO     | Step 1/5 — Fetching employee data from API ...
2026-07-04 20:00:02 | INFO     | Status code received: 200 (attempt 1)
2026-07-04 20:00:02 | INFO     | Employee data fetched successfully.
2026-07-04 20:00:02 | INFO     | Step 2/5 — Saving employees.json ...
2026-07-04 20:00:02 | INFO     | employees.json saved to: .../data/employees.json
2026-07-04 20:00:02 | INFO     | Step 3/5 — Parsing and validating employee records ...
2026-07-04 20:00:02 | INFO     | Step 4/5 — Validating data ...
2026-07-04 20:00:02 | INFO     | Step 5/5 — Running transformation pipeline ...
2026-07-04 20:00:03 | INFO     | employees_cleaned.csv saved to: .../data/employees_cleaned.csv
2026-07-04 20:00:03 | INFO     | Employee Scraper Pipeline - Completed Successfully
```

---

## Module Reference

| Module | Responsibility |
|--------|---------------|
| `scraper.py` | `fetch_employee_data()`, `save_json()`, `setup_logger()` |
| `transformer.py` | `load_data()`, `create_full_name()`, `assign_designation()`, `validate_phone()`, `convert_datatypes()`, `format_dates()`, `convert_salary_currency()`, `save_data()`, `run_pipeline()` |
| `validator.py` | `DataValidationError`, `validate_required_columns()`, `handle_missing_values()`, `validate_records()` |
| `utils.py` | Path constants (`PROJECT_ROOT`, `DATA_DIR`, `OUTPUT_JSON`, `OUTPUT_CSV`) and `REQUIRED_COLUMNS` |
| `main.py` | Orchestrates all modules end-to-end |

---

## Data Transformations

| Step | Description |
|------|-------------|
| **Full Name** | `first_name + " " + last_name` — null parts treated as empty strings |
| **Designation** | Based on `years_of_experience`: < 3 → System Engineer, 3–5 → Data Engineer, 5–10 → Senior Data Engineer, > 10 → Lead |
| **Phone Validation** | Any phone containing `x` or `X` is replaced with `"Invalid Number"` |
| **Dtype Conversion** | `age`, `salary`, `years_of_experience` → nullable `Int64`; text columns → pandas `string` |
| **Date Formatting** | `hire_date` (if present) converted to `YYYY-MM-DD`; mixed formats and nulls handled gracefully |
| **Currency Conversion** | `salary_converted` column added only if an exchange rate is explicitly provided |

---

## Design Decisions

### Phone Column — String Dtype

The project specification states that phone numbers should be converted to
"proper datatypes wherever possible", which might imply a numeric type.
However, the phone validation step may replace values containing `x` with
the sentinel string `"Invalid Number"`.

A numeric dtype (`int64`, `float64`) cannot store the string
`"Invalid Number"` — doing so would silently coerce it to `NaN` or raise
a `ValueError`.

**Decision:** The `phone` column is kept as pandas `string` (nullable string
dtype) throughout the pipeline.  This preserves:
- Valid phone strings (which may include dashes, dots, country codes)
- The `"Invalid Number"` sentinel
- `<NA>` for truly missing values

This is a deliberate design choice, not an oversight.

### DataValidationError Location

`DataValidationError` is defined in `validator.py` (not in `transformer.py`
where it originally lived in the internship project). This eliminates the
circular-import risk that would arise if both modules defined the same
exception class, and gives the entire test suite a single stable import
location.

### Logging Architecture

`setup_logger()` in `scraper.py` configures the root logger with both a
file handler (`logs/scraper.log`, DEBUG+) and a console handler (INFO+).
Calling `logging.basicConfig()` anywhere else would silently override this
configuration.  Therefore:
- `logging.basicConfig()` is called **nowhere** in the integrated project.
- `transformer.py` and `validator.py` use `logging.getLogger(__name__)` only.

---

## Unit Testing

All tests use Python's built-in `unittest` framework.

```bash
# Run all tests
python -m unittest discover -s tests -v

# Run individual test files
python -m unittest tests.test_scraper -v
python -m unittest tests.test_transformer -v
python -m unittest tests.test_validator -v
```

### Required Test Coverage

| # | Test Case | File |
|---|-----------|------|
| 1 | Verify JSON download | `test_scraper.py` |
| 2 | Verify JSON extraction | `test_transformer.py` |
| 3 | Validate JSON format | `test_scraper.py` |
| 4 | Validate expected columns | `test_transformer.py` |
| 5 | Handle missing data | `test_transformer.py` |
| 6 | Verify Full Name creation | `test_transformer.py` |
| 7 | Verify designation mapping | `test_transformer.py` |
| 8 | Verify phone validation | `test_transformer.py` |
| 9 | Verify datatype conversion | `test_transformer.py` |
| 10 | Verify cleaned CSV generation | `test_transformer.py` |

---

## Libraries Used

| Library | Purpose | Type |
|---------|---------|------|
| `requests` | HTTP GET request to the API | Runtime |
| `pandas` | DataFrame operations, CSV output | Runtime |
| `numpy` | Numeric operations (pandas dependency) | Runtime |
| `json` | JSON serialisation | Standard Library |
| `logging` | Structured application logging | Standard Library |
| `os` | File system operations | Standard Library |
| `time` | Retry delay (`time.sleep`) | Standard Library |
| `typing` | Type hints | Standard Library |
| `unittest` | Core test framework | Standard Library |
| `unittest.mock` | Mock HTTP responses in tests | Standard Library |
| `pytest` | Enhanced test runner (optional) | Dev |

---

*Data Engineering Team — 2026-07-04*

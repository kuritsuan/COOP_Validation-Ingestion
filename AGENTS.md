# AGENTS.md

This file provides guidance to the GitHub Copilot coding agent when working on this repository.

## Project Overview

This project is an automated data model validation and ingestion framework. It validates Excel-based data models before ingestion into OpenMetadata, generates validation reports, applies automated fixes, and integrates with an existing Huawei Cloud Stack workflow and SharePoint.

## Reference Files

- `coop_progression_final.docx`: Contains the full project scope, validation rules, and design decisions. Read this before starting any task.
- `template.xlsx`: The standard Excel template that modelers use. Use this to understand the expected sheet structure (glossary, tables, dependencies), column headers, and mandatory fields.

Do not modify these reference files unless explicitly asked.

## Project Phase (Final Phase)

The current objective is to implement the remaining capabilities of the validation and ingestion framework. Work should be broken into small, atomic issues. Do not attempt to build the entire system in a single task.

## Architecture & Technology Stack

- **Language:** Python 3.10+
- **Core Libraries:** pandas, openpyxl, pytest
- **Metadata Hub:** OpenMetadata (REST API via Python SDK)
- **Workflow:** Huawei Cloud Stack
- **Storage:** SharePoint
- **Reporting:** Errors/warnings are written into new columns in the Excel file (or a copy), then extracted for the validation report

## Validation Rules (8 Categories)

1. Naming Convention Validation (regex patterns)
2. Approved Domain / Module Validation (reference list)
3. Dependency Validation (cycle detection via DFS)
4. Cross-Domain Join Rules by Tier (T3 restricted, T4 allowed)
5. Existence Checks against Metadata (OpenMetadata API)
6. Completeness Checks (mandatory fields)
7. Glossary Term Uniqueness per Domain
8. Data Dictionary Consistency within Domain

## Database & SQL Constraints

This environment does not have direct access to a live database or the ability to execute SQL queries. Therefore:

- Do not write code that assumes a live database connection.
- Implement validation logic using in-memory data structures (e.g., pandas DataFrames, dictionaries, or lists).
- For any database-dependent logic (e.g., existence checks), create a mock interface or abstract class that can be swapped for the real implementation later.
- Use **test cases with mock data** to validate all logic instead of executing SQL.

## Template Note

`template.xlsx` contains only one example row per sheet. Use it to understand:
- Sheet names and structure
- Column headers and expected field names
- Data types and formats

For testing, create additional mock rows based on this template. The single row is a structural reference, not a complete dataset.

## Testing Requirements

- All new functions must include unit tests.
- Run tests with: `pytest`
- Test files should be placed in the `tests/` directory.
- Use **mock Excel files** (based on `template.xlsx`) with known errors to verify validation rules.
- Mock OpenMetadata API responses where needed (use `unittest.mock` or `pytest-mock`).
- Include edge cases: empty files, malformed data, missing sheets, and API failures.

## Test Case Structure

For each validation rule, create a test case with:
1. A mock input (pandas DataFrame or Excel file).
2. The expected validation result (pass/fail with specific error messages).
3. A comparison of actual vs. expected output.

Example test case structure:
```python
def test_naming_convention_validation():
    # Mock input
    input_data = pd.DataFrame({"table_name": ["valid_name", "Invalid Name", "another-invalid"]})
    # Expected output
    expected_errors = ["Invalid Name", "another-invalid"]
    # Actual output
    actual_errors = validate_naming_convention(input_data)
    assert actual_errors == expected_errors
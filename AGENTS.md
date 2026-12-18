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
5. Existence Checks against Metadata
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

## Domain Handling (L1, L2, L3)

The Excel template contains three independent domain levels: `L1 Domain`, `L2 Domain`, and `L3 Domain`. Each level can belong to a different domain. They are not a hierarchy.

- **Cross-domain joins:** A join is cross-domain if any of the three levels (L1, L2, or L3) differs between the two tables. Only T4 tables are allowed to join across domains.
- **Domain validation:** Each level should be checked independently against approved lists.
- **Glossary uniqueness and data dictionary consistency:** These functions compare glossary and table-detail values using the documented domain rules.

When writing tests, always include cases where L1, L2, and L3 differ independently. Do not assume that L2 must equal L1 or L3.

## Existence Checks

- `validate_existence` checks Lineage references only.
- A Lineage reference is valid if it exists in the current file or the metadata registry.
- The `ingest` function in `main.py` updates the registry after successful validation.
- The validator only reads from the registry and never writes to it.
- Use `RegistryClient` to read the registry file. `FakeDatabaseClient` remains available for source-database tests.
- Do not assume a live database connection. Use the mock client for all tests.

## Glossary Uniqueness

- The glossary tab uses `Field Name`, `Business Term`, `Description`, and `Glossary Domain`.
- `Glossary Domain` is a single combined value (e.g., `l1013_l2026_rmcdsd`), not L1/L2/L3.
- `validate_glossary_uniqueness` checks that each business term appears at most once within a glossary domain.
- Do not validate glossary rows against `Table Detail`.
- Do not compare glossary domains against L1/L2/L3.

## Data Dictionary Consistency

- `validate_data_dictionary_consistency` compares `Table Detail` against `Glossary`.
- `Field Name` is the unique identifier. Two entries are in the same domain only if L1, L2, and L3 match.
- The comparison is based on `Business Term` and `Description`.
- The `Glossary` is the source of truth. If a field exists in both `Table Detail` and `Glossary`, their `Business Term` and `Description` must match.
- If the field has already been ingested into the registry, the ingested version is the source of truth. The new file must match it.
- Do not flag if the field exists only in one place.

## Validation Report

- `src/report.py` aggregates validator results and writes `validation_report.xlsx`.
- Errors use codes `N01`, `D01`, `DEP01`, `X01`, `EX01`, `C01`, `G01`, and `DD01` for naming, domain, dependency, cross-domain, existence, completeness, glossary, and data-dictionary issues.
- Error cells are highlighted red; warning cells are highlighted yellow.
- Affected worksheets receive `Error Codes` and `Error Description` columns, with multiple messages joined by `;`.
- Reports also include a `Validation Summary` worksheet with status, severity totals, error-code counts, worksheet counts, and fuzzy suggestions.

## Dynamic Validation State

- `state.json` stores approved domains, approved modules, tier dependency rules, cross-domain allowed tiers, and the fuzzy-match threshold.
- `ValidationState` in `src/state.py` validates and normalizes this configuration.
- Validators should receive policy state explicitly instead of importing hardcoded policy constants.

## Fuzzy Lineage Matching

- `src/fuzzy.py` implements normalized Levenshtein similarity without an external fuzzy-matching dependency.
- Missing Lineage references are compared against current-file tables and registry tables.
- A match at or above `fuzzy_match_threshold` is included as a suggestion on the EX01 error; validation never auto-corrects the reference.

### Conservative Length Filter

- `best_match` skips a candidate only when the normalized length difference bounds its maximum similarity below the configured threshold. This preserves all eligible matches and tie-breaking.

## Semantic Suggestions

- Semantic matching is advisory enrichment and does not replace deterministic validation.
- `src/semantic.py` provides a provider-neutral embedding interface and an offline fake provider for tests.
- Suggestions compare field names and descriptions against eligible glossary entries using cosine similarity.
- Suggestions are suppressed below `semantic_match_threshold` or when the top-two score margin is below `semantic_min_margin`.
- Semantic suggestions require human approval and never mutate the workbook, state, or registry automatically.

### Optional Vector Cache

- `suggest_glossary_match` accepts an opt-in caller-owned `vector_cache` for candidate embeddings; omit it for uncached behavior. Scope each cache to the embedding provider and model that produced its vectors.


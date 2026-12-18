# Data Model Validation and Ingestion

This project provides the foundation for validating Excel data models before
they are ingested into a metadata hub. Validation is performed in memory with
pandas; it does not require a live database connection.

## Requirements

- Python 3.10 or newer
- `pip`

## Installation

Create and activate a virtual environment, then install the project
dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

## Run the Validator

Run the end-to-end example against the root-level mixed workbook:

```bash
python main.py
```

For another workbook or output location:

```bash
python main.py --input path/to/model.xlsx --output path/to/validation_report.xlsx \
	--state state.json --registry metadata_registry.json
```

The runner reads every worksheet and prints the result from each validator.
The expected worksheet names are:

- `Table Detail`
- `Table List`
- `Glossary`
- `constraints`

The naming, domain/module, and completeness validators are implemented. The
remaining validators are currently placeholders and return empty lists.

The generated report includes a `Validation Summary` worksheet with overall
status, severity totals, counts by error code and worksheet, and fuzzy-match
suggestions.

## Naming Convention Validation

The implemented naming validator checks table names, field names, and module
names when those columns are present. Field and module values must be lowercase
`snake_case`. Table values may be either lowercase `snake_case` or a qualified
`schema.table` name where both parts use `snake_case`:

```python
import pandas as pd

from src.validators import validate_naming_convention

model = pd.DataFrame(
	{
		"table_name": ["sales.customer_orders", "Invalid Table"],
		"field_name": ["customer_id", "order-id"],
		"module": ["sales_data", "sales_data"],
	}
)

errors = validate_naming_convention(model)
print(errors)
```

Each reported issue includes the row index, affected column, invalid value,
severity, and a descriptive message. Empty values are skipped by this rule;
required-field checks belong to the `constraints` worksheet and the future
completeness validator.

## Validation Rule: Domain / Module

This rule checks domain and module values against the approved reference lists.
It accepts these worksheet column names:

- Domains: `domain`, `Domain`, `Glossary Domain`, `L1 Domain`, `L2 Domain`, and `L3 Domain`
- Modules: `module` and `Module`

The current approved reference values are:

- Domains: `sales`, `catalog`, `operations`, `finance`
- Modules: `sales_data`, `product_catalog`, `operations_data`, `finance_data`

These lists are placeholders until the authoritative client reference lists are
provided. Empty values are skipped by this rule. Required-field checks belong to
the `constraints` worksheet and the future completeness validator. Values
outside the lists are reported as unapproved errors.

Example valid row:

```text
Domain: sales
Module: sales_data
```

Example invalid row:

```text
Domain: unknown_domain
Module: unknown_module
```

Example output:

```python
[
	{
		"row": 0,
		"column": "domain",
		"value": "unknown_domain",
		"severity": "error",
		"message": "unknown_domain is not an approved domain",
	}
]
```

Worksheet reference:

| Worksheet | Applicable columns |
| --- | --- |
| `Table List` | `L1 Domain`, `L2 Domain`, `L3 Domain`, `Module` |
| `Table Detail` | `Glossary Domain` |
| `Glossary` | `Glossary Domain` |
| `constraints` | Required-field definitions used by completeness validation |

## Validation Rule: Dependencies

Dependency validation runs in two passes on the `Table List` worksheet. First,
each dependency is checked against the tier rules: a table may point to a
lower-numbered tier, and a tier 3 table may also point to another tier 3 table.
Second, the dependencies are added as directed edges and NetworkX checks the
graph for cycles. Every table participating in a cycle receives its own error.

Dependencies are read only from the `Lineage` column. Multiple upstream tables
are separated with semicolons, for example `table_b;table_a;table_c`. Empty
lineage values are skipped; requiredness is handled by completeness validation.

Example with multiple upstream tables:

```text
Lineage: table_b;table_a;table_c
```

Example valid dependency:

```text
Table Name: customer_orders_t2
Tier: 2
Lineage: customer_orders_t1
```

Example invalid cycle:

```text
table_a -> table_b
table_b -> table_a
```

Expected output for a table participating in the cycle:

```python
[
	{
		"row": 0,
		"column": "Table Name",
		"value": "table_a",
		"severity": "error",
		"message": "table_a participates in a circular dependency",
	}
]
```

## Validation Rule: Cross-Domain Joins

Cross-domain join validation checks `Lineage` references on the `Table List`
worksheet using `L1 Domain`, `L2 Domain`, and `L3 Domain` independently. A join
is cross-domain when any level differs between the two tables. It is allowed
only when the referencing table is tier 4. Same-domain joins, where all three
levels match, are allowed at any tier. The three levels do not need to match
each other within a table. References to tables outside the current file and
empty lineage values are skipped.

Multiple upstream tables use semicolon-separated names:

```text
Lineage: table_b;table_a;table_c
```

Example valid cross-domain join:

```text
Table Name: finance_report
Tier: 4
L1 Domain: finance
Lineage: sales_table
```

Example invalid cross-domain join:

```text
Table Name: finance_staging
Tier: 3
L1 Domain: finance
Lineage: sales_table
```

Expected output:

```python
[
	{
		"row": 1,
		"column": "Lineage",
		"value": "sales_table",
		"severity": "error",
		"message": "finance_staging (tier 3) cannot join across domains with sales_table",
	}
]
```

Worksheet reference:

| Worksheet | Applicable columns |
| --- | --- |
| `Table List` | `Table Name`, `Tier`, `L1 Domain`, `Lineage` |

## Validation Rule: Completeness

Completeness validation checks required fields using the `constraints` worksheet
from the Excel template. Rows with `Required = True` are checked; rows with
`Required = False` are optional and may be blank. The validator selects the
`t_table_list` constraints for `Table List`-shaped data and the `t_table_detail`
constraints for `Table Detail`-shaped data.

```python
import pandas as pd

from src.validators import validate_completeness

model = pd.DataFrame({"Table Name": [None], "Tier": [4], "Type": ["Report"]})
constraints = pd.read_excel("template.xlsx", sheet_name="constraints")

errors = validate_completeness(model, constraints)
```

For the missing required `Table Name` above, the expected output is:

```python
[
	{
		"row": 0,
		"column": "Table Name",
		"value": None,
		"severity": "error",
		"message": "Table Name is required",
	}
]
```

Empty values are intentionally not reported by naming or domain validation;
requiredness is handled here from the constraints sheet.

## Validation Rule: Data Dictionary Consistency

This rule compares `Table Detail` with the `Glossary` using `Field Name` and the
combined domain key `L1 Domain_L2 Domain_L3 Domain`. The glossary is the source
of truth for `Business Term` and `Description`. If the field is already in the
metadata registry, the ingested registry values are the source of truth instead.
Fields that appear in only one input are not flagged.

```python
errors = validate_data_dictionary_consistency(table_detail, glossary, registry)
```

An inconsistency is reported as an error containing the row, field, expected
value, and value found in `Table Detail`.

## Run Tests

Run the complete test suite with:

```bash
pytest
```

The mock workbooks in `tests/fixtures/` demonstrate the expected structure:

- `valid_model.xlsx` contains valid sample data.
- `invalid_naming.xlsx` contains invalid table and field names.

Both workbooks use the same sheet names and column headers as `template.xlsx`.

## Database Client

`src/database_client.py` defines the abstract `DatabaseClient` interface for
source-database lookups. `FakeDatabaseClient` provides an in-memory test
implementation without credentials or a live service.

```python
from src.database_client import FakeDatabaseClient

client = FakeDatabaseClient({"customer_orders"})
assert client.table_exists("customer_orders")
```

The local `metadata_registry.json` file records tables and columns that have
already been ingested. Existence validation checks only the semicolon-separated
`Lineage` references and accepts a reference found either in the current file
or in this registry. `main.py` updates the registry only after the complete
validation run contains no errors; `validate_existence` never writes to it.

## Semantic Suggestions

Semantic suggestions are an advisory layer for matching fields to existing
glossary entries. The provider-neutral API lives in `src/semantic.py` and uses
cosine similarity over embeddings. The current implementation includes an
offline `FakeSemanticProvider` for tests; it does not require a model download
or network access.

Suggestions are filtered by glossary domain and suppressed when the score is
below `semantic_match_threshold` or when the best and second-best candidates
are too close according to `semantic_min_margin`. Suggestions require human
approval and do not modify validators, workbooks, state, or the registry.

## Project Structure

```text
.
├── main.py
├── requirements.txt
├── src/
│   ├── database_client.py
│   └── validators.py
└── tests/
	├── fixtures/
	│   ├── invalid_naming.xlsx
	│   └── valid_model.xlsx
	└── test_validators.py
```

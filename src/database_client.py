"""Source-database and local metadata-registry clients."""

from abc import ABC, abstractmethod
import json
from pathlib import Path


class DatabaseClient(ABC):
    """Abstract interface for checking source-database entities."""

    @abstractmethod
    def table_exists(self, table_name: str) -> bool:
        """Return whether a table exists in the source database."""
        raise NotImplementedError

    @abstractmethod
    def column_exists(self, table_name: str, column_name: str) -> bool:
        """Return whether a column exists on a source-database table."""
        raise NotImplementedError


class FakeDatabaseClient(DatabaseClient):
    """In-memory source-database client for tests and local validation."""

    def __init__(
        self,
        existing_tables: set[str],
        existing_columns: dict[str, set[str]] | None = None,
    ) -> None:
        self.existing_tables = existing_tables
        self.existing_columns = existing_columns or {}

    def table_exists(self, table_name: str) -> bool:
        """Return whether ``table_name`` is in the configured fake database."""
        return table_name in self.existing_tables

    def column_exists(self, table_name: str, column_name: str) -> bool:
        """Return whether ``column_name`` exists on ``table_name``."""
        return table_name in self.existing_tables and column_name in self.existing_columns.get(
            table_name, set()
        )


class RegistryClient(DatabaseClient):
    """Read and update the local registry of already ingested metadata."""

    def __init__(self, registry_path: str | Path) -> None:
        self.registry_path = Path(registry_path)
        self.tables: dict[str, set[str]] = {}
        self.glossary: dict[tuple[str, str], dict[str, str]] = {}
        self._load()

    def _load(self) -> None:
        if not self.registry_path.exists():
            return
        with self.registry_path.open(encoding="utf-8") as registry_file:
            payload = json.load(registry_file)
        self.tables = {
            table_name: set(columns)
            for table_name, columns in payload.get("tables", {}).items()
        }
        self.glossary = {
            (field_name, domain): values
            for key, values in payload.get("glossary", {}).items()
            for field_name, domain in [key.split("|", 1)]
        }

    def table_exists(self, table_name: str) -> bool:
        """Return whether ``table_name`` is already in the metadata registry."""
        return table_name in self.tables

    def all_table_names(self) -> set[str]:
        """Return all table names currently stored in the registry."""
        return set(self.tables)

    def column_exists(self, table_name: str, column_name: str) -> bool:
        """Return whether ``column_name`` is registered on ``table_name``."""
        return column_name in self.tables.get(table_name, set())

    def register(self, table_name: str, columns: set[str]) -> None:
        """Add or merge an ingested table and its columns into the registry."""
        self.tables.setdefault(table_name, set()).update(columns)

    def save(self) -> None:
        """Persist the current registry state to disk."""
        self.registry_path.write_text(
            json.dumps(
                {
                    "tables": {name: sorted(columns) for name, columns in self.tables.items()},
                    "glossary": {
                        f"{field_name}|{domain}": values
                        for (field_name, domain), values in self.glossary.items()
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    def register_glossary(
        self,
        field_name: str,
        domain: str,
        business_term: str,
        description: str,
    ) -> None:
        """Add or replace an ingested glossary entry."""
        self.glossary[(field_name, domain)] = {
            "business_term": business_term,
            "description": description,
        }

    def get_glossary(self, field_name: str, domain: str) -> dict[str, str] | None:
        """Return an ingested glossary entry, if registered."""
        return self.glossary.get((field_name, domain))
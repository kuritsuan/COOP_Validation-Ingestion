"""Interfaces for metadata lookups used by validation rules."""

from abc import ABC, abstractmethod


class MetadataClient(ABC):
    """Abstract interface for checking metadata-hub entities."""

    @abstractmethod
    def table_exists(self, table_name: str) -> bool:
        """Return whether a table exists in the metadata hub."""
        raise NotImplementedError

    @abstractmethod
    def column_exists(self, table_name: str, column_name: str) -> bool:
        """Return whether a column exists on a metadata-hub table."""
        raise NotImplementedError


class FakeMetadataClient(MetadataClient):
    """In-memory metadata client for tests and local validation workflows."""

    def __init__(
        self,
        existing_tables: set[str],
        existing_columns: dict[str, set[str]] | None = None,
    ) -> None:
        self.existing_tables = existing_tables
        self.existing_columns = existing_columns or {}

    def table_exists(self, table_name: str) -> bool:
        """Return whether ``table_name`` is in the configured fake metadata."""
        return table_name in self.existing_tables

    def column_exists(self, table_name: str, column_name: str) -> bool:
        """Return whether ``column_name`` exists on ``table_name``."""
        return table_name in self.existing_tables and column_name in self.existing_columns.get(
            table_name, set()
        )
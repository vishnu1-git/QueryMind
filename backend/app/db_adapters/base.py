from abc import ABC, abstractmethod
from typing import List, Dict, Any
from app.models.schema import SchemaDocument

class DatabaseAdapter(ABC):
    @abstractmethod
    async def connect(self) -> None:
        """Establishes connection to the target database."""
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Closes the active database connection."""
        pass

    @abstractmethod
    async def get_schema(self) -> List[SchemaDocument]:
        """Extracts structured metadata (tables, columns, types, primary/foreign keys, relationships, and sample rows)."""
        pass

    @abstractmethod
    async def execute_query(self, sql_query: str) -> Dict[str, Any]:
        """Executes a SQL query in a read-only environment and returns column names and row values.
        
        Returns:
            Dict with keys:
              - "columns": List[str]
              - "rows": List[Dict[str, Any]]
              - "row_count": int
        """
        pass

    @abstractmethod
    async def validate_connection(self) -> bool:
        """Verifies if the connection to the database is active and operational."""
        pass

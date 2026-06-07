from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class ColumnSchema(BaseModel):
    name: str = Field(..., description="Column name")
    type: str = Field(..., description="Column data type (e.g. VARCHAR, INT)")
    is_primary_key: bool = False
    is_foreign_key: bool = False
    reference_table: Optional[str] = None
    reference_column: Optional[str] = None
    description: Optional[str] = None

class SchemaDocument(BaseModel):
    table_name: str
    description: Optional[str] = ""
    columns: List[ColumnSchema]
    primary_keys: List[str] = []
    foreign_keys: List[Dict[str, Any]] = []  # List of foreign key details: [{"column": "customer_id", "reference_table": "customers", "reference_column": "id"}]
    sample_rows: List[Dict[str, Any]] = []   # 2-3 sample records from the database
    relationships: List[str] = []           # Plain English descriptions of relationships: ["orders.customer_id references customers.id"]

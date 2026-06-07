import os
import sqlite3
from typing import List, Dict, Any
from app.db_adapters.base import DatabaseAdapter
from app.models.schema import SchemaDocument, ColumnSchema

class SQLiteAdapter(DatabaseAdapter):
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._connection = None

    async def connect(self) -> None:
        if not os.path.exists(self.db_path) and not self.db_path.startswith("file:"):
            # Ensure folder exists
            os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
            # Create a blank database file so it exists before we try read-only mode
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.close()

        # Connect using read-only URI mode and disable thread check for FastAPI concurrency compatibility
        abs_path = os.path.abspath(self.db_path).replace("\\", "/")
        uri_path = f"file:///{abs_path}?mode=ro"
        
        self._connection = sqlite3.connect(uri_path, uri=True, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row

    async def disconnect(self) -> None:
        if self._connection:
            self._connection.close()
            self._connection = None

    async def validate_connection(self) -> bool:
        try:
            if not self._connection:
                await self.connect()
            cursor = self._connection.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
            return True
        except Exception:
            return False

    async def get_schema(self) -> List[SchemaDocument]:
        if not self._connection:
            await self.connect()
            
        cursor = self._connection.cursor()
        
        # Get all user tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        tables = [row["name"] for row in cursor.fetchall()]
        
        schema_docs = []
        for table in tables:
            # Get table columns info (id, name, type, notnull, dflt_value, pk)
            cursor.execute(f"PRAGMA table_info('{table}');")
            columns_info = cursor.fetchall()
            
            # Get table foreign keys info (id, seq, table, from, to, on_update, on_delete, match)
            cursor.execute(f"PRAGMA foreign_key_list('{table}');")
            fks_info = cursor.fetchall()
            
            primary_keys = []
            columns = []
            foreign_keys = []
            relationships = []
            
            # Map foreign keys for quick lookup
            fk_map = {}
            for fk in fks_info:
                fk_map[fk["from"]] = {
                    "ref_table": fk["table"],
                    "ref_col": fk["to"]
                }
                foreign_keys.append({
                    "column": fk["from"],
                    "reference_table": fk["table"],
                    "reference_column": fk["to"]
                })
                relationships.append(f"{table}.{fk['from']} references {fk['table']}.{fk['to']}")
                
            for col in columns_info:
                col_name = col["name"]
                col_type = col["type"]
                is_pk = bool(col["pk"])
                
                if is_pk:
                    primary_keys.append(col_name)
                    
                is_fk = col_name in fk_map
                ref_table = fk_map[col_name]["ref_table"] if is_fk else None
                ref_col = fk_map[col_name]["ref_col"] if is_fk else None
                
                columns.append(ColumnSchema(
                    name=col_name,
                    type=col_type,
                    is_primary_key=is_pk,
                    is_foreign_key=is_fk,
                    reference_table=ref_table,
                    reference_column=ref_col,
                    description=f"Type: {col_type}"
                ))
                
            # Fetch sample rows (max 3)
            cursor.execute(f"SELECT * FROM `{table}` LIMIT 3;")
            sample_rows_raw = cursor.fetchall()
            sample_rows = [dict(row) for row in sample_rows_raw]
            
            # Convert bytes / non-serializable objects in sample rows to strings
            for row in sample_rows:
                for key, val in list(row.items()):
                    if isinstance(val, bytes):
                        row[key] = val.decode('utf-8', errors='replace')
                    elif val is not None and not isinstance(val, (int, float, str, bool)):
                        row[key] = str(val)

            schema_docs.append(SchemaDocument(
                table_name=table,
                description=f"Table '{table}' with columns: {', '.join([c.name for c in columns])}",
                columns=columns,
                primary_keys=primary_keys,
                foreign_keys=foreign_keys,
                sample_rows=sample_rows,
                relationships=relationships
            ))
            
        cursor.close()
        return schema_docs

    async def execute_query(self, sql_query: str) -> Dict[str, Any]:
        if not self._connection:
            await self.connect()
            
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql_query)
            
            description = cursor.description
            columns = [desc[0] for desc in description] if description else []
            
            rows_raw = cursor.fetchall()
            rows = []
            for row in rows_raw:
                row_dict = {}
                for col_name in columns:
                    val = row[col_name]
                    if isinstance(val, bytes):
                        val = val.decode('utf-8', errors='replace')
                    elif val is not None and not isinstance(val, (int, float, str, bool)):
                        val = str(val)
                    row_dict[col_name] = val
                rows.append(row_dict)
                
            return {
                "columns": columns,
                "rows": rows,
                "row_count": len(rows)
            }
        except Exception as e:
            raise e
        finally:
            cursor.close()

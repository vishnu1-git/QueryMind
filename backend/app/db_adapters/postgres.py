import json
from typing import List, Dict, Any, Optional
import asyncpg
from app.db_adapters.base import DatabaseAdapter
from app.models.schema import SchemaDocument, ColumnSchema

class PostgreSQLAdapter(DatabaseAdapter):
    def __init__(self, connection_params: Dict[str, Any]):
        """
        connection_params keys:
          - host, port, user, password, database
        """
        self.connection_params = connection_params
        self._conn = None

    async def connect(self) -> None:
        self._conn = await asyncpg.connect(**self.connection_params)

    async def disconnect(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def validate_connection(self) -> bool:
        try:
            if not self._conn:
                await self.connect()
            await self._conn.execute("SELECT 1;")
            return True
        except Exception:
            return False

    async def get_schema(self) -> List[SchemaDocument]:
        if not self._conn:
            await self.connect()

        # Get all public user tables
        table_rows = await self._conn.fetch(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE';"
        )
        tables = [row["table_name"] for row in table_rows]

        schema_docs = []
        for table in tables:
            # Columns query
            col_rows = await self._conn.fetch(
                """
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns
                WHERE table_name = $1 AND table_schema = 'public';
                """,
                table
            )

            # Primary Keys query
            pk_rows = await self._conn.fetch(
                """
                SELECT kcu.column_name 
                FROM information_schema.table_constraints tc 
                JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name 
                WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_name = $1 AND tc.table_schema = 'public';
                """,
                table
            )
            primary_keys = [r["column_name"] for r in pk_rows]

            # Foreign Keys query
            fk_rows = await self._conn.fetch(
                """
                SELECT
                    kcu.column_name AS from_column,
                    ccu.table_name AS to_table,
                    ccu.column_name AS to_column
                FROM
                    information_schema.table_constraints AS tc
                    JOIN information_schema.key_column_usage AS kcu
                      ON tc.constraint_name = kcu.constraint_name
                      AND tc.table_schema = kcu.table_schema
                    JOIN information_schema.constraint_column_usage AS ccu
                      ON ccu.constraint_name = tc.constraint_name
                      AND ccu.table_schema = tc.table_schema
                WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_name = $1 AND tc.table_schema = 'public';
                """,
                table
            )

            foreign_keys = []
            relationships = []
            fk_map = {}
            for r in fk_rows:
                fk_map[r["from_column"]] = {
                    "ref_table": r["to_table"],
                    "ref_col": r["to_column"]
                }
                foreign_keys.append({
                    "column": r["from_column"],
                    "reference_table": r["to_table"],
                    "reference_column": r["to_column"]
                })
                relationships.append(f"{table}.{r['from_column']} references {r['to_table']}.{r['to_column']}")

            columns = []
            for col in col_rows:
                col_name = col["column_name"]
                col_type = col["data_type"]
                is_pk = col_name in primary_keys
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
            # Use safe quoting to avoid issues with reserved table names
            sample_rows_raw = await self._conn.fetch(f'SELECT * FROM "{table}" LIMIT 3;')
            sample_rows = []
            for r in sample_rows_raw:
                row_dict = {}
                for key, val in r.items():
                    # Handle json or non-serializable postgres types
                    if isinstance(val, (dict, list)):
                        row_dict[key] = val
                    elif val is not None and not isinstance(val, (int, float, str, bool)):
                        row_dict[key] = str(val)
                    else:
                        row_dict[key] = val
                sample_rows.append(row_dict)

            schema_docs.append(SchemaDocument(
                table_name=table,
                description=f"PostgreSQL table '{table}' with columns: {', '.join([c.name for c in columns])}",
                columns=columns,
                primary_keys=primary_keys,
                foreign_keys=foreign_keys,
                sample_rows=sample_rows,
                relationships=relationships
            ))

        return schema_docs

    async def execute_query(self, sql_query: str) -> Dict[str, Any]:
        if not self._conn:
            await self.connect()

        # Enforce read-only state by wrapping in a transaction block and setting TRANSACTION READ ONLY
        async with self._conn.transaction():
            await self._conn.execute("SET TRANSACTION READ ONLY;")
            records = await self._conn.fetch(sql_query)

            columns = list(records[0].keys()) if records else []
            rows = []
            for r in records:
                row_dict = {}
                for key in columns:
                    val = r[key]
                    if val is not None and not isinstance(val, (int, float, str, bool, dict, list)):
                        val = str(val)
                    row_dict[key] = val
                rows.append(row_dict)

            return {
                "columns": columns,
                "rows": rows,
                "row_count": len(rows)
            }

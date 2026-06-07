import json
from typing import List, Dict, Any, Optional
import aiomysql
from app.db_adapters.base import DatabaseAdapter
from app.models.schema import SchemaDocument, ColumnSchema

class MySQLAdapter(DatabaseAdapter):
    def __init__(self, connection_params: Dict[str, Any]):
        """
        connection_params keys:
          - host, port, user, password, db (or database)
        """
        self.connection_params = connection_params
        # aiomysql expects 'db', align naming
        if "database" in self.connection_params and "db" not in self.connection_params:
            self.connection_params["db"] = self.connection_params.pop("database")
        self._conn = None

    async def connect(self) -> None:
        self._conn = await aiomysql.connect(**self.connection_params)
        
        # Enforce read-only state for all commands in this session
        async with self._conn.cursor() as cur:
            await cur.execute("SET SESSION transaction_read_only = 1;")

    async def disconnect(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    async def validate_connection(self) -> bool:
        try:
            if not self._conn:
                await self.connect()
            async with self._conn.cursor() as cur:
                await cur.execute("SELECT 1;")
            return True
        except Exception:
            return False

    async def get_schema(self) -> List[SchemaDocument]:
        if not self._conn:
            await self.connect()

        schema_docs = []
        async with self._conn.cursor(aiomysql.DictCursor) as cur:
            # Get tables
            await cur.execute(
                """
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE';
                """
            )
            tables = [row["table_name"] for row in await cur.fetchall()]

            for table in tables:
                # Columns and PKs info
                await cur.execute(
                    """
                    SELECT column_name, data_type, column_key
                    FROM information_schema.columns
                    WHERE table_name = %s AND table_schema = DATABASE();
                    """,
                    (table,)
                )
                col_rows = await cur.fetchall()

                primary_keys = []
                for col in col_rows:
                    if col["column_key"] == "PRI":
                        primary_keys.append(col["column_name"])

                # Foreign Keys info
                await cur.execute(
                    """
                    SELECT
                        column_name AS from_column,
                        referenced_table_name AS to_table,
                        referenced_column_name AS to_column
                    FROM
                        information_schema.key_column_usage
                    WHERE
                        table_name = %s
                        AND table_schema = DATABASE()
                        AND referenced_table_name IS NOT NULL;
                    """,
                    (table,)
                )
                fk_rows = await cur.fetchall()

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
                await cur.execute(f"SELECT * FROM `{table}` LIMIT 3;")
                sample_rows_raw = await cur.fetchall()
                sample_rows = []
                for r in sample_rows_raw:
                    row_dict = {}
                    for key, val in r.items():
                        if val is not None and not isinstance(val, (int, float, str, bool, dict, list)):
                            row_dict[key] = str(val)
                        else:
                            row_dict[key] = val
                    sample_rows.append(row_dict)

                schema_docs.append(SchemaDocument(
                    table_name=table,
                    description=f"MySQL table '{table}' with columns: {', '.join([c.name for c in columns])}",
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

        # Connections are already flagged with transaction_read_only = 1
        async with self._conn.cursor() as cur:
            await cur.execute(sql_query)
            description = cur.description
            columns = [desc[0] for desc in description] if description else []

            rows_raw = await cur.fetchall()
            rows = []
            for row in rows_raw:
                row_dict = {}
                for idx, col_name in enumerate(columns):
                    val = row[idx]
                    if val is not None and not isinstance(val, (int, float, str, bool)):
                        val = str(val)
                    row_dict[col_name] = val
                rows.append(row_dict)

            return {
                "columns": columns,
                "rows": rows,
                "row_count": len(rows)
            }

import os
import sqlite3
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.db_adapters.sqlite import SQLiteAdapter
from app.db_adapters.postgres import PostgreSQLAdapter
from app.db_adapters.mysql import MySQLAdapter
from app.utils.db_seeder import seed_ecommerce_db

TEST_DB_PATH = "shared_data/test_db.db"

@pytest.fixture(scope="module")
def setup_test_db():
    seed_ecommerce_db(TEST_DB_PATH)
    yield
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass

@pytest.mark.asyncio
async def test_sqlite_connection_valid(setup_test_db):
    adapter = SQLiteAdapter(TEST_DB_PATH)
    is_ok = await adapter.validate_connection()
    assert is_ok is True
    await adapter.disconnect()

@pytest.mark.asyncio
async def test_sqlite_get_schema(setup_test_db):
    adapter = SQLiteAdapter(TEST_DB_PATH)
    await adapter.connect()
    schemas = await adapter.get_schema()
    await adapter.disconnect()

    assert len(schemas) > 0
    table_names = [s.table_name for s in schemas]
    assert "customers" in table_names
    assert "products" in table_names
    
    # Check column parsing structure
    cust_schema = next(s for s in schemas if s.table_name == "customers")
    assert len(cust_schema.columns) > 0
    id_col = next(c for c in cust_schema.columns if c.name == "id")
    assert id_col.is_primary_key is True

@pytest.mark.asyncio
async def test_sqlite_execute_query(setup_test_db):
    adapter = SQLiteAdapter(TEST_DB_PATH)
    await adapter.connect()
    res = await adapter.execute_query("SELECT name, city FROM customers LIMIT 2;")
    await adapter.disconnect()

    assert res["columns"] == ["name", "city"]
    assert len(res["rows"]) == 2
    assert "name" in res["rows"][0]

@pytest.mark.asyncio
async def test_sqlite_readonly_enforcement(setup_test_db):
    adapter = SQLiteAdapter(TEST_DB_PATH)
    await adapter.connect()
    
    # Attempting to write on a read-only SQLite adapter should throw a sqlite3 error
    with pytest.raises(sqlite3.OperationalError):
        await adapter.execute_query("INSERT INTO customers (name, email, city) VALUES ('Hacker', 'h@gmail.com', 'Texas');")
        
    await adapter.disconnect()

@pytest.mark.asyncio
@patch("asyncpg.connect", new_callable=AsyncMock)
async def test_postgres_adapter_connect(mock_connect):
    mock_conn = AsyncMock()
    mock_connect.return_value = mock_conn
    
    adapter = PostgreSQLAdapter({"host": "localhost", "user": "postgres"})
    await adapter.connect()
    
    mock_connect.assert_called_once_with(host="localhost", user="postgres")
    await adapter.disconnect()

@pytest.mark.asyncio
@patch("asyncpg.connect", new_callable=AsyncMock)
async def test_postgres_adapter_execute(mock_connect):
    mock_conn = MagicMock()
    mock_connect.return_value = mock_conn
    
    # Mock transaction manager context manager
    mock_tx = MagicMock()
    mock_tx.__aenter__ = AsyncMock()
    mock_tx.__aexit__ = AsyncMock()
    mock_conn.transaction.return_value = mock_tx
    
    mock_conn.execute = AsyncMock()
    mock_conn.close = AsyncMock()
    
    # Mock fetch records mapping
    mock_record = {"id": 1, "name": "Alice"}
    mock_conn.fetch = AsyncMock(return_value=[mock_record])
    
    adapter = PostgreSQLAdapter({"host": "localhost"})
    await adapter.connect()
    
    res = await adapter.execute_query("SELECT id, name FROM customers;")
    
    assert res["columns"] == ["id", "name"]
    assert res["rows"][0] == {"id": 1, "name": "Alice"}
    await adapter.disconnect()

@pytest.mark.asyncio
@patch("aiomysql.connect", new_callable=AsyncMock)
async def test_mysql_adapter_connect(mock_connect):
    mock_conn = MagicMock()
    mock_cur = AsyncMock()
    
    # Mock context manager
    mock_conn.cursor.return_value.__aenter__ = AsyncMock(return_value=mock_cur)
    mock_conn.cursor.return_value.__aexit__ = AsyncMock()
    
    mock_connect.return_value = mock_conn
    
    adapter = MySQLAdapter({"host": "localhost", "user": "root", "database": "test"})
    await adapter.connect()
    
    # Verify transaction read only was executed during connect hook
    mock_cur.execute.assert_called_once_with("SET SESSION transaction_read_only = 1;")
    await adapter.disconnect()

@pytest.mark.asyncio
@patch("aiomysql.connect", new_callable=AsyncMock)
async def test_mysql_adapter_execute(mock_connect):
    mock_conn = MagicMock()
    mock_cur = AsyncMock()
    mock_cur.description = [("id",), ("name",)]
    mock_cur.fetchall.return_value = [(1, "Standing Desk")]
    
    # Mock cursor context manager
    mock_conn.cursor.return_value.__aenter__ = AsyncMock(return_value=mock_cur)
    mock_conn.cursor.return_value.__aexit__ = AsyncMock()
    
    mock_connect.return_value = mock_conn
    
    adapter = MySQLAdapter({"host": "localhost", "db": "test"})
    await adapter.connect()
    
    res = await adapter.execute_query("SELECT id, name FROM products;")
    assert res["columns"] == ["id", "name"]
    assert res["rows"][0] == {"id": 1, "name": "Standing Desk"}
    await adapter.disconnect()

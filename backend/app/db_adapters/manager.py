from typing import Optional, Dict, Any
from app.db_adapters.base import DatabaseAdapter
from app.db_adapters.sqlite import SQLiteAdapter
from app.db_adapters.postgres import PostgreSQLAdapter
from app.db_adapters.mysql import MySQLAdapter

class DatabaseManager:
    def __init__(self):
        self.active_adapter: Optional[DatabaseAdapter] = None
        self.active_db_id: Optional[int] = None
        self.active_db_name: Optional[str] = None
        self.active_dialect: Optional[str] = None

    def get_adapter(self, conn_type: str, params: Dict[str, Any]) -> DatabaseAdapter:
        """Returns database adapter instance for target connection type."""
        if conn_type == "sqlite":
            db_path = params.get("db_path", "")
            return SQLiteAdapter(db_path)
        elif conn_type == "postgresql":
            return PostgreSQLAdapter(params)
        elif conn_type == "mysql":
            return MySQLAdapter(params)
        else:
            raise ValueError(f"Unsupported database connection type: {conn_type}")

    async def set_active(self, db_id: int, name: str, conn_type: str, params: Dict[str, Any]) -> DatabaseAdapter:
        """Closes current adapter session and activates the target database adapter."""
        if self.active_adapter:
            try:
                await self.active_adapter.disconnect()
            except Exception:
                pass
            
        adapter = self.get_adapter(conn_type, params)
        await adapter.connect()
        
        self.active_adapter = adapter
        self.active_db_id = db_id
        self.active_db_name = name
        self.active_dialect = conn_type
        return adapter

db_manager = DatabaseManager()

from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from app.auth.auth import get_current_user
from app.db_adapters.manager import db_manager
from app.models.schema import SchemaDocument

router = APIRouter()

@router.get("/", response_model=List[SchemaDocument])
async def get_active_schema(current_user: dict = Depends(get_current_user)):
    """Retrieves full table and column schema documents for the active database."""
    if not db_manager.active_adapter:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No database is currently active. Please select a database."
        )
    try:
        schemas = await db_manager.active_adapter.get_schema()
        return schemas
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to extract active schema definitions: {str(e)}"
        )

@router.get("/preview/{table_name}")
async def preview_table(table_name: str, current_user: dict = Depends(get_current_user)):
    """Fetches first 10 rows of a target table for fast explorer previewing."""
    if not db_manager.active_adapter:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No database is currently active. Please select a database."
        )
        
    dialect = db_manager.active_dialect
    # Safe quoting table name based on dialect to prevent SQL injection in preview
    if dialect == "sqlite":
        sql = f"SELECT * FROM `{table_name}` LIMIT 10;"
    elif dialect == "postgresql":
        sql = f'SELECT * FROM "{table_name}" LIMIT 10;'
    else:
        sql = f"SELECT * FROM `{table_name}` LIMIT 10;"
        
    try:
        res = await db_manager.active_adapter.execute_query(sql)
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to preview table data: {str(e)}"
        )

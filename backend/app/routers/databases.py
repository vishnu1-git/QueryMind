import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from app.auth.auth import get_current_user
from app.database import get_system_db_conn
from app.db_adapters.manager import db_manager
from app.services.rag import calculate_schema_hash, SchemaRAGService

router = APIRouter()

class DatabaseRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    connection_type: str = Field(..., description="sqlite, postgresql, or mysql")
    connection_params: Dict[str, Any] = Field(..., description="Configuration dictionary for db adapter")

class DatabaseResponse(BaseModel):
    id: int
    name: str
    connection_type: str
    connection_params: Dict[str, Any]
    schema_hash: Optional[str] = None
    last_indexed: Optional[str] = None
    created_at: str

class DatabaseSelectResponse(BaseModel):
    id: int
    name: str
    connection_type: str
    reindexed: bool
    schema_hash: str
    last_indexed: str
    table_count: int

@router.get("/", response_model=List[DatabaseResponse])
def list_databases(current_user: dict = Depends(get_current_user)):
    conn = get_system_db_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, connection_type, connection_params, schema_hash, last_indexed, created_at FROM databases;")
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for r in rows:
        results.append({
            "id": r["id"],
            "name": r["name"],
            "connection_type": r["connection_type"],
            "connection_params": json.loads(r["connection_params"]),
            "schema_hash": r["schema_hash"],
            "last_indexed": r["last_indexed"],
            "created_at": r["created_at"]
        })
    return results

@router.post("/register", response_model=DatabaseResponse)
def register_database(db_in: DatabaseRegister, current_user: dict = Depends(get_current_user)):
    if db_in.connection_type not in ["sqlite", "postgresql", "mysql"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported connection type. Supported types: sqlite, postgresql, mysql"
        )
        
    conn = get_system_db_conn()
    cursor = conn.cursor()
    
    params_str = json.dumps(db_in.connection_params)
    
    try:
        cursor.execute(
            "INSERT INTO databases (name, connection_type, connection_params) VALUES (?, ?, ?);",
            (db_in.name, db_in.connection_type, params_str)
        )
        conn.commit()
        db_id = cursor.lastrowid
        
        cursor.execute("SELECT created_at FROM databases WHERE id = ?;", (db_id,))
        created_at = cursor.fetchone()["created_at"]
    except Exception as e:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register database: {str(e)}"
        )
        
    conn.close()
    return {
        "id": db_id,
        "name": db_in.name,
        "connection_type": db_in.connection_type,
        "connection_params": db_in.connection_params,
        "schema_hash": None,
        "last_indexed": None,
        "created_at": created_at
    }

@router.post("/select/{db_id}", response_model=DatabaseSelectResponse)
async def select_database(db_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_system_db_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, connection_type, connection_params, schema_hash FROM databases WHERE id = ?;", (db_id,))
    db_row = cursor.fetchone()
    
    if not db_row:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Database connection not found in registry."
        )
        
    db_name = db_row["name"]
    conn_type = db_row["connection_type"]
    params = json.loads(db_row["connection_params"])
    stored_hash = db_row["schema_hash"]
    
    # Instantiate adapter via DatabaseManager
    try:
        adapter = await db_manager.set_active(db_id, db_name, conn_type, params)
    except Exception as e:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to connect to database using registered configurations: {str(e)}"
        )
        
    # Get active schema layout
    try:
        schemas = await adapter.get_schema()
    except Exception as e:
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve database schema: {str(e)}"
        )
        
    # Calculate schema fingerprint hash
    current_hash = calculate_schema_hash(schemas)
    
    reindexed = False
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    
    # Schema fingerprint compare
    if stored_hash != current_hash:
        reindexed = True
        try:
            # Build RAG search index
            rag_service = SchemaRAGService(db_id)
            await rag_service.build_index(schemas)
            
            # Save updated hash and timestamp in system registry
            cursor.execute(
                "UPDATE databases SET schema_hash = ?, last_indexed = ? WHERE id = ?;",
                (current_hash, now_str, db_id)
            )
            conn.commit()
        except Exception as e:
            conn.close()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to index schema documents: {str(e)}"
            )
            
    conn.close()
    return {
        "id": db_id,
        "name": db_name,
        "connection_type": conn_type,
        "reindexed": reindexed,
        "schema_hash": current_hash,
        "last_indexed": now_str if reindexed else (db_row["schema_hash"] if stored_hash else now_str),
        "table_count": len(schemas)
    }

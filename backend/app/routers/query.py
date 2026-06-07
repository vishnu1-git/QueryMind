import json
import hashlib
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.auth.auth import get_current_user
from app.database import get_system_db_conn
from app.db_adapters.manager import db_manager
from app.services.rag import SchemaRAGService
from app.services.llm import get_llm_provider
from app.planner.planner import QueryPlanner, QueryPlan
from app.validation.validator import ASTQueryValidator, ValidationResult, ValidationError
from app.services.explanation import QueryExplanationService
from app.cache import get_cache_provider

router = APIRouter()

class NLQueryRequest(BaseModel):
    question: str = Field(..., min_length=5)
    provider: Optional[str] = Field(None, description="openai, anthropic, gemini, or mock")
    model: Optional[str] = Field(None, description="Optional specific model override")

class RawSQLRequest(BaseModel):
    sql: str = Field(..., min_length=5)

class NLQueryResponse(BaseModel):
    question: str
    generated_sql: str
    explanation: str
    execution_time_ms: int
    cache_hit: bool
    rows_returned: int
    success: bool
    columns: List[str]
    rows: List[Dict[str, Any]]
    plan: QueryPlan

class RawSQLResponse(BaseModel):
    sql: str
    columns: List[str]
    rows: List[Dict[str, Any]]
    row_count: int
    execution_time_ms: int

@router.post("/execute", response_model=RawSQLResponse)
async def execute_raw_sql(req: RawSQLRequest, current_user: dict = Depends(get_current_user)):
    """Executes a raw SELECT query directly after enforcing AST validation and injecting default limits."""
    if not db_manager.active_adapter:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active database selected. Please select a database first."
        )

    dialect = db_manager.active_dialect
    
    # 1. Apply Query Planner (to inject safety LIMIT if missing)
    plan = QueryPlanner.plan_query(req.sql, dialect=dialect)
    sql_to_run = plan.modified_sql
    
    # 2. Run AST Query Validation
    validation = ASTQueryValidator.validate(sql_to_run, dialect=dialect)
    if not validation.is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Query failed AST validation guidelines.",
                "errors": [err.model_dump() for err in validation.errors]
            }
        )

    # 3. Execute
    start_time = time.perf_counter()
    try:
        res = await db_manager.active_adapter.execute_query(sql_to_run)
        latency_ms = int((time.perf_counter() - start_time) * 1000)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database execution error: {str(e)}"
        )

    return {
        "sql": sql_to_run,
        "columns": res["columns"],
        "rows": res["rows"],
        "row_count": res["row_count"],
        "execution_time_ms": latency_ms
    }

@router.post("/ask", response_model=NLQueryResponse)
async def ask_natural_language(req: NLQueryRequest, current_user: dict = Depends(get_current_user)):
    """Resolves natural language queries to safe SQL execution, returning results and explanations."""
    if not db_manager.active_adapter:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active database selected. Please select a database first."
        )

    db_id = db_manager.active_db_id
    dialect = db_manager.active_dialect
    
    # 1. Schema-Aware RAG retrieval
    rag_service = SchemaRAGService(db_id)
    relevant_schemas = await rag_service.retrieve_relevant_schemas(req.question, top_k=3)
    
    # Serialize schemas to inject as prompt context
    schemas_context_list = []
    for s in relevant_schemas:
        cols_str = ", ".join([f"{c.name} ({c.type})" for c in s.columns])
        fks_str = ", ".join([f"{fk['column']} references {fk['reference_table']}({fk['reference_column']})" for fk in s.foreign_keys])
        sample_str = json.dumps(s.sample_rows)
        schemas_context_list.append(
            f"Table: {s.table_name}\n"
            f"Columns: {cols_str}\n"
            f"Foreign Keys: {fks_str}\n"
            f"Sample Data: {sample_str}\n"
        )
    schema_context_str = "\n".join(schemas_context_list)

    # 2. SQL Query Generation
    provider = get_llm_provider(req.provider)
    try:
        generated_sql_res = await provider.generate_sql(
            question=req.question,
            schema_context=schema_context_str,
            dialect=dialect,
            model=req.model
        )
        sql_generated = generated_sql_res["sql"]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"LLM SQL Generation failed: {str(e)}"
        )

    # 3. Query Planner layer (Table detection, Joins, Limits injection)
    plan = QueryPlanner.plan_query(sql_generated, dialect=dialect)
    sql_modified = plan.modified_sql

    # 4. AST Validation Check
    validation = ASTQueryValidator.validate(sql_modified, dialect=dialect)
    if not validation.is_valid:
        # Save failed query attempt in logs for audit/analytics
        log_failed_query(
            user_id=current_user["id"],
            question=req.question,
            generated_sql=sql_modified,
            error_message="AST Validation Blocked: " + validation.errors[0].message,
            plan=plan
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "Generated SQL query violated read-only or complexity safety gates.",
                "sql": sql_modified,
                "errors": [err.model_dump() for err in validation.errors]
            }
        )

    # 5. Caching Layer Check
    cache = get_cache_provider()
    # Unique cache key based on query string and db id
    cache_key = f"query_cache:{db_id}:{hashlib.sha256(sql_modified.encode('utf-8')).hexdigest()}"
    
    cached_payload = await cache.get(cache_key)
    if cached_payload:
        log_successful_query(
            user_id=current_user["id"],
            question=req.question,
            generated_sql=sql_modified,
            explanation=cached_payload["explanation"],
            latency_ms=0,
            cache_hit=True,
            row_count=len(cached_payload["rows"]),
            plan=plan
        )
        return {
            "question": req.question,
            "generated_sql": sql_modified,
            "explanation": cached_payload["explanation"],
            "execution_time_ms": 0,
            "cache_hit": True,
            "rows_returned": len(cached_payload["rows"]),
            "success": True,
            "columns": cached_payload["columns"],
            "rows": cached_payload["rows"],
            "plan": plan
        }

    # 6. Database Execution (Cache Miss)
    start_time = time.perf_counter()
    success = True
    error_msg = None
    res = {"columns": [], "rows": [], "row_count": 0}
    
    try:
        res = await db_manager.active_adapter.execute_query(sql_modified)
        latency_ms = int((time.perf_counter() - start_time) * 1000)
    except Exception as e:
        success = False
        error_msg = str(e)
        latency_ms = int((time.perf_counter() - start_time) * 1000)

    if not success:
        log_failed_query(
            user_id=current_user["id"],
            question=req.question,
            generated_sql=sql_modified,
            error_message=error_msg,
            plan=plan,
            latency_ms=latency_ms
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"Database execution failed: {error_msg}",
                "sql": sql_modified
            }
        )

    # 7. Query Explanation Service (Plain-English translation)
    try:
        explanation = await QueryExplanationService.explain(
            question=req.question,
            sql_query=sql_modified,
            llm_provider=provider,
            model=req.model
        )
    except Exception:
        explanation = "Could not generate query description at this time."

    # 8. Cache standard results payload (Expires in 1 hour)
    cache_payload = {
        "columns": res["columns"],
        "rows": res["rows"],
        "explanation": explanation
    }
    await cache.set(cache_key, cache_payload, ttl_seconds=3600)

    # 9. Log Query to History & Analytics DB
    log_successful_query(
        user_id=current_user["id"],
        question=req.question,
        generated_sql=sql_modified,
        explanation=explanation,
        latency_ms=latency_ms,
        cache_hit=False,
        row_count=res["row_count"],
        plan=plan
    )

    return {
        "question": req.question,
        "generated_sql": sql_modified,
        "explanation": explanation,
        "execution_time_ms": latency_ms,
        "cache_hit": False,
        "rows_returned": res["row_count"],
        "success": True,
        "columns": res["columns"],
        "rows": res["rows"],
        "plan": plan
    }

def log_successful_query(
    user_id: int,
    question: str,
    generated_sql: str,
    explanation: str,
    latency_ms: int,
    cache_hit: bool,
    row_count: int,
    plan: QueryPlan
):
    conn = get_system_db_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO query_history (
            user_id, question, generated_sql, explanation, execution_time_ms, 
            cache_hit, rows_returned, success, error_message, 
            planner_tables, planner_joins, planner_complexity, planner_limit_applied
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, NULL, ?, ?, ?, ?);
        """,
        (
            user_id,
            question,
            generated_sql,
            explanation,
            latency_ms,
            1 if cache_hit else 0,
            row_count,
            json.dumps(plan.tables),
            plan.joins,
            plan.estimated_complexity,
            1 if plan.limit_applied else 0
        )
    )
    conn.commit()
    conn.close()

def log_failed_query(
    user_id: int,
    question: str,
    generated_sql: str,
    error_message: str,
    plan: QueryPlan,
    latency_ms: int = 0
):
    conn = get_system_db_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO query_history (
            user_id, question, generated_sql, explanation, execution_time_ms, 
            cache_hit, rows_returned, success, error_message, 
            planner_tables, planner_joins, planner_complexity, planner_limit_applied
        ) VALUES (?, ?, ?, '', ?, 0, 0, 0, ?, ?, ?, ?, ?);
        """,
        (
            user_id,
            question,
            generated_sql,
            latency_ms,
            error_message,
            json.dumps(plan.tables),
            plan.joins,
            plan.estimated_complexity,
            1 if plan.limit_applied else 0
        )
    )
    conn.commit()
    conn.close()

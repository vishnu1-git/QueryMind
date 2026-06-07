import json
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from app.auth.auth import get_current_user
from app.database import get_system_db_conn

router = APIRouter()

class QueryHistoryItem(BaseModel):
    id: int
    question: str
    generated_sql: str
    explanation: str
    execution_time_ms: int
    cache_hit: bool
    rows_returned: int
    success: bool
    error_message: Optional[str] = None
    planner_tables: List[str]
    planner_joins: int
    planner_complexity: str
    planner_limit_applied: bool
    timestamp: str

class AnalyticsSummary(BaseModel):
    total_queries: int
    avg_latency_ms: float
    cache_hit_ratio: float
    success_rate: float
    most_common_questions: List[Dict[str, Any]]
    recent_activity: List[QueryHistoryItem]

@router.get("/history", response_model=List[QueryHistoryItem])
def get_query_history(current_user: dict = Depends(get_current_user)):
    """Fetches full query history records for the current user."""
    conn = get_system_db_conn()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, question, generated_sql, explanation, execution_time_ms, 
               cache_hit, rows_returned, success, error_message, 
               planner_tables, planner_joins, planner_complexity, planner_limit_applied, timestamp
        FROM query_history 
        WHERE user_id = ? 
        ORDER BY timestamp DESC;
        """,
        (current_user["id"],)
    )
    rows = cursor.fetchall()
    conn.close()
    
    results = []
    for r in rows:
        try:
            tables = json.loads(r["planner_tables"])
        except Exception:
            tables = []
            
        results.append(QueryHistoryItem(
            id=r["id"],
            question=r["question"],
            generated_sql=r["generated_sql"],
            explanation=r["explanation"],
            execution_time_ms=r["execution_time_ms"],
            cache_hit=bool(r["cache_hit"]),
            rows_returned=r["rows_returned"],
            success=bool(r["success"]),
            error_message=r["error_message"],
            planner_tables=tables,
            planner_joins=r["planner_joins"],
            planner_complexity=r["planner_complexity"],
            planner_limit_applied=bool(r["planner_limit_applied"]),
            timestamp=r["timestamp"]
        ))
    return results

@router.get("/summary", response_model=AnalyticsSummary)
def get_analytics_summary(current_user: dict = Depends(get_current_user)):
    """Computes KPI performance summaries and history charts for the user's dashboard."""
    user_id = current_user["id"]
    conn = get_system_db_conn()
    cursor = conn.cursor()
    
    # 1. Total Queries
    cursor.execute("SELECT COUNT(*) FROM query_history WHERE user_id = ?;", (user_id,))
    total = cursor.fetchone()[0]
    
    if total == 0:
        conn.close()
        return AnalyticsSummary(
            total_queries=0,
            avg_latency_ms=0.0,
            cache_hit_ratio=0.0,
            success_rate=0.0,
            most_common_questions=[],
            recent_activity=[]
        )
        
    # 2. Avg Latency for successful, non-cached queries
    cursor.execute(
        "SELECT AVG(execution_time_ms) FROM query_history WHERE user_id = ? AND success = 1 AND cache_hit = 0;",
        (user_id,)
    )
    avg_latency = cursor.fetchone()[0] or 0.0
    
    # 3. Cache Hits
    cursor.execute("SELECT COUNT(*) FROM query_history WHERE user_id = ? AND cache_hit = 1;", (user_id,))
    cache_hits = cursor.fetchone()[0]
    cache_hit_ratio = round((cache_hits / total) * 100, 2)
    
    # 4. Success count
    cursor.execute("SELECT COUNT(*) FROM query_history WHERE user_id = ? AND success = 1;", (user_id,))
    successes = cursor.fetchone()[0]
    success_rate = round((successes / total) * 100, 2)
    
    # 5. Most common questions
    cursor.execute(
        "SELECT question, COUNT(*) as count FROM query_history WHERE user_id = ? GROUP BY question ORDER BY count DESC LIMIT 5;",
        (user_id,)
    )
    common_questions = [{"question": row["question"], "count": row["count"]} for row in cursor.fetchall()]
    
    # 6. Recent activity (past 15 items)
    cursor.execute(
        """
        SELECT id, question, generated_sql, explanation, execution_time_ms, 
               cache_hit, rows_returned, success, error_message, 
               planner_tables, planner_joins, planner_complexity, planner_limit_applied, timestamp
        FROM query_history 
        WHERE user_id = ? 
        ORDER BY timestamp DESC 
        LIMIT 15;
        """,
        (user_id,)
    )
    recent_rows = cursor.fetchall()
    conn.close()
    
    recent_activity = []
    for r in recent_rows:
        try:
            tables = json.loads(r["planner_tables"])
        except Exception:
            tables = []
            
        recent_activity.append(QueryHistoryItem(
            id=r["id"],
            question=r["question"],
            generated_sql=r["generated_sql"],
            explanation=r["explanation"],
            execution_time_ms=r["execution_time_ms"],
            cache_hit=bool(r["cache_hit"]),
            rows_returned=r["rows_returned"],
            success=bool(r["success"]),
            error_message=r["error_message"],
            planner_tables=tables,
            planner_joins=r["planner_joins"],
            planner_complexity=r["planner_complexity"],
            planner_limit_applied=bool(r["planner_limit_applied"]),
            timestamp=r["timestamp"]
        ))
        
    return AnalyticsSummary(
        total_queries=total,
        avg_latency_ms=round(avg_latency, 2),
        cache_hit_ratio=cache_hit_ratio,
        success_rate=success_rate,
        most_common_questions=common_questions,
        recent_activity=recent_activity
    )

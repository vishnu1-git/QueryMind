import sqlite3
import os
import json
from app.config import settings

def get_system_db_conn():
    conn = sqlite3.connect(settings.SYSTEM_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_system_db():
    conn = get_system_db_conn()
    cursor = conn.cursor()
    
    # 1. Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        hashed_password TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 2. Databases table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS databases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        connection_type TEXT NOT NULL,         -- 'sqlite', 'postgresql', 'mysql'
        connection_params TEXT NOT NULL,       -- JSON connection configurations
        schema_hash TEXT,                      -- SHA-256 fingerprint hash
        last_indexed TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 3. Query history and analytics table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS query_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        question TEXT NOT NULL,
        generated_sql TEXT NOT NULL,
        explanation TEXT NOT NULL,             -- Plain-English generated SQL breakdown
        execution_time_ms INTEGER NOT NULL,
        cache_hit BOOLEAN NOT NULL,
        rows_returned INTEGER NOT NULL,
        success BOOLEAN NOT NULL,
        error_message TEXT,
        
        -- Planner Metrics
        planner_tables TEXT NOT NULL,          -- JSON string of tables: '["customers", "orders"]'
        planner_joins INTEGER NOT NULL,
        planner_complexity TEXT NOT NULL,      -- "low", "medium", "high"
        planner_limit_applied BOOLEAN NOT NULL,
        
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)
    
    # Check if we have our demo e-commerce db registered in the registry
    cursor.execute("SELECT COUNT(*) FROM databases WHERE name = 'E-Commerce Demo';")
    if cursor.fetchone()[0] == 0:
        demo_params = json.dumps({"db_path": "shared_data/ecommerce_sales.db"})
        cursor.execute(
            "INSERT INTO databases (name, connection_type, connection_params) VALUES (?, ?, ?);",
            ("E-Commerce Demo", "sqlite", demo_params)
        )
        
    conn.commit()
    conn.close()

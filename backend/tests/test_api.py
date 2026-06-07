import os
import json
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
from app.db_adapters.manager import db_manager
from app.utils.db_seeder import seed_ecommerce_db

client = TestClient(app)
TEST_DB_PATH = "shared_data/test_api_db.db"

@pytest.fixture(scope="module", autouse=True)
def setup_api_test_db():
    seed_ecommerce_db(TEST_DB_PATH)
    yield
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass

def get_auth_headers(username: str = "api_user", password: str = "api_pass"):
    # Register
    client.post(
        "/api/auth/register",
        json={"username": username, "password": password}
    )
    # Login
    res = client.post(
        "/api/auth/login",
        data={"username": username, "password": password}
    )
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def test_auth_endpoints():
    username = "auth_flow_user"
    password = "flow_password"
    
    # 1. Register
    reg_res = client.post(
        "/api/auth/register",
        json={"username": username, "password": password}
    )
    assert reg_res.status_code == 200
    assert reg_res.json()["username"] == username
    
    # 2. Login
    login_res = client.post(
        "/api/auth/login",
        data={"username": username, "password": password}
    )
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()
    
    # 3. Profile
    token = login_res.json()["access_token"]
    profile_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert profile_res.status_code == 200
    assert profile_res.json()["username"] == username

def test_unauthorized_gates():
    # Attempting to fetch databases list without a token should fail with 401
    res = client.get("/api/databases/")
    assert res.status_code == 401

def test_databases_crud_and_select():
    headers = get_auth_headers("db_user", "db_pass")
    
    # 1. Register SQLite database connection details
    reg_res = client.post(
        "/api/databases/register",
        headers=headers,
        json={
            "name": "Test API DB",
            "connection_type": "sqlite",
            "connection_params": {"db_path": TEST_DB_PATH}
        }
    )
    assert reg_res.status_code == 200
    db_id = reg_res.json()["id"]
    
    # 2. Select database to set it active
    sel_res = client.post(
        f"/api/databases/select/{db_id}",
        headers=headers
    )
    assert sel_res.status_code == 200
    assert sel_res.json()["reindexed"] is True  # First select registers and indexes schema documents
    assert sel_res.json()["table_count"] > 0
    assert db_manager.active_db_id == db_id

def test_query_execution_and_ask():
    headers = get_auth_headers("query_user", "query_pass")
    
    # Bootstrap: register and select test database first
    reg_res = client.post(
        "/api/databases/register",
        headers=headers,
        json={
            "name": "Query Exec DB",
            "connection_type": "sqlite",
            "connection_params": {"db_path": TEST_DB_PATH}
        }
    )
    db_id = reg_res.json()["id"]
    client.post(f"/api/databases/select/{db_id}", headers=headers)

    # 1. Test raw query execution
    exec_res = client.post(
        "/api/query/execute",
        headers=headers,
        json={"sql": "SELECT * FROM customers;"}
    )
    print("EXECUTE RAW SQL RESPONSE:", exec_res.status_code, exec_res.text)
    assert exec_res.status_code == 200
    assert len(exec_res.json()["columns"]) > 0
    
    # 2. Test natural language query ask (Mock provider)
    ask_res = client.post(
        "/api/query/ask",
        headers=headers,
        json={
            "question": "Show all customer orders details",
            "provider": "mock"
        }
    )
    print("ASK NL RESPONSE:", ask_res.status_code, ask_res.text)
    assert ask_res.status_code == 200
    payload = ask_res.json()
    assert payload["success"] is True
    assert "SELECT" in payload["generated_sql"]
    assert len(payload["explanation"]) > 0
    assert payload["cache_hit"] is False

def test_query_cache_hit():
    headers = get_auth_headers("cache_user", "cache_pass")
    reg_res = client.post(
        "/api/databases/register",
        headers=headers,
        json={
            "name": "Cache DB",
            "connection_type": "sqlite",
            "connection_params": {"db_path": TEST_DB_PATH}
        }
    )
    db_id = reg_res.json()["id"]
    client.post(f"/api/databases/select/{db_id}", headers=headers)

    # First ask (Cache miss)
    client.post(
        "/api/query/ask",
        headers=headers,
        json={"question": "Find expensive products lists", "provider": "mock"}
    )
    
    # Second ask (Cache hit)
    res = client.post(
        "/api/query/ask",
        headers=headers,
        json={"question": "Find expensive products lists", "provider": "mock"}
    )
    assert res.status_code == 200
    assert res.json()["cache_hit"] is True

def test_analytics_and_history():
    headers = get_auth_headers("analytics_user", "analytics_pass")
    reg_res = client.post(
        "/api/databases/register",
        headers=headers,
        json={
            "name": "Analytics DB",
            "connection_type": "sqlite",
            "connection_params": {"db_path": TEST_DB_PATH}
        }
    )
    db_id = reg_res.json()["id"]
    client.post(f"/api/databases/select/{db_id}", headers=headers)

    # Perform a query to seed history log
    client.post(
        "/api/query/ask",
        headers=headers,
        json={"question": "Fetch mechanical keyboard products rating", "provider": "mock"}
    )

    # 1. Fetch History Timeline list
    hist_res = client.get("/api/analytics/history", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()) >= 1
    assert hist_res.json()[0]["planner_complexity"] in ["low", "medium", "high"]

    # 2. Fetch Summary Aggregations
    sum_res = client.get("/api/analytics/summary", headers=headers)
    assert sum_res.status_code == 200
    assert sum_res.json()["total_queries"] >= 1
    assert sum_res.json()["success_rate"] == 100.0

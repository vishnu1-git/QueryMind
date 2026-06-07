import pytest
from datetime import timedelta
from fastapi import HTTPException
import jwt
from app.auth.auth import (
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user
)
from app.config import settings
from app.database import get_system_db_conn

def test_password_hashing():
    pwd = "my-secure-password"
    hashed = get_password_hash(pwd)
    
    assert hashed != pwd
    assert verify_password(pwd, hashed) is True
    assert verify_password("wrong-password", hashed) is False

def test_create_access_token():
    payload = {"sub": "testuser"}
    token = create_access_token(payload, expires_delta=timedelta(minutes=10))
    
    decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    assert decoded["sub"] == "testuser"
    assert "exp" in decoded

@pytest.mark.asyncio
async def test_get_current_user_valid():
    # Insert a test user into the system test database
    username = "auth_test_user"
    pwd_hash = get_password_hash("testpass")
    
    conn = get_system_db_conn()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (username, hashed_password) VALUES (?, ?);",
        (username, pwd_hash)
    )
    conn.commit()
    conn.close()

    # Generate token
    token = create_access_token({"sub": username})
    
    user = await get_current_user(token)
    assert user["username"] == username
    assert "id" in user

@pytest.mark.asyncio
async def test_get_current_user_invalid_token():
    # Corrupt token signature
    invalid_token = "invalid.token.payload"
    with pytest.raises(HTTPException) as exc:
        await get_current_user(invalid_token)
    assert exc.value.status_code == 401

@pytest.mark.asyncio
async def test_get_current_user_missing_user():
    # Token for user that doesn't exist
    token = create_access_token({"sub": "non-existent-user-in-db"})
    with pytest.raises(HTTPException) as exc:
        await get_current_user(token)
    assert exc.value.status_code == 401

def test_token_expiration_past():
    # Token created with past expiry
    token = create_access_token({"sub": "expireduser"}, expires_delta=timedelta(minutes=-5))
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])

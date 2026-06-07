import os
import pytest
from app.config import settings
from app.database import init_system_db

@pytest.fixture(scope="session", autouse=True)
def test_env_setup():
    # Override the system database path for testing
    settings.SYSTEM_DB_PATH = "shared_data/test_system.db"
    
    # Ensure test system database is clean and initialized
    if os.path.exists(settings.SYSTEM_DB_PATH):
        try:
            os.remove(settings.SYSTEM_DB_PATH)
        except Exception:
            pass
            
    init_system_db()
    
    yield
    
    # Teardown: delete test database file
    if os.path.exists(settings.SYSTEM_DB_PATH):
        try:
            os.remove(settings.SYSTEM_DB_PATH)
        except Exception:
            pass

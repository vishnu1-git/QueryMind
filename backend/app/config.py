import os
from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    PROJECT_NAME: str = "QueryMind"
    API_V1_STR: str = "/api"
    SECRET_KEY: str = "super-secret-development-jwt-signing-key-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 1 week
    
    # LLM Provider Configuration
    OPENAI_API_KEY: str = "sk-PASTE_YOUR_REAL_KEY_HERE"
    ANTHROPIC_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    
    # System Database
    SYSTEM_DB_PATH: str = "querymind_system.db"
    
    # Redis URL Cache
    REDIS_URL: str = ""  # If empty, InMemoryCache will be used as fallback

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

settings = Settings()
# Create directory structure for SQLite databases if they don't exist
os.makedirs("shared_data", exist_ok=True)

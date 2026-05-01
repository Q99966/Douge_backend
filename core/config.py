import os
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
import certifi

# Apply SSL fix globally for DashScope and other services
os.environ['SSL_CERT_FILE'] = certifi.where()

class Settings(BaseSettings):
    PROJECT_NAME: str = "Douge AI Assistant"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    DASHSCOPE_API_KEY: str
    LLM_MODEL_NAME: str = "qwen-plus"
    API_SECRET_TOKEN: str = "douge-secret"
    DATABASE_URL: str = "postgresql+asyncpg://postgres:123456@localhost:5433/douge_db"

    # JWT Authentication
    JWT_SECRET_KEY: str = "douge-super-secret-key-change-it-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Get the directory where this file is located (backendApp/core)
    # Then go up one level to backendApp/
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8"
    )

@lru_cache
def get_settings():
    return Settings()

settings = get_settings()

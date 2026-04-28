import os
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "Douge AI Assistant"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    DASHSCOPE_API_KEY: str
    LLM_MODEL_NAME: str = "qwen-plus"
    API_SECRET_TOKEN: str = "douge-secret"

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

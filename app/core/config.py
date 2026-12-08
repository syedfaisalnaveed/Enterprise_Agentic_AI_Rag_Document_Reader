
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root: E:\Enterprise_Agentic_AI_Platform
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Central application configuration loaded from the project .env file."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Enterprise Agentic AI Platform"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    # Security
    secret_key: SecretStr
    access_token_expire_minutes: int = 30

    # PostgreSQL
    database_url: str

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr | None = None
    qdrant_storage_path: Path = PROJECT_ROOT / "data" / "qdrant"     # specifies where local Qdrant will persist vector data.

    """
    # Our local database directory will be: E:\Enterprise_Agentic_AI_Platform\data\qdrant
    Verify this from following command in command prompt
    > python -c "from app.core.config import settings; print('Qdrant storage path:', settings.qdrant_storage_path); print('Path is absolute:', settings.qdrant_storage_path.is_absolute())"
    Expected Output will be:
    
    Qdrant storage path: E:\Enterprise_Agentic_AI_Platform\data\qdrant
    Path is absolute: True
    
    """


    # Ollama
    ollama_base_url: str = "http://localhost:11434"
   # ollama_chat_model: str = "qwen2.5:7b"
    ollama_chat_model: str = "mistral:7b"
    ollama_vision_model: str = "llama3.2-vision:11b"

    # Embeddings
    embedding_model: str = "BAAI/bge-base-en-v1.5"

    # Document processing
    document_storage_path: Path = Path("data/organizations")
    max_upload_size_mb: int = 100

    # Logging
    log_level: str = "INFO"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return one cached application settings instance."""
    return Settings()


# Shared settings instance for application modules.
settings = get_settings()

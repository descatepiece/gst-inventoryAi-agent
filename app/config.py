import os
from functools import lru_cache
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "GST & Inventory AI Assistant"
    ENVIRONMENT: str = "development"
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    ALLOWED_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://gst-inventory-ai-agent.vercel.app"
    )
    RATE_LIMIT: str = "20/minute"

    # LLM Settings
    LLM_PROVIDER: str = "gemini"  # "ollama", "gemini", "openai", "groq", "mock"
    LLM_MODEL: str = "gemini-2.0-flash"
    LLM_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    GROQ_API_KEY: str | None = None
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # Database
    MONGODB_URI: str | None = None
    DB_NAME: str = "gst_inventory_db"

    # RAG & Embeddings
    DATA_DIR: str = "data"
    INDEX_PATH: str = "data/index"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    SIMILARITY_THRESHOLD: float = 0.25

    @property
    def allowed_origins_list(self) -> List[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.ALLOWED_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def resolved_api_key(self) -> str | None:
        """Returns the appropriate API key based on the selected LLM provider."""
        provider = self.LLM_PROVIDER.lower()
        if self.LLM_API_KEY:
            return self.LLM_API_KEY
        if provider == "gemini":
            return self.GEMINI_API_KEY or os.getenv("GOOGLE_API_KEY")
        if provider == "openai":
            return self.OPENAI_API_KEY
        if provider == "groq":
            return self.GROQ_API_KEY
        return None

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in ("production", "prod")


@lru_cache()
def get_settings() -> Settings:
    return Settings()

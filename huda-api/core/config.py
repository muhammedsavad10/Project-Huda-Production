"""Configuration management for Huda API.

Uses pydantic-settings to validate and parse environment variables.
"""

from typing import Optional
from pydantic import Field
try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
except ImportError:
    # Fallback to Pydantic v1 if pydantic-settings is not installed
    from pydantic import BaseSettings  # type: ignore
    SettingsConfigDict = None  # type: ignore


class Settings(BaseSettings):
    """Application settings, loaded from environment variables or .env file."""

    # Relational Database Settings
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/huda",
        description="Async PostgreSQL connection URI",
    )

    # Groq LLM Settings
    GROQ_API_KEY: str = Field(
        default="",
        description="API Key for Groq Cloud API",
    )
    GROQ_MODEL: str = Field(
        default="llama-3.1-8b-instant",
        description="Llama model designation for intent classification",
    )

    # Qdrant Vector DB Settings
    QDRANT_HOST: str = Field(
        default="localhost",
        description="Host for Qdrant vector database",
    )
    QDRANT_PORT: int = Field(
        default=6333,
        description="Port for Qdrant service",
    )
    QDRANT_API_KEY: Optional[str] = Field(
        default=None,
        description="API key for Qdrant Cloud/Auth (if any)",
    )
    QDRANT_URL: Optional[str] = Field(
        default=None,
        description="Complete Qdrant URL (alternative to host/port)",
    )

    # Embedding Model Settings
    EMBEDDING_MODEL_NAME: str = Field(
        default="BAAI/bge-m3",
        description="Multilingual sentence-transformer model to use for embeddings",
    )

    # Pydantic Config
    if SettingsConfigDict is not None:
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            extra="ignore",
        )
    else:
        class Config:
            env_file = ".env"
            env_file_encoding = "utf-8"
            extra = "ignore"


# Instantiate settings singleton
settings = Settings()

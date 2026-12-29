"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root: deadlock-ai/ (two levels above backend/app/config.py)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized, validated runtime settings for DEADLOCK AI."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- App Metadata ---
    app_name: str = "DEADLOCK AI"
    app_tagline: str = "Intelligence Behind The Story."
    app_version: str = "1.0.0"

    # --- Groq LLM ---
    groq_api_key: str = Field(default="", description="Groq API key")
    groq_model: str = Field(
        default="openai/gpt-oss-120b",
        description="Active Groq production model identifier",
    )
    groq_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    groq_max_tokens: int = Field(default=1024, ge=64, le=8192)
    groq_timeout_seconds: float = Field(default=45.0, ge=5.0, le=180.0)
    groq_reasoning_effort: str = Field(default="low")

    # --- Server ---
    backend_host: str = Field(default="0.0.0.0")
    backend_port: int = Field(default=8000, ge=1, le=65535)
    log_level: str = Field(default="INFO")
    frontend_origin: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        description="Comma-separated allowed CORS origins",
    )

    # --- Document & Vector Store ---
    pdf_path: str = Field(default="the-digital-deadlock.pdf")
    document_name: str = Field(default="The Digital Deadlock")
    chroma_persist_dir: str = Field(default="backend/data/chroma")
    chroma_collection_name: str = Field(default="the_digital_deadlock")
    auto_ingest_on_startup: bool = Field(default=True)

    # --- Embeddings ---
    embedding_model: str = Field(default="all-MiniLM-L6-v2")
    embedding_device: str = Field(default="cpu")

    # --- Chunking ---
    chunk_size: int = Field(default=700, ge=200, le=4000)
    chunk_overlap: int = Field(default=120, ge=0, le=1000)

    # --- Retrieval & Chat Limits ---
    retrieval_top_k: int = Field(default=6, ge=1, le=20)
    retrieval_similarity_threshold: float = Field(default=0.28, ge=0.0, le=1.0)
    max_history_turns: int = Field(default=6, ge=0, le=20)
    max_message_length: int = Field(default=2000, ge=50, le=10000)

    @field_validator("chunk_overlap")
    @classmethod
    def validate_overlap(cls, v: int, info) -> int:
        chunk_size = info.data.get("chunk_size", 700)
        if v >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return v

    @field_validator("groq_reasoning_effort")
    @classmethod
    def validate_reasoning_effort(cls, v: str) -> str:
        allowed = {"low", "medium", "high"}
        cleaned = v.strip().lower()
        if cleaned not in allowed:
            raise ValueError(f"groq_reasoning_effort must be one of {sorted(allowed)}")
        return cleaned

    @property
    def cors_origins(self) -> List[str]:
        origins = [o.strip() for o in self.frontend_origin.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def resolved_pdf_path(self) -> Path:
        p = Path(self.pdf_path)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def resolved_chroma_dir(self) -> Path:
        p = Path(self.chroma_persist_dir)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def groq_configured(self) -> bool:
        key = self.groq_api_key.strip()
        return bool(key) and key != "your_groq_api_key_here"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()

"""Tests for configuration validation and derived settings."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import PROJECT_ROOT, Settings


def test_defaults_and_derived_paths() -> None:
    settings = Settings(_env_file=None)
    assert settings.groq_model == "openai/gpt-oss-120b"
    assert settings.chunk_size == 700
    assert settings.chunk_overlap == 120
    assert settings.max_message_length == 2000
    assert settings.groq_configured is False
    assert settings.resolved_pdf_path == (PROJECT_ROOT / "the-digital-deadlock.pdf").resolve()
    assert settings.resolved_chroma_dir == (PROJECT_ROOT / "backend/data/chroma").resolve()
    assert settings.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_groq_configured_rejects_placeholder() -> None:
    placeholder = Settings(_env_file=None, groq_api_key="your_groq_api_key_here")
    assert placeholder.groq_configured is False

    real = Settings(_env_file=None, groq_api_key="test-secret-value")
    assert real.groq_configured is True


def test_validation_rejects_invalid_chunk_overlap_and_reasoning_effort() -> None:
    with pytest.raises(ValidationError, match="chunk_overlap"):
        Settings(_env_file=None, chunk_size=300, chunk_overlap=300)

    with pytest.raises(ValidationError, match="groq_reasoning_effort"):
        Settings(_env_file=None, groq_reasoning_effort="extreme")


def test_absolute_paths_are_preserved(tmp_path: Path) -> None:
    pdf = tmp_path / "book.pdf"
    chroma = tmp_path / "chroma"
    settings = Settings(_env_file=None, pdf_path=str(pdf), chroma_persist_dir=str(chroma))
    assert settings.resolved_pdf_path == pdf
    assert settings.resolved_chroma_dir == chroma

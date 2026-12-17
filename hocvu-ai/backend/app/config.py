"""Settings loaded from a single repository-relative file and environment variables."""

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, PositiveFloat, PositiveInt, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8-sig", extra="ignore"
    )
    app_name: str = "HocVu AI"
    backend_host: str = "127.0.0.1"
    backend_port: int = Field(8000, ge=1, le=65535)
    frontend_url: str = "http://localhost:5173"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b-instruct"
    ollama_timeout_seconds: PositiveFloat | None = None
    ollama_timeout_ms: PositiveInt | None = None
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_device: Literal["auto", "cpu", "cuda"] = "auto"
    hf_cache_dir: Path = Path(".cache/huggingface")
    chunk_size: int = Field(350, ge=8, le=480)
    chunk_overlap: int = Field(50, ge=0)
    bm25_k1: PositiveFloat = 1.5
    bm25_b: float = Field(0.75, ge=0, le=1)
    top_k: int = Field(5, ge=1, le=50)
    rrf_k: PositiveInt = 60
    min_coverage: float = Field(0.50, ge=0, le=1)
    min_similarity: float = Field(0.845, ge=0, le=1)
    hybrid_similarity: float = Field(0.84, ge=0, le=1)
    max_upload_size_mb: PositiveInt = 15
    session_ttl_seconds: PositiveInt = 3600
    log_level: str = "INFO"

    @model_validator(mode="after")
    def resolve_values(self) -> Self:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        if self.ollama_timeout_seconds is None:
            self.ollama_timeout_seconds = (self.ollama_timeout_ms or 120000) / 1000
        self.ollama_base_url = self.ollama_base_url.rstrip("/")
        self.hf_cache_dir = (ROOT / self.hf_cache_dir).resolve()
        return self

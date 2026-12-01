"""Application configuration loaded from environment variables or .env."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for SwasthSathi agent, live APIs, and monitoring."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    llm_provider: Literal["auto", "gemini", "openai", "rule_based"] = Field(
        default="auto",
        alias="SWASTHSATHI_LLM_PROVIDER",
    )
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", alias="GEMINI_MODEL")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")

    ncbi_email: str = Field(default="swasthsathi-agent@example.org", alias="NCBI_EMAIL")
    ncbi_api_key: str | None = Field(default=None, alias="NCBI_API_KEY")

    http_timeout_seconds: float = Field(
        default=12.0,
        ge=1.0,
        le=60.0,
        alias="SWASTHSATHI_HTTP_TIMEOUT_SECONDS",
    )
    max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
        alias="SWASTHSATHI_MAX_RETRIES",
    )
    output_dir: Path = Field(default=Path("outputs"), alias="SWASTHSATHI_OUTPUT_DIR")

    def resolved_provider(self) -> Literal["gemini", "openai", "rule_based"]:
        """Resolve which LLM backend to use given explicit setting and available keys."""
        if self.llm_provider != "auto":
            return self.llm_provider
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        return "rule_based"

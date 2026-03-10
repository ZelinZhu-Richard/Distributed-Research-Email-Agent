"""Centralized configuration via pydantic-settings.

All tunables are driven by environment variables with sensible defaults
for local development. Production deployments override via env or .env file.
"""

from __future__ import annotations

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application-wide settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="RA_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Database ──────────────────────────────────────────────────────────
    db_host: str = Field(default="localhost", description="PostgreSQL host")
    db_port: int = Field(default=5432, description="PostgreSQL port")
    db_user: str = Field(default="research_agent", description="PostgreSQL user")
    db_password: str = Field(default="local_dev_only_changeme", description="PostgreSQL password")
    db_name: str = Field(default="research_agent", description="PostgreSQL database name")
    db_pool_min: int = Field(default=5, ge=1, description="Minimum pool connections")
    db_pool_max: int = Field(default=20, ge=1, description="Maximum pool connections")

    # ── Scraper ───────────────────────────────────────────────────────────
    scraper_max_concurrency: int = Field(
        default=10, ge=1, description="Max simultaneous HTTP requests across all domains"
    )
    scraper_request_timeout_s: int = Field(default=30, ge=1, description="Per-request timeout in seconds")
    scraper_user_agent: str = Field(
        default="ResearchAgentBot/1.0 (academic-outreach; +https://github.com/example)",
        description="User-Agent header sent with every request",
    )

    # ── Rate Limiter (Token Bucket) ───────────────────────────────────────
    rate_limit_tokens_per_second: float = Field(
        default=2.0, gt=0, description="Tokens added to the bucket per second per domain"
    )
    rate_limit_bucket_capacity: int = Field(
        default=5, ge=1, description="Maximum burst capacity of the token bucket per domain"
    )

    # ── Retry / Backoff ───────────────────────────────────────────────────
    retry_max_attempts: int = Field(default=5, ge=1, description="Max retry attempts on transient failure")
    retry_base_delay_s: float = Field(default=1.0, gt=0, description="Base delay for exponential backoff")
    retry_max_delay_s: float = Field(default=60.0, gt=0, description="Ceiling for exponential backoff delay")

    # ── LLM (Anthropic) ──────────────────────────────────────────────────
    anthropic_api_key: str = Field(default="", description="Anthropic API key")
    anthropic_model: str = Field(
        default="claude-sonnet-4-6", description="Model ID for agent calls"
    )
    anthropic_max_tokens: int = Field(default=2048, ge=128, description="Max tokens per LLM response")
    agent_max_concurrency: int = Field(default=5, ge=1, description="Max parallel LLM calls")
    evaluator_score_threshold: int = Field(
        default=8, ge=1, le=10, description="Minimum alignment score to trigger email drafting"
    )

    # ── User Profile (for email drafting) ─────────────────────────────────
    user_full_name: str = Field(default="", description="Your full name for outreach emails")
    user_email: str = Field(default="", description="Your email address (From: header)")
    user_university: str = Field(default="", description="Your university or institution")
    user_department: str = Field(default="", description="Your department or program")
    user_degree_level: str = Field(default="Undergraduate", description="e.g. Undergraduate, Masters, PhD")
    user_research_interests: str = Field(
        default="",
        description="Comma-separated list of your research interests for alignment matching",
    )

    # ── SMTP ──────────────────────────────────────────────────────────────
    smtp_host: str = Field(default="localhost", description="SMTP server hostname")
    smtp_port: int = Field(default=587, description="SMTP server port")
    smtp_user: str = Field(default="", description="SMTP auth username")
    smtp_password: str = Field(default="", description="SMTP auth password")
    smtp_use_tls: bool = Field(default=True, description="Use STARTTLS for SMTP")
    smtp_dry_run: bool = Field(default=True, description="If True, log emails instead of sending")

    # ── Logging ───────────────────────────────────────────────────────────
    log_level: str = Field(default="INFO", description="Root log level")

    @property
    def dsn(self) -> str:
        """Build a PostgreSQL DSN string from individual components."""
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"


settings = Settings()

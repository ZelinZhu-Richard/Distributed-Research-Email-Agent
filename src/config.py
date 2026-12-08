"""Settings, read from RA_* environment variables or .env."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

Mode = Literal["preview", "draft", "auto"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RA_", env_file=".env", extra="ignore")

    profile_path: Path = Path("profile.yaml")
    playbook_dir: Path = Path("playbooks")
    log_level: str = "WARNING"

    # Database
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "research_agent"
    db_password: SecretStr = SecretStr("local_dev_only_changeme")
    db_name: str = "research_agent"
    db_pool_max: int = Field(default=10, ge=2)

    # Claude
    anthropic_api_key: SecretStr = SecretStr("")
    model_fast: str = "claude-haiku-5-5"
    model_smart: str = "claude-sonnet-5-5"
    max_llm_calls_per_run: int = Field(default=150, ge=1)

    # Web
    openalex_api_key: SecretStr = SecretStr("")
    user_agent: str = "ResearchOutreachBot/2.0"
    request_timeout_s: float = 30
    requests_per_second_per_site: float = Field(default=1.0, gt=0)
    max_directory_pages: int = Field(default=5, ge=1)
    # While False, pages on your own machine or network are refused, and HTTP(S)_PROXY is
    # ignored, because a proxy connects to addresses the agent can't check. Tests set it True.
    allow_private_hosts: bool = False

    # Delivery
    delivery_mode: Mode = "draft"
    min_fit: int = Field(default=7, ge=1, le=10)
    auto_min_fit: int = Field(default=8, ge=1, le=10)
    max_per_day: int = Field(default=10, ge=1)
    max_per_org: int = Field(default=2, ge=1)
    org_window_days: int = Field(default=30, ge=1)

    gmail_address: str = ""
    gmail_app_password: SecretStr = SecretStr("")
    imap_host: str = "imap.gmail.com"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_starttls: bool = True

    # Worker
    concurrency: int = Field(default=4, ge=1)
    max_attempts: int = Field(default=4, ge=1)
    retry_base_s: float = Field(default=5.0, ge=0)
    lease_s: int = Field(default=600, ge=1)

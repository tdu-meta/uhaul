"""Configuration management for U-Haul.

Loads settings from YAML config file with environment variable overrides.
Environment variables use UHAUL_ prefix and __ delimiter for nesting.

Examples:
    UHAUL_AWS_S3__BUCKET_NAME=my-bucket
    UHAUL_DATABASE__URL=postgresql://localhost/uhaul
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class GooglePhotosSettings(BaseModel):
    """Google Photos API settings."""

    credentials_file: Path
    token_file: Path
    scopes: list[str]


class AWSS3Settings(BaseModel):
    """AWS S3 Glacier settings."""

    bucket_name: str
    region: str
    storage_class: str = "DEEP_ARCHIVE"


class MigrationSettings(BaseModel):
    """Migration behavior settings."""

    min_file_size_mb: int = 10
    batch_size: int = 50
    delete_after_migration: bool = False
    temp_dir: Path


class PrefectSettings(BaseModel):
    """Prefect workflow settings."""

    schedule_cron: str
    work_pool: str


class DatabaseSettings(BaseModel):
    """Database connection settings."""

    url: str


class WebSettings(BaseModel):
    """Web interface settings."""

    host: str
    port: int
    debug: bool = False


def _load_yaml_config(yaml_file: Path | None = None) -> dict[str, Any]:
    """Load configuration from YAML file."""
    if yaml_file is None:
        # Default to config.yaml in project root
        yaml_file = Path(os.getenv("UHAUL_CONFIG_PATH", "config.yaml"))

    if not yaml_file.exists():
        return {}

    with open(yaml_file) as f:
        return yaml.safe_load(f) or {}


class Settings(BaseSettings):
    """Application settings.

    Loaded from YAML config file with environment variable overrides.
    """

    google_photos: GooglePhotosSettings
    aws_s3: AWSS3Settings
    migration: MigrationSettings
    prefect: PrefectSettings
    database: DatabaseSettings
    web: WebSettings

    model_config = SettingsConfigDict(
        env_prefix="UHAUL_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    def __init__(self, _yaml_file: Path | None = None, **kwargs: Any) -> None:
        """Initialize settings from YAML and environment."""
        yaml_config = _load_yaml_config(_yaml_file)
        # Merge YAML config with any explicit kwargs (env vars handled by pydantic)
        merged = {**yaml_config, **kwargs}
        super().__init__(**merged)


# Module-level cache for singleton
_settings: Settings | None = None


def get_settings() -> Settings:
    """Get application settings (cached singleton).

    Returns:
        Settings instance loaded from config.yaml and environment.
    """
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings

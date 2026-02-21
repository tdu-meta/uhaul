# Core Infrastructure Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement configuration management, database models, and Alembic migrations for the U-Haul photo migration tool.

**Architecture:** Pydantic Settings loads config from YAML with environment variable overrides. SQLAlchemy 2.0 models organized by domain (migration, recovery, metadata). Alembic manages schema migrations.

**Tech Stack:** Python 3.9+, Pydantic 2.x, pydantic-settings, SQLAlchemy 2.0, Alembic, PyYAML

---

## Task 1: Configuration Management

**Files:**
- Create: `uhaul/core/config.py`
- Create: `tests/core/__init__.py`
- Create: `tests/core/test_config.py`
- Create: `tests/__init__.py`

**Step 1: Create test directory structure**

```bash
mkdir -p tests/core
touch tests/__init__.py tests/core/__init__.py
```

**Step 2: Write the failing test**

Create `tests/core/test_config.py`:

```python
"""Tests for configuration management."""

import os
import tempfile
from pathlib import Path

import pytest
import yaml


class TestSettings:
    """Test Settings class."""

    def test_loads_from_yaml(self, tmp_path: Path) -> None:
        """Settings loads configuration from YAML file."""
        config_data = {
            "google_photos": {
                "credentials_file": "credentials/google.json",
                "token_file": "credentials/token.json",
                "scopes": ["https://www.googleapis.com/auth/photoslibrary.readonly"],
            },
            "aws_s3": {
                "bucket_name": "test-bucket",
                "region": "us-west-2",
                "storage_class": "DEEP_ARCHIVE",
            },
            "migration": {
                "min_file_size_mb": 5,
                "batch_size": 25,
                "delete_after_migration": False,
                "temp_dir": "temp",
            },
            "prefect": {
                "schedule_cron": "0 3 * * 0",
                "work_pool": "test-pool",
            },
            "database": {
                "url": "sqlite:///test.db",
            },
            "web": {
                "host": "127.0.0.1",
                "port": 8080,
                "debug": True,
            },
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))

        from uhaul.core.config import Settings

        settings = Settings(_yaml_file=config_file)

        assert settings.google_photos.credentials_file == Path("credentials/google.json")
        assert settings.aws_s3.bucket_name == "test-bucket"
        assert settings.aws_s3.region == "us-west-2"
        assert settings.migration.min_file_size_mb == 5
        assert settings.database.url == "sqlite:///test.db"
        assert settings.web.port == 8080

    def test_env_override(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Environment variables override YAML settings."""
        config_data = {
            "google_photos": {
                "credentials_file": "credentials/google.json",
                "token_file": "credentials/token.json",
                "scopes": ["https://www.googleapis.com/auth/photoslibrary.readonly"],
            },
            "aws_s3": {
                "bucket_name": "yaml-bucket",
                "region": "us-east-1",
                "storage_class": "DEEP_ARCHIVE",
            },
            "migration": {
                "min_file_size_mb": 10,
                "batch_size": 50,
                "delete_after_migration": False,
                "temp_dir": "temp",
            },
            "prefect": {
                "schedule_cron": "0 2 * * 0",
                "work_pool": "uhaul-pool",
            },
            "database": {
                "url": "sqlite:///uhaul.db",
            },
            "web": {
                "host": "0.0.0.0",
                "port": 5000,
                "debug": False,
            },
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))

        monkeypatch.setenv("UHAUL_AWS_S3__BUCKET_NAME", "env-bucket")
        monkeypatch.setenv("UHAUL_DATABASE__URL", "postgresql://localhost/uhaul")

        from uhaul.core.config import Settings

        settings = Settings(_yaml_file=config_file)

        assert settings.aws_s3.bucket_name == "env-bucket"
        assert settings.database.url == "postgresql://localhost/uhaul"

    def test_default_values(self, tmp_path: Path) -> None:
        """Settings uses defaults for optional fields."""
        config_data = {
            "google_photos": {
                "credentials_file": "creds.json",
                "token_file": "token.json",
                "scopes": ["scope1"],
            },
            "aws_s3": {
                "bucket_name": "bucket",
                "region": "us-east-1",
            },
            "migration": {
                "min_file_size_mb": 10,
                "batch_size": 50,
                "temp_dir": "temp",
            },
            "prefect": {
                "schedule_cron": "0 2 * * 0",
                "work_pool": "pool",
            },
            "database": {
                "url": "sqlite:///db.sqlite",
            },
            "web": {
                "host": "localhost",
                "port": 5000,
            },
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))

        from uhaul.core.config import Settings

        settings = Settings(_yaml_file=config_file)

        assert settings.aws_s3.storage_class == "DEEP_ARCHIVE"
        assert settings.migration.delete_after_migration is False
        assert settings.web.debug is False


class TestGetSettings:
    """Test get_settings function."""

    def test_returns_singleton(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """get_settings returns cached singleton."""
        config_data = {
            "google_photos": {
                "credentials_file": "creds.json",
                "token_file": "token.json",
                "scopes": ["scope"],
            },
            "aws_s3": {"bucket_name": "bucket", "region": "us-east-1"},
            "migration": {"min_file_size_mb": 10, "batch_size": 50, "temp_dir": "temp"},
            "prefect": {"schedule_cron": "0 2 * * 0", "work_pool": "pool"},
            "database": {"url": "sqlite:///test.db"},
            "web": {"host": "localhost", "port": 5000},
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))

        monkeypatch.setenv("UHAUL_CONFIG_PATH", str(config_file))

        from uhaul.core import config as config_module

        # Clear any cached settings
        config_module._settings = None

        settings1 = config_module.get_settings()
        settings2 = config_module.get_settings()

        assert settings1 is settings2
```

**Step 3: Run test to verify it fails**

Run: `pytest tests/core/test_config.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'uhaul.core.config'"

**Step 4: Write the implementation**

Create `uhaul/core/config.py`:

```python
"""Configuration management for U-Haul.

Loads settings from YAML config file with environment variable overrides.
Environment variables use UHAUL_ prefix and __ delimiter for nesting.

Examples:
    UHAUL_AWS_S3__BUCKET_NAME=my-bucket
    UHAUL_DATABASE__URL=postgresql://localhost/uhaul
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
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
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/core/test_config.py -v`
Expected: All 4 tests PASS

**Step 6: Commit**

```bash
git add uhaul/core/config.py tests/
git commit -m "feat(core): add configuration management with YAML and env override"
```

---

## Task 2: Database Model Base and Enums

**Files:**
- Create: `uhaul/core/models/__init__.py`
- Create: `uhaul/core/models/base.py`
- Create: `tests/core/test_models_base.py`

**Step 1: Write the failing test**

Create `tests/core/test_models_base.py`:

```python
"""Tests for database model base classes."""

from datetime import datetime

import pytest
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, sessionmaker


class TestTimestampMixin:
    """Test TimestampMixin adds created_at and updated_at."""

    def test_created_at_auto_set(self) -> None:
        """created_at is automatically set on insert."""
        from uhaul.core.models.base import Base, TimestampMixin

        class TestModel(TimestampMixin, Base):
            __tablename__ = "test_timestamp"
            id = Column(Integer, primary_key=True)
            name = Column(String(50))

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)

        with SessionLocal() as session:
            obj = TestModel(name="test")
            session.add(obj)
            session.commit()
            session.refresh(obj)

            assert obj.created_at is not None
            assert isinstance(obj.created_at, datetime)
            assert obj.updated_at is not None

    def test_updated_at_changes_on_update(self) -> None:
        """updated_at changes when record is modified."""
        from uhaul.core.models.base import Base, TimestampMixin

        class TestModel(TimestampMixin, Base):
            __tablename__ = "test_timestamp_update"
            id = Column(Integer, primary_key=True)
            name = Column(String(50))

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)

        with SessionLocal() as session:
            obj = TestModel(name="original")
            session.add(obj)
            session.commit()
            session.refresh(obj)
            original_updated = obj.updated_at

            # Modify and save
            obj.name = "modified"
            session.commit()
            session.refresh(obj)

            # updated_at should be >= original (may be same in fast test)
            assert obj.updated_at >= original_updated


class TestEnums:
    """Test status enums."""

    def test_migration_status_values(self) -> None:
        """MigrationStatus has expected values."""
        from uhaul.core.models.base import MigrationStatus

        assert MigrationStatus.PENDING.value == "pending"
        assert MigrationStatus.IN_PROGRESS.value == "in_progress"
        assert MigrationStatus.COMPLETED.value == "completed"
        assert MigrationStatus.FAILED.value == "failed"

    def test_photo_status_values(self) -> None:
        """PhotoStatus has expected values."""
        from uhaul.core.models.base import PhotoStatus

        assert PhotoStatus.PENDING.value == "pending"
        assert PhotoStatus.MIGRATED.value == "migrated"
        assert PhotoStatus.FAILED.value == "failed"
        assert PhotoStatus.DELETED.value == "deleted"

    def test_recovery_status_values(self) -> None:
        """RecoveryStatus has expected values."""
        from uhaul.core.models.base import RecoveryStatus

        assert RecoveryStatus.PENDING.value == "pending"
        assert RecoveryStatus.RESTORING.value == "restoring"
        assert RecoveryStatus.AVAILABLE.value == "available"
        assert RecoveryStatus.DOWNLOADED.value == "downloaded"
        assert RecoveryStatus.FAILED.value == "failed"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_models_base.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Create models directory**

```bash
mkdir -p uhaul/core/models
touch uhaul/core/models/__init__.py
```

**Step 4: Write the implementation**

Create `uhaul/core/models/base.py`:

```python
"""Base classes and mixins for database models."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""

    pass


class TimestampMixin:
    """Mixin that adds created_at and updated_at timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class MigrationStatus(str, Enum):
    """Status of a migration job."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class PhotoStatus(str, Enum):
    """Status of an individual photo record."""

    PENDING = "pending"
    MIGRATED = "migrated"
    FAILED = "failed"
    DELETED = "deleted"


class RecoveryStatus(str, Enum):
    """Status of a recovery job."""

    PENDING = "pending"
    RESTORING = "restoring"
    AVAILABLE = "available"
    DOWNLOADED = "downloaded"
    FAILED = "failed"
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/core/test_models_base.py -v`
Expected: All tests PASS

**Step 6: Commit**

```bash
git add uhaul/core/models/
git commit -m "feat(core): add database model base class, mixins, and status enums"
```

---

## Task 3: Migration Models (MigrationJob, PhotoRecord)

**Files:**
- Create: `uhaul/core/models/migration.py`
- Create: `tests/core/test_models_migration.py`

**Step 1: Write the failing test**

Create `tests/core/test_models_migration.py`:

```python
"""Tests for migration database models."""

from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from uhaul.core.models.base import Base, MigrationStatus, PhotoStatus


class TestMigrationJob:
    """Test MigrationJob model."""

    @pytest.fixture
    def session(self):
        """Create in-memory database session."""
        from uhaul.core.models.migration import MigrationJob, PhotoRecord

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)
        with SessionLocal() as session:
            yield session

    def test_create_migration_job(self, session) -> None:
        """Can create a MigrationJob with required fields."""
        from uhaul.core.models.migration import MigrationJob

        job = MigrationJob(
            status=MigrationStatus.PENDING,
            total_files=10,
            total_size_bytes=1024 * 1024 * 100,  # 100 MB
        )
        session.add(job)
        session.commit()
        session.refresh(job)

        assert job.id is not None
        assert job.status == MigrationStatus.PENDING
        assert job.total_files == 10
        assert job.total_size_bytes == 104857600
        assert job.migrated_files == 0
        assert job.created_at is not None

    def test_migration_job_with_costs(self, session) -> None:
        """MigrationJob tracks estimated and actual costs."""
        from uhaul.core.models.migration import MigrationJob

        job = MigrationJob(
            status=MigrationStatus.COMPLETED,
            total_files=100,
            total_size_bytes=1024 * 1024 * 1024,  # 1 GB
            migrated_files=100,
            estimated_cost_usd=Decimal("0.000990"),
            actual_cost_usd=Decimal("0.001050"),
        )
        session.add(job)
        session.commit()
        session.refresh(job)

        assert job.estimated_cost_usd == Decimal("0.000990")
        assert job.actual_cost_usd == Decimal("0.001050")

    def test_migration_job_relationship_to_photos(self, session) -> None:
        """MigrationJob has relationship to PhotoRecords."""
        from uhaul.core.models.migration import MigrationJob, PhotoRecord

        job = MigrationJob(
            status=MigrationStatus.IN_PROGRESS,
            total_files=2,
            total_size_bytes=2048,
        )
        session.add(job)
        session.commit()

        photo1 = PhotoRecord(
            migration_job_id=job.id,
            google_photo_id="gphoto_123",
            filename="photo1.jpg",
            mime_type="image/jpeg",
            original_size_bytes=1024,
            status=PhotoStatus.PENDING,
        )
        photo2 = PhotoRecord(
            migration_job_id=job.id,
            google_photo_id="gphoto_456",
            filename="photo2.jpg",
            mime_type="image/jpeg",
            original_size_bytes=1024,
            status=PhotoStatus.PENDING,
        )
        session.add_all([photo1, photo2])
        session.commit()
        session.refresh(job)

        assert len(job.photos) == 2
        assert job.photos[0].filename in ["photo1.jpg", "photo2.jpg"]


class TestPhotoRecord:
    """Test PhotoRecord model."""

    @pytest.fixture
    def session(self):
        """Create in-memory database session."""
        from uhaul.core.models.migration import MigrationJob, PhotoRecord

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)
        with SessionLocal() as session:
            yield session

    @pytest.fixture
    def migration_job(self, session):
        """Create a migration job for tests."""
        from uhaul.core.models.migration import MigrationJob

        job = MigrationJob(
            status=MigrationStatus.PENDING,
            total_files=1,
            total_size_bytes=1024,
        )
        session.add(job)
        session.commit()
        return job

    def test_create_photo_record(self, session, migration_job) -> None:
        """Can create PhotoRecord with required fields."""
        from uhaul.core.models.migration import PhotoRecord

        photo = PhotoRecord(
            migration_job_id=migration_job.id,
            google_photo_id="gphoto_abc123",
            filename="vacation_photo.jpg",
            mime_type="image/jpeg",
            original_size_bytes=5242880,  # 5 MB
            status=PhotoStatus.PENDING,
        )
        session.add(photo)
        session.commit()
        session.refresh(photo)

        assert photo.id is not None
        assert photo.google_photo_id == "gphoto_abc123"
        assert photo.filename == "vacation_photo.jpg"
        assert photo.s3_key is None
        assert photo.migrated_at is None

    def test_photo_record_with_s3_data(self, session, migration_job) -> None:
        """PhotoRecord stores S3 metadata after migration."""
        from uhaul.core.models.migration import PhotoRecord

        photo = PhotoRecord(
            migration_job_id=migration_job.id,
            google_photo_id="gphoto_xyz",
            filename="video.mp4",
            mime_type="video/mp4",
            original_size_bytes=104857600,  # 100 MB
            status=PhotoStatus.MIGRATED,
            s3_key="photos/2024/01/video.mp4",
            s3_version_id="v1abc123",
            file_hash="sha256:abcdef1234567890",
            storage_cost_usd=Decimal("0.000099"),
            migrated_at=datetime.utcnow(),
        )
        session.add(photo)
        session.commit()
        session.refresh(photo)

        assert photo.s3_key == "photos/2024/01/video.mp4"
        assert photo.s3_version_id == "v1abc123"
        assert photo.file_hash == "sha256:abcdef1234567890"
        assert photo.storage_cost_usd == Decimal("0.000099")
        assert photo.migrated_at is not None

    def test_photo_record_metadata_json(self, session, migration_job) -> None:
        """PhotoRecord stores EXIF and other metadata as JSON."""
        from uhaul.core.models.migration import PhotoRecord

        metadata = {
            "width": 4032,
            "height": 3024,
            "camera_make": "Apple",
            "camera_model": "iPhone 15 Pro",
            "date_taken": "2024-01-15T10:30:00Z",
            "gps_latitude": 37.7749,
            "gps_longitude": -122.4194,
        }

        photo = PhotoRecord(
            migration_job_id=migration_job.id,
            google_photo_id="gphoto_meta",
            filename="with_exif.jpg",
            mime_type="image/jpeg",
            original_size_bytes=3145728,
            status=PhotoStatus.PENDING,
            metadata_json=metadata,
        )
        session.add(photo)
        session.commit()
        session.refresh(photo)

        assert photo.metadata_json["width"] == 4032
        assert photo.metadata_json["camera_model"] == "iPhone 15 Pro"
        assert photo.metadata_json["gps_latitude"] == 37.7749

    def test_photo_record_relationship_to_job(self, session, migration_job) -> None:
        """PhotoRecord has back-reference to MigrationJob."""
        from uhaul.core.models.migration import PhotoRecord

        photo = PhotoRecord(
            migration_job_id=migration_job.id,
            google_photo_id="gphoto_ref",
            filename="test.jpg",
            mime_type="image/jpeg",
            original_size_bytes=1024,
            status=PhotoStatus.PENDING,
        )
        session.add(photo)
        session.commit()
        session.refresh(photo)

        assert photo.migration_job is not None
        assert photo.migration_job.id == migration_job.id
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_models_migration.py -v`
Expected: FAIL with "ModuleNotFoundError"

**Step 3: Write the implementation**

Create `uhaul/core/models/migration.py`:

```python
"""Migration-related database models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from uhaul.core.models.base import Base, MigrationStatus, PhotoStatus, TimestampMixin

if TYPE_CHECKING:
    from uhaul.core.models.metadata import Album


class MigrationJob(TimestampMixin, Base):
    """Tracks a batch migration operation."""

    __tablename__ = "migration_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[MigrationStatus] = mapped_column(
        Enum(MigrationStatus),
        default=MigrationStatus.PENDING,
        nullable=False,
    )
    total_files: Mapped[int] = mapped_column(nullable=False)
    total_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    migrated_files: Mapped[int] = mapped_column(default=0, nullable=False)
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    actual_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    error_message: Mapped[str | None] = mapped_column(Text)

    # Relationships
    photos: Mapped[list["PhotoRecord"]] = relationship(
        "PhotoRecord",
        back_populates="migration_job",
        cascade="all, delete-orphan",
    )


class PhotoRecord(TimestampMixin, Base):
    """Tracks an individual migrated file."""

    __tablename__ = "photo_records"
    __table_args__ = (
        Index("ix_photo_records_google_photo_id", "google_photo_id"),
        Index("ix_photo_records_status", "status"),
        Index("ix_photo_records_s3_key", "s3_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    migration_job_id: Mapped[int] = mapped_column(
        ForeignKey("migration_jobs.id"),
        nullable=False,
    )
    google_photo_id: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    original_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(1000))
    s3_version_id: Mapped[str | None] = mapped_column(String(255))
    file_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[PhotoStatus] = mapped_column(
        Enum(PhotoStatus),
        default=PhotoStatus.PENDING,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    storage_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    migrated_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Relationships
    migration_job: Mapped["MigrationJob"] = relationship(
        "MigrationJob",
        back_populates="photos",
    )
    albums: Mapped[list["Album"]] = relationship(
        "Album",
        secondary="photo_albums",
        back_populates="photos",
    )
    recovery_jobs: Mapped[list["RecoveryJob"]] = relationship(
        "RecoveryJob",
        back_populates="photo_record",
        cascade="all, delete-orphan",
    )


# Forward reference for RecoveryJob - will be defined in recovery.py
from uhaul.core.models.recovery import RecoveryJob  # noqa: E402, F401
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/core/test_models_migration.py -v`
Expected: FAIL (RecoveryJob import will fail - that's expected, we'll fix in next task)

**Step 5: Create stub for recovery module**

Create `uhaul/core/models/recovery.py` (stub):

```python
"""Recovery-related database models (stub for import)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.orm import Mapped, relationship

from uhaul.core.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from uhaul.core.models.migration import PhotoRecord


class RecoveryJob(TimestampMixin, Base):
    """Tracks a Glacier restore request (stub)."""

    __tablename__ = "recovery_jobs"

    id: Mapped[int]
    photo_record: Mapped["PhotoRecord"]
```

**Step 6: Run tests again**

Run: `pytest tests/core/test_models_migration.py -v`
Expected: Still failing due to incomplete stub

**Step 7: Fix migration.py imports**

Update `uhaul/core/models/migration.py` - remove the bottom import and update relationships:

```python
"""Migration-related database models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from uhaul.core.models.base import Base, MigrationStatus, PhotoStatus, TimestampMixin

if TYPE_CHECKING:
    from uhaul.core.models.metadata import Album
    from uhaul.core.models.recovery import RecoveryJob


class MigrationJob(TimestampMixin, Base):
    """Tracks a batch migration operation."""

    __tablename__ = "migration_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[MigrationStatus] = mapped_column(
        Enum(MigrationStatus),
        default=MigrationStatus.PENDING,
        nullable=False,
    )
    total_files: Mapped[int] = mapped_column(nullable=False)
    total_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    migrated_files: Mapped[int] = mapped_column(default=0, nullable=False)
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    actual_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    error_message: Mapped[str | None] = mapped_column(Text)

    # Relationships
    photos: Mapped[list["PhotoRecord"]] = relationship(
        "PhotoRecord",
        back_populates="migration_job",
        cascade="all, delete-orphan",
    )


class PhotoRecord(TimestampMixin, Base):
    """Tracks an individual migrated file."""

    __tablename__ = "photo_records"
    __table_args__ = (
        Index("ix_photo_records_google_photo_id", "google_photo_id"),
        Index("ix_photo_records_status", "status"),
        Index("ix_photo_records_s3_key", "s3_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    migration_job_id: Mapped[int] = mapped_column(
        ForeignKey("migration_jobs.id"),
        nullable=False,
    )
    google_photo_id: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    original_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    s3_key: Mapped[str | None] = mapped_column(String(1000))
    s3_version_id: Mapped[str | None] = mapped_column(String(255))
    file_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[PhotoStatus] = mapped_column(
        Enum(PhotoStatus),
        default=PhotoStatus.PENDING,
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    storage_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    migrated_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Relationships
    migration_job: Mapped["MigrationJob"] = relationship(
        "MigrationJob",
        back_populates="photos",
    )
    albums: Mapped[list["Album"]] = relationship(
        "Album",
        secondary="photo_albums",
        back_populates="photos",
    )
    recovery_jobs: Mapped[list["RecoveryJob"]] = relationship(
        "RecoveryJob",
        back_populates="photo_record",
        cascade="all, delete-orphan",
    )
```

**Step 8: Run tests**

Run: `pytest tests/core/test_models_migration.py -v`
Expected: All tests PASS

**Step 9: Commit**

```bash
git add uhaul/core/models/migration.py uhaul/core/models/recovery.py tests/core/test_models_migration.py
git commit -m "feat(core): add MigrationJob and PhotoRecord models"
```

---

## Task 4: Recovery Model

**Files:**
- Modify: `uhaul/core/models/recovery.py`
- Create: `tests/core/test_models_recovery.py`

**Step 1: Write the failing test**

Create `tests/core/test_models_recovery.py`:

```python
"""Tests for recovery database models."""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from uhaul.core.models.base import Base, MigrationStatus, PhotoStatus, RecoveryStatus


class TestRecoveryJob:
    """Test RecoveryJob model."""

    @pytest.fixture
    def session(self):
        """Create in-memory database session."""
        from uhaul.core.models.migration import MigrationJob, PhotoRecord
        from uhaul.core.models.recovery import RecoveryJob

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)
        with SessionLocal() as session:
            yield session

    @pytest.fixture
    def photo_record(self, session):
        """Create a photo record for tests."""
        from uhaul.core.models.migration import MigrationJob, PhotoRecord

        job = MigrationJob(
            status=MigrationStatus.COMPLETED,
            total_files=1,
            total_size_bytes=1024,
        )
        session.add(job)
        session.commit()

        photo = PhotoRecord(
            migration_job_id=job.id,
            google_photo_id="gphoto_recovery_test",
            filename="archived_photo.jpg",
            mime_type="image/jpeg",
            original_size_bytes=5242880,
            status=PhotoStatus.MIGRATED,
            s3_key="photos/2024/archived_photo.jpg",
        )
        session.add(photo)
        session.commit()
        return photo

    def test_create_recovery_job(self, session, photo_record) -> None:
        """Can create RecoveryJob with required fields."""
        from uhaul.core.models.recovery import RecoveryJob

        recovery = RecoveryJob(
            photo_record_id=photo_record.id,
            status=RecoveryStatus.PENDING,
            restore_tier="Bulk",
        )
        session.add(recovery)
        session.commit()
        session.refresh(recovery)

        assert recovery.id is not None
        assert recovery.status == RecoveryStatus.PENDING
        assert recovery.restore_tier == "Bulk"
        assert recovery.created_at is not None

    def test_recovery_job_with_restore_data(self, session, photo_record) -> None:
        """RecoveryJob tracks restore expiry and costs."""
        from uhaul.core.models.recovery import RecoveryJob

        expiry = datetime.utcnow() + timedelta(days=7)

        recovery = RecoveryJob(
            photo_record_id=photo_record.id,
            status=RecoveryStatus.AVAILABLE,
            restore_tier="Standard",
            restore_expiry=expiry,
            retrieval_cost_usd=Decimal("0.10"),
            completed_at=datetime.utcnow(),
        )
        session.add(recovery)
        session.commit()
        session.refresh(recovery)

        assert recovery.restore_expiry is not None
        assert recovery.retrieval_cost_usd == Decimal("0.10")
        assert recovery.completed_at is not None

    def test_recovery_job_relationship_to_photo(self, session, photo_record) -> None:
        """RecoveryJob has back-reference to PhotoRecord."""
        from uhaul.core.models.recovery import RecoveryJob

        recovery = RecoveryJob(
            photo_record_id=photo_record.id,
            status=RecoveryStatus.RESTORING,
            restore_tier="Expedited",
        )
        session.add(recovery)
        session.commit()
        session.refresh(recovery)

        assert recovery.photo_record is not None
        assert recovery.photo_record.id == photo_record.id
        assert recovery.photo_record.filename == "archived_photo.jpg"

    def test_photo_record_has_recovery_jobs(self, session, photo_record) -> None:
        """PhotoRecord can have multiple recovery jobs."""
        from uhaul.core.models.recovery import RecoveryJob

        recovery1 = RecoveryJob(
            photo_record_id=photo_record.id,
            status=RecoveryStatus.FAILED,
            restore_tier="Bulk",
            error_message="Network error",
        )
        recovery2 = RecoveryJob(
            photo_record_id=photo_record.id,
            status=RecoveryStatus.COMPLETED,
            restore_tier="Standard",
        )
        session.add_all([recovery1, recovery2])
        session.commit()
        session.refresh(photo_record)

        assert len(photo_record.recovery_jobs) == 2
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_models_recovery.py -v`
Expected: FAIL

**Step 3: Write the implementation**

Replace `uhaul/core/models/recovery.py`:

```python
"""Recovery-related database models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from uhaul.core.models.base import Base, RecoveryStatus, TimestampMixin

if TYPE_CHECKING:
    from uhaul.core.models.migration import PhotoRecord


class RecoveryJob(TimestampMixin, Base):
    """Tracks a Glacier restore request."""

    __tablename__ = "recovery_jobs"
    __table_args__ = (Index("ix_recovery_jobs_status", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    photo_record_id: Mapped[int] = mapped_column(
        ForeignKey("photo_records.id"),
        nullable=False,
    )
    status: Mapped[RecoveryStatus] = mapped_column(
        Enum(RecoveryStatus),
        default=RecoveryStatus.PENDING,
        nullable=False,
    )
    restore_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    restore_expiry: Mapped[datetime | None] = mapped_column(DateTime)
    retrieval_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    error_message: Mapped[str | None] = mapped_column(Text)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Relationships
    photo_record: Mapped["PhotoRecord"] = relationship(
        "PhotoRecord",
        back_populates="recovery_jobs",
    )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/core/test_models_recovery.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add uhaul/core/models/recovery.py tests/core/test_models_recovery.py
git commit -m "feat(core): add RecoveryJob model for Glacier restore tracking"
```

---

## Task 5: Metadata Models (Album, PhotoAlbum)

**Files:**
- Create: `uhaul/core/models/metadata.py`
- Create: `tests/core/test_models_metadata.py`

**Step 1: Write the failing test**

Create `tests/core/test_models_metadata.py`:

```python
"""Tests for metadata database models."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from uhaul.core.models.base import Base, MigrationStatus, PhotoStatus


class TestAlbum:
    """Test Album model."""

    @pytest.fixture
    def session(self):
        """Create in-memory database session."""
        from uhaul.core.models.metadata import Album, PhotoAlbum
        from uhaul.core.models.migration import MigrationJob, PhotoRecord

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)
        with SessionLocal() as session:
            yield session

    def test_create_album(self, session) -> None:
        """Can create an Album."""
        from uhaul.core.models.metadata import Album

        album = Album(
            google_album_id="album_123abc",
            title="Vacation 2024",
        )
        session.add(album)
        session.commit()
        session.refresh(album)

        assert album.id is not None
        assert album.google_album_id == "album_123abc"
        assert album.title == "Vacation 2024"
        assert album.created_at is not None

    def test_album_google_id_unique(self, session) -> None:
        """Album google_album_id must be unique."""
        from sqlalchemy.exc import IntegrityError

        from uhaul.core.models.metadata import Album

        album1 = Album(google_album_id="same_id", title="Album 1")
        album2 = Album(google_album_id="same_id", title="Album 2")

        session.add(album1)
        session.commit()

        session.add(album2)
        with pytest.raises(IntegrityError):
            session.commit()


class TestPhotoAlbum:
    """Test PhotoAlbum association."""

    @pytest.fixture
    def session(self):
        """Create in-memory database session."""
        from uhaul.core.models.metadata import Album, PhotoAlbum
        from uhaul.core.models.migration import MigrationJob, PhotoRecord

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)
        with SessionLocal() as session:
            yield session

    @pytest.fixture
    def migration_job(self, session):
        """Create migration job for tests."""
        from uhaul.core.models.migration import MigrationJob

        job = MigrationJob(
            status=MigrationStatus.COMPLETED,
            total_files=2,
            total_size_bytes=2048,
        )
        session.add(job)
        session.commit()
        return job

    def test_photo_can_belong_to_multiple_albums(self, session, migration_job) -> None:
        """Photo can be associated with multiple albums."""
        from uhaul.core.models.metadata import Album
        from uhaul.core.models.migration import PhotoRecord

        album1 = Album(google_album_id="album_1", title="Family")
        album2 = Album(google_album_id="album_2", title="2024")
        session.add_all([album1, album2])
        session.commit()

        photo = PhotoRecord(
            migration_job_id=migration_job.id,
            google_photo_id="gphoto_multi_album",
            filename="family_2024.jpg",
            mime_type="image/jpeg",
            original_size_bytes=1024,
            status=PhotoStatus.MIGRATED,
        )
        photo.albums = [album1, album2]
        session.add(photo)
        session.commit()
        session.refresh(photo)

        assert len(photo.albums) == 2
        album_titles = [a.title for a in photo.albums]
        assert "Family" in album_titles
        assert "2024" in album_titles

    def test_album_can_have_multiple_photos(self, session, migration_job) -> None:
        """Album can contain multiple photos."""
        from uhaul.core.models.metadata import Album
        from uhaul.core.models.migration import PhotoRecord

        album = Album(google_album_id="album_many", title="Vacation")
        session.add(album)
        session.commit()

        photo1 = PhotoRecord(
            migration_job_id=migration_job.id,
            google_photo_id="gphoto_1",
            filename="beach.jpg",
            mime_type="image/jpeg",
            original_size_bytes=1024,
            status=PhotoStatus.MIGRATED,
        )
        photo2 = PhotoRecord(
            migration_job_id=migration_job.id,
            google_photo_id="gphoto_2",
            filename="sunset.jpg",
            mime_type="image/jpeg",
            original_size_bytes=1024,
            status=PhotoStatus.MIGRATED,
        )
        photo1.albums = [album]
        photo2.albums = [album]
        session.add_all([photo1, photo2])
        session.commit()
        session.refresh(album)

        assert len(album.photos) == 2
        filenames = [p.filename for p in album.photos]
        assert "beach.jpg" in filenames
        assert "sunset.jpg" in filenames
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_models_metadata.py -v`
Expected: FAIL

**Step 3: Write the implementation**

Create `uhaul/core/models/metadata.py`:

```python
"""Metadata-related database models for album tracking."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Column, ForeignKey, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from uhaul.core.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from uhaul.core.models.migration import PhotoRecord


# Association table for many-to-many relationship
PhotoAlbum = Table(
    "photo_albums",
    Base.metadata,
    Column("photo_record_id", ForeignKey("photo_records.id"), primary_key=True),
    Column("album_id", ForeignKey("albums.id"), primary_key=True),
)


class Album(TimestampMixin, Base):
    """Tracks Google Photos albums for metadata preservation."""

    __tablename__ = "albums"

    id: Mapped[int] = mapped_column(primary_key=True)
    google_album_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)

    # Relationships
    photos: Mapped[list["PhotoRecord"]] = relationship(
        "PhotoRecord",
        secondary=PhotoAlbum,
        back_populates="albums",
    )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/core/test_models_metadata.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add uhaul/core/models/metadata.py tests/core/test_models_metadata.py
git commit -m "feat(core): add Album and PhotoAlbum models for metadata tracking"
```

---

## Task 6: Models Package Init

**Files:**
- Modify: `uhaul/core/models/__init__.py`

**Step 1: Write the failing test**

Add to `tests/core/test_models_base.py`:

```python
class TestModelsPackage:
    """Test models package exports."""

    def test_all_models_exported(self) -> None:
        """All models are exported from package."""
        from uhaul.core.models import (
            Album,
            Base,
            MigrationJob,
            MigrationStatus,
            PhotoAlbum,
            PhotoRecord,
            PhotoStatus,
            RecoveryJob,
            RecoveryStatus,
            TimestampMixin,
        )

        assert Base is not None
        assert TimestampMixin is not None
        assert MigrationJob is not None
        assert PhotoRecord is not None
        assert RecoveryJob is not None
        assert Album is not None
        assert PhotoAlbum is not None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_models_base.py::TestModelsPackage -v`
Expected: FAIL

**Step 3: Write the implementation**

Replace `uhaul/core/models/__init__.py`:

```python
"""Database models for U-Haul.

Re-exports all models for convenient imports:
    from uhaul.core.models import MigrationJob, PhotoRecord
"""

from uhaul.core.models.base import (
    Base,
    MigrationStatus,
    PhotoStatus,
    RecoveryStatus,
    TimestampMixin,
)
from uhaul.core.models.metadata import Album, PhotoAlbum
from uhaul.core.models.migration import MigrationJob, PhotoRecord
from uhaul.core.models.recovery import RecoveryJob

__all__ = [
    "Base",
    "TimestampMixin",
    "MigrationStatus",
    "PhotoStatus",
    "RecoveryStatus",
    "MigrationJob",
    "PhotoRecord",
    "RecoveryJob",
    "Album",
    "PhotoAlbum",
]
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/core/test_models_base.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add uhaul/core/models/__init__.py tests/core/test_models_base.py
git commit -m "feat(core): export all models from package init"
```

---

## Task 7: Database Connection Management

**Files:**
- Create: `uhaul/core/database.py`
- Create: `tests/core/test_database.py`

**Step 1: Write the failing test**

Create `tests/core/test_database.py`:

```python
"""Tests for database connection management."""

import pytest
from sqlalchemy.orm import Session


class TestGetEngine:
    """Test get_engine function."""

    def test_returns_engine(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """get_engine returns SQLAlchemy engine."""
        import yaml

        from uhaul.core import database as db_module

        # Reset cached engine
        db_module._engine = None

        config_data = {
            "google_photos": {
                "credentials_file": "creds.json",
                "token_file": "token.json",
                "scopes": ["scope"],
            },
            "aws_s3": {"bucket_name": "bucket", "region": "us-east-1"},
            "migration": {"min_file_size_mb": 10, "batch_size": 50, "temp_dir": "temp"},
            "prefect": {"schedule_cron": "0 2 * * 0", "work_pool": "pool"},
            "database": {"url": "sqlite:///:memory:"},
            "web": {"host": "localhost", "port": 5000},
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))
        monkeypatch.setenv("UHAUL_CONFIG_PATH", str(config_file))

        # Reset settings cache too
        from uhaul.core import config as config_module

        config_module._settings = None

        from uhaul.core.database import get_engine

        engine = get_engine()

        assert engine is not None
        assert "sqlite" in str(engine.url)

    def test_returns_singleton(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """get_engine returns same instance on multiple calls."""
        import yaml

        from uhaul.core import database as db_module

        db_module._engine = None

        config_data = {
            "google_photos": {
                "credentials_file": "creds.json",
                "token_file": "token.json",
                "scopes": ["scope"],
            },
            "aws_s3": {"bucket_name": "bucket", "region": "us-east-1"},
            "migration": {"min_file_size_mb": 10, "batch_size": 50, "temp_dir": "temp"},
            "prefect": {"schedule_cron": "0 2 * * 0", "work_pool": "pool"},
            "database": {"url": "sqlite:///:memory:"},
            "web": {"host": "localhost", "port": 5000},
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))
        monkeypatch.setenv("UHAUL_CONFIG_PATH", str(config_file))

        from uhaul.core import config as config_module

        config_module._settings = None

        from uhaul.core.database import get_engine

        engine1 = get_engine()
        engine2 = get_engine()

        assert engine1 is engine2


class TestGetSession:
    """Test get_session function."""

    def test_returns_session(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """get_session returns SQLAlchemy session."""
        import yaml

        from uhaul.core import config as config_module
        from uhaul.core import database as db_module

        db_module._engine = None
        config_module._settings = None

        config_data = {
            "google_photos": {
                "credentials_file": "creds.json",
                "token_file": "token.json",
                "scopes": ["scope"],
            },
            "aws_s3": {"bucket_name": "bucket", "region": "us-east-1"},
            "migration": {"min_file_size_mb": 10, "batch_size": 50, "temp_dir": "temp"},
            "prefect": {"schedule_cron": "0 2 * * 0", "work_pool": "pool"},
            "database": {"url": "sqlite:///:memory:"},
            "web": {"host": "localhost", "port": 5000},
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))
        monkeypatch.setenv("UHAUL_CONFIG_PATH", str(config_file))

        from uhaul.core.database import get_session

        session = get_session()

        assert session is not None
        assert isinstance(session, Session)
        session.close()


class TestSessionScope:
    """Test session_scope context manager."""

    def test_commits_on_success(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """session_scope commits transaction on success."""
        import yaml

        from uhaul.core import config as config_module
        from uhaul.core import database as db_module
        from uhaul.core.models import Base, MigrationJob, MigrationStatus

        db_module._engine = None
        config_module._settings = None

        config_data = {
            "google_photos": {
                "credentials_file": "creds.json",
                "token_file": "token.json",
                "scopes": ["scope"],
            },
            "aws_s3": {"bucket_name": "bucket", "region": "us-east-1"},
            "migration": {"min_file_size_mb": 10, "batch_size": 50, "temp_dir": "temp"},
            "prefect": {"schedule_cron": "0 2 * * 0", "work_pool": "pool"},
            "database": {"url": "sqlite:///:memory:"},
            "web": {"host": "localhost", "port": 5000},
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))
        monkeypatch.setenv("UHAUL_CONFIG_PATH", str(config_file))

        from uhaul.core.database import get_engine, session_scope

        engine = get_engine()
        Base.metadata.create_all(engine)

        with session_scope() as session:
            job = MigrationJob(
                status=MigrationStatus.PENDING,
                total_files=5,
                total_size_bytes=1024,
            )
            session.add(job)

        # Verify committed by querying in new session
        with session_scope() as session:
            jobs = session.query(MigrationJob).all()
            assert len(jobs) == 1
            assert jobs[0].total_files == 5

    def test_rollback_on_exception(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """session_scope rolls back transaction on exception."""
        import yaml

        from uhaul.core import config as config_module
        from uhaul.core import database as db_module
        from uhaul.core.models import Base, MigrationJob, MigrationStatus

        db_module._engine = None
        config_module._settings = None

        config_data = {
            "google_photos": {
                "credentials_file": "creds.json",
                "token_file": "token.json",
                "scopes": ["scope"],
            },
            "aws_s3": {"bucket_name": "bucket", "region": "us-east-1"},
            "migration": {"min_file_size_mb": 10, "batch_size": 50, "temp_dir": "temp"},
            "prefect": {"schedule_cron": "0 2 * * 0", "work_pool": "pool"},
            "database": {"url": "sqlite:///:memory:"},
            "web": {"host": "localhost", "port": 5000},
        }
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml.dump(config_data))
        monkeypatch.setenv("UHAUL_CONFIG_PATH", str(config_file))

        from uhaul.core.database import get_engine, session_scope

        engine = get_engine()
        Base.metadata.create_all(engine)

        with pytest.raises(ValueError):
            with session_scope() as session:
                job = MigrationJob(
                    status=MigrationStatus.PENDING,
                    total_files=10,
                    total_size_bytes=2048,
                )
                session.add(job)
                raise ValueError("Simulated error")

        # Verify rolled back
        with session_scope() as session:
            jobs = session.query(MigrationJob).all()
            assert len(jobs) == 0
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_database.py -v`
Expected: FAIL

**Step 3: Write the implementation**

Create `uhaul/core/database.py`:

```python
"""Database connection management for U-Haul."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from uhaul.core.config import get_settings

# Module-level cache for singleton engine
_engine: Engine | None = None


def get_engine() -> Engine:
    """Get or create SQLAlchemy engine (singleton).

    Returns:
        SQLAlchemy Engine instance.
    """
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            settings.database.url,
            echo=settings.web.debug,
        )
    return _engine


# Session factory
_SessionLocal = sessionmaker(autocommit=False, autoflush=False)


def get_session() -> Session:
    """Get a new database session.

    Returns:
        SQLAlchemy Session instance.
    """
    engine = get_engine()
    _SessionLocal.configure(bind=engine)
    return _SessionLocal()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Provide a transactional scope around operations.

    Commits on success, rolls back on exception, always closes session.

    Yields:
        SQLAlchemy Session instance.

    Example:
        with session_scope() as session:
            job = MigrationJob(...)
            session.add(job)
        # Automatically committed
    """
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/core/test_database.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add uhaul/core/database.py tests/core/test_database.py
git commit -m "feat(core): add database connection management with session scope"
```

---

## Task 8: Alembic Setup

**Files:**
- Create: `alembic.ini`
- Create: `alembic/env.py`
- Create: `alembic/script.py.mako`
- Create: `alembic/versions/.gitkeep`

**Step 1: Initialize Alembic**

Run: `cd /Users/tingfangdu/Code/projects/uhaul && alembic init alembic`
Expected: Creates alembic/ directory and alembic.ini

**Step 2: Configure alembic.ini**

Edit `alembic.ini` - update sqlalchemy.url line:

```ini
# Remove or comment out the default sqlalchemy.url line
# sqlalchemy.url = driver://user:pass@localhost/dbname
```

**Step 3: Configure env.py**

Replace `alembic/env.py`:

```python
"""Alembic migration environment configuration."""

from logging.config import fileConfig

from sqlalchemy import pool

from alembic import context

# Import our models and config
from uhaul.core.config import get_settings
from uhaul.core.database import get_engine
from uhaul.core.models import Base

# this is the Alembic Config object
config = context.config

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Model metadata for autogenerate support
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.
    """
    settings = get_settings()
    url = settings.database.url
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.
    """
    connectable = get_engine()

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

**Step 4: Create initial migration**

Run: `alembic revision --autogenerate -m "Initial schema with all models"`
Expected: Creates migration file in alembic/versions/

**Step 5: Test migration**

Run: `alembic upgrade head`
Expected: Creates tables in database

**Step 6: Verify tables created**

Run: `sqlite3 uhaul.db ".tables"`
Expected: Shows migration_jobs, photo_records, recovery_jobs, albums, photo_albums, alembic_version

**Step 7: Commit**

```bash
git add alembic.ini alembic/
git commit -m "feat(core): add Alembic migrations with initial schema"
```

---

## Task 9: Core Package Init

**Files:**
- Modify: `uhaul/core/__init__.py`

**Step 1: Write the failing test**

Create `tests/core/test_core_init.py`:

```python
"""Tests for core package exports."""


class TestCorePackage:
    """Test core package exports."""

    def test_exports_settings(self) -> None:
        """Core package exports get_settings."""
        from uhaul.core import get_settings

        assert callable(get_settings)

    def test_exports_database(self) -> None:
        """Core package exports database functions."""
        from uhaul.core import get_engine, get_session, session_scope

        assert callable(get_engine)
        assert callable(get_session)
        assert callable(session_scope)

    def test_exports_models(self) -> None:
        """Core package exports models."""
        from uhaul.core import (
            Album,
            Base,
            MigrationJob,
            MigrationStatus,
            PhotoRecord,
            PhotoStatus,
            RecoveryJob,
            RecoveryStatus,
        )

        assert Base is not None
        assert MigrationJob is not None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_core_init.py -v`
Expected: FAIL

**Step 3: Write the implementation**

Replace `uhaul/core/__init__.py`:

```python
"""Core infrastructure for U-Haul.

Provides configuration, database, and model access.

Example:
    from uhaul.core import get_settings, session_scope, MigrationJob

    settings = get_settings()
    with session_scope() as session:
        job = MigrationJob(...)
        session.add(job)
"""

from uhaul.core.config import Settings, get_settings
from uhaul.core.database import get_engine, get_session, session_scope
from uhaul.core.models import (
    Album,
    Base,
    MigrationJob,
    MigrationStatus,
    PhotoAlbum,
    PhotoRecord,
    PhotoStatus,
    RecoveryJob,
    RecoveryStatus,
    TimestampMixin,
)

__all__ = [
    # Config
    "Settings",
    "get_settings",
    # Database
    "get_engine",
    "get_session",
    "session_scope",
    # Models
    "Base",
    "TimestampMixin",
    "MigrationStatus",
    "PhotoStatus",
    "RecoveryStatus",
    "MigrationJob",
    "PhotoRecord",
    "RecoveryJob",
    "Album",
    "PhotoAlbum",
]
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/core/test_core_init.py -v`
Expected: All tests PASS

**Step 5: Run all tests**

Run: `pytest tests/core/ -v`
Expected: All tests PASS

**Step 6: Commit**

```bash
git add uhaul/core/__init__.py tests/core/test_core_init.py
git commit -m "feat(core): export all core components from package init"
```

---

## Task 10: Final Verification

**Step 1: Run full test suite**

Run: `pytest tests/ -v --tb=short`
Expected: All tests PASS

**Step 2: Run linting**

Run: `ruff check uhaul/core/ tests/core/`
Expected: No errors (or fix any that appear)

**Step 3: Run formatting**

Run: `black uhaul/core/ tests/core/`
Expected: Files formatted

**Step 4: Final commit**

```bash
git add -A
git commit -m "chore(core): format and lint core infrastructure"
```

**Step 5: Summary commit**

```bash
git log --oneline -10
```

Expected commits:
1. `feat(core): add configuration management with YAML and env override`
2. `feat(core): add database model base class, mixins, and status enums`
3. `feat(core): add MigrationJob and PhotoRecord models`
4. `feat(core): add RecoveryJob model for Glacier restore tracking`
5. `feat(core): add Album and PhotoAlbum models for metadata tracking`
6. `feat(core): export all models from package init`
7. `feat(core): add database connection management with session scope`
8. `feat(core): add Alembic migrations with initial schema`
9. `feat(core): export all core components from package init`
10. `chore(core): format and lint core infrastructure`

---

## Summary

This plan implements the Core Infrastructure module with:

- **Configuration**: Pydantic Settings loading from YAML with environment variable overrides
- **Models**: MigrationJob, PhotoRecord, RecoveryJob, Album with cost tracking and album metadata
- **Database**: SQLAlchemy 2.0 with session management and Alembic migrations

Total: 10 tasks, ~50 steps, following TDD with frequent commits.

"""Database models for U-Haul.

SQLAlchemy models for tracking migration jobs, photo records, and recovery jobs.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class MigrationStatus(str, Enum):
    """Status of a migration job."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PhotoStatus(str, Enum):
    """Status of a photo in the migration process."""

    PENDING = "pending"
    DOWNLOADING = "downloading"
    UPLOADING = "uploading"
    MIGRATED = "migrated"
    FAILED = "failed"


class RecoveryStatus(str, Enum):
    """Status of a recovery job."""

    PENDING = "pending"
    RESTORING = "restoring"
    RESTORED = "restored"
    COMPLETED = "completed"
    FAILED = "failed"


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class MigrationJob(Base):
    """Track migration batches."""

    __tablename__ = "migration_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    status: Mapped[MigrationStatus] = mapped_column(
        SQLEnum(MigrationStatus), default=MigrationStatus.PENDING, nullable=False
    )
    total_files: Mapped[int] = mapped_column(Integer, default=0)
    completed_files: Mapped[int] = mapped_column(Integer, default=0)
    total_size: Mapped[int] = mapped_column(Integer, default=0)  # bytes

    # Relationships
    photos: Mapped[list[PhotoRecord]] = relationship(
        "PhotoRecord", back_populates="migration_job"
    )


class PhotoRecord(Base):
    """Track individual photo files."""

    __tablename__ = "photo_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    migration_job_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("migration_jobs.id"), nullable=True
    )

    # Google Photos identifiers
    google_photo_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    original_size: Mapped[int] = mapped_column(Integer, nullable=False)  # bytes
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # mime type

    # URLs and storage
    google_photos_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    s3_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    s3_glacier_archive_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Status tracking
    migration_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[PhotoStatus] = mapped_column(
        SQLEnum(PhotoStatus), default=PhotoStatus.PENDING, nullable=False
    )

    # Metadata
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    migration_job: Mapped[MigrationJob | None] = relationship(
        "MigrationJob", back_populates="photos"
    )
    recovery_jobs: Mapped[list[RecoveryJob]] = relationship(
        "RecoveryJob", back_populates="photo_record"
    )


class RecoveryJob(Base):
    """Track recovery requests from S3 Glacier."""

    __tablename__ = "recovery_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    photo_record_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("photo_records.id"), nullable=False
    )

    requested_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    status: Mapped[RecoveryStatus] = mapped_column(
        SQLEnum(RecoveryStatus), default=RecoveryStatus.PENDING, nullable=False
    )
    restore_tier: Mapped[str] = mapped_column(String(50), default="Bulk")  # Bulk or Standard

    # AWS restore info
    restore_request_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    restore_expiry_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Local file path after recovery
    local_file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Error info
    error_message: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Timestamps
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    photo_record: Mapped[PhotoRecord] = relationship(
        "PhotoRecord", back_populates="recovery_jobs"
    )

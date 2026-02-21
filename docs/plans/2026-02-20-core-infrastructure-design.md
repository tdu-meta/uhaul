# Core Infrastructure Design

**Date**: 2026-02-20
**Status**: Approved
**Module**: `uhaul/core/`

## Overview

This document describes the design for U-Haul's core infrastructure module, which provides configuration management, database models, and database connection handling. This module is the foundation that all other modules depend on.

## Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Config pattern | Pydantic Settings with env override | 12-factor app style, flexible deployment |
| Model organization | Modular (split by domain) | Balances maintainability with simplicity |
| Schema migrations | Alembic | Safer for data, version-controlled migrations |
| Additional features | Album metadata + cost tracking | Better organization and cost visibility |

## File Structure

```
uhaul/core/
├── __init__.py
├── config.py           # Pydantic settings, YAML + env loading
├── database.py         # Engine, session factory, utilities
└── models/
    ├── __init__.py     # Re-exports all models
    ├── base.py         # Base class, TimestampMixin
    ├── migration.py    # MigrationJob, PhotoRecord
    ├── recovery.py     # RecoveryJob
    └── metadata.py     # Album, PhotoAlbum

alembic/
├── alembic.ini         # Alembic configuration
├── env.py              # Migration environment
└── versions/           # Migration scripts
```

## Configuration Management

### Settings Classes

```python
class GooglePhotosSettings(BaseModel):
    credentials_file: Path
    token_file: Path
    scopes: list[str]

class AWSS3Settings(BaseModel):
    bucket_name: str
    region: str
    storage_class: str = "DEEP_ARCHIVE"

class MigrationSettings(BaseModel):
    min_file_size_mb: int = 10
    batch_size: int = 50
    delete_after_migration: bool = False
    temp_dir: Path

class PrefectSettings(BaseModel):
    schedule_cron: str
    work_pool: str

class DatabaseSettings(BaseModel):
    url: str

class WebSettings(BaseModel):
    host: str
    port: int
    debug: bool = False

class Settings(BaseSettings):
    google_photos: GooglePhotosSettings
    aws_s3: AWSS3Settings
    migration: MigrationSettings
    prefect: PrefectSettings
    database: DatabaseSettings
    web: WebSettings
```

### Environment Override

Environment variables override YAML config using nested delimiter:

- Prefix: `UHAUL_`
- Delimiter: `__`

Examples:
- `UHAUL_AWS_S3__BUCKET_NAME=my-bucket` → `aws_s3.bucket_name`
- `UHAUL_DATABASE__URL=postgresql://...` → `database.url`

### Usage

```python
from uhaul.core.config import get_settings

settings = get_settings()  # Cached singleton
print(settings.aws_s3.bucket_name)
```

## Database Models

### Enums

```python
class MigrationStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"

class PhotoStatus(str, Enum):
    PENDING = "pending"
    MIGRATED = "migrated"
    FAILED = "failed"
    DELETED = "deleted"

class RecoveryStatus(str, Enum):
    PENDING = "pending"
    RESTORING = "restoring"
    AVAILABLE = "available"
    DOWNLOADED = "downloaded"
    FAILED = "failed"
```

### Base & Mixins

```python
class Base(DeclarativeBase):
    pass

class TimestampMixin:
    created_at: Mapped[datetime]   # Auto-set on create
    updated_at: Mapped[datetime]   # Auto-set on update
```

### MigrationJob

Tracks batch migration operations.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | Integer | No | Primary key |
| status | MigrationStatus | No | Job status |
| total_files | Integer | No | Files in batch |
| total_size_bytes | BigInteger | No | Total size |
| migrated_files | Integer | No | Success count (default 0) |
| estimated_cost_usd | Decimal(10,6) | Yes | Estimated cost |
| actual_cost_usd | Decimal(10,6) | Yes | Actual cost |
| error_message | Text | Yes | Error details |
| created_at | DateTime | No | Auto timestamp |
| updated_at | DateTime | No | Auto timestamp |

### PhotoRecord

Tracks individual migrated files.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | Integer | No | Primary key |
| migration_job_id | FK(MigrationJob) | No | Parent job |
| google_photo_id | String(255) | No | Google Photos ID |
| filename | String(500) | No | Original filename |
| mime_type | String(100) | No | MIME type |
| original_size_bytes | BigInteger | No | File size |
| s3_key | String(1000) | Yes | S3 object key |
| s3_version_id | String(255) | Yes | S3 version ID |
| file_hash | String(64) | Yes | SHA-256 hash |
| status | PhotoStatus | No | Record status |
| metadata_json | JSON | Yes | EXIF, dimensions, etc. |
| storage_cost_usd | Decimal(10,6) | Yes | Monthly cost |
| migrated_at | DateTime | Yes | Migration timestamp |
| created_at | DateTime | No | Auto timestamp |
| updated_at | DateTime | No | Auto timestamp |

**Indexes**: `google_photo_id`, `status`, `s3_key`

### RecoveryJob

Tracks Glacier restore requests.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | Integer | No | Primary key |
| photo_record_id | FK(PhotoRecord) | No | File to recover |
| status | RecoveryStatus | No | Recovery status |
| restore_tier | String(20) | No | Bulk/Standard/Expedited |
| restore_expiry | DateTime | Yes | When copy expires |
| retrieval_cost_usd | Decimal(10,6) | Yes | Retrieval cost |
| error_message | Text | Yes | Error details |
| completed_at | DateTime | Yes | Completion timestamp |
| created_at | DateTime | No | Auto timestamp |
| updated_at | DateTime | No | Auto timestamp |

**Indexes**: `status`

### Album

Tracks Google Photos albums for metadata preservation.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | Integer | No | Primary key |
| google_album_id | String(255) | No | Google album ID (unique) |
| title | String(500) | No | Album name |
| created_at | DateTime | No | Auto timestamp |
| updated_at | DateTime | No | Auto timestamp |

### PhotoAlbum

Many-to-many association between photos and albums.

| Column | Type | Description |
|--------|------|-------------|
| photo_record_id | FK(PhotoRecord) | Composite PK |
| album_id | FK(Album) | Composite PK |

## Database Setup

### Connection Management

```python
def get_engine():
    """Get or create SQLAlchemy engine (singleton)."""
    ...

def get_session() -> Session:
    """Get a new database session."""
    ...

@contextmanager
def session_scope():
    """Transactional scope with auto commit/rollback."""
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

### Alembic Configuration

- `alembic.ini`: Points to app config for database URL
- `alembic/env.py`: Imports all models for autogenerate support
- Migrations stored in `alembic/versions/`

### Usage

```bash
# Create migration after model changes
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

## Dependencies

From `pyproject.toml`:
- `pydantic>=2.5.3`
- `pydantic-settings>=2.1.0`
- `pyyaml>=6.0.1`
- `python-dotenv>=1.0.0`
- `sqlalchemy>=2.0.25`
- `alembic>=1.13.1`

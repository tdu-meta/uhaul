# U-Haul Implementation Plan

## Project Overview

Build a personal photo cold storage migration tool that transfers large photos/videos from Google Photos to AWS S3 Glacier Deep Archive, with automated workflows and recovery capabilities.

## Tech Stack

- **Backend**: Python 3.9+
- **Google Photos**: Google Photos Library API
- **Cloud Storage**: AWS S3 Glacier Deep Archive
- **Workflow Engine**: Prefect 2.x
- **Web Framework**: Flask + React (or Flask with Jinja2 templates for simplicity)
- **Database**: SQLite (for metadata tracking)
- **CLI**: Click

## Phase 1: Core Infrastructure (Week 1)

### 1.1 Project Setup
- [x] Initialize project structure
- [x] Create requirements.txt with dependencies
- [x] Create config.yaml for settings
- [x] Create .env.example for secrets
- [ ] Set up Python package structure with __init__.py files
- [ ] Create .gitignore
- [ ] Set up logging configuration

### 1.2 Configuration Management
Create `uhaul/core/config.py`:
- Load config.yaml using PyYAML
- Load .env using python-dotenv
- Pydantic models for type-safe configuration
- Validation of required settings

### 1.3 Database Models
Create `uhaul/core/models.py`:
- **MigrationJob**: Track migration batches
  - id, created_at, status, total_files, total_size
- **PhotoRecord**: Track individual files
  - id, google_photo_id, filename, original_size, file_type
  - google_photos_url, s3_key, s3_glacier_archive_id
  - migration_date, status (pending/migrated/failed)
  - metadata_json (EXIF, date taken, etc.)
- **RecoveryJob**: Track recovery requests
  - id, photo_record_id, requested_at, status, restore_tier

Create SQLAlchemy setup in `uhaul/core/database.py`:
- Database connection management
- Session factory
- Migration utilities (Alembic)

## Phase 2: Google Photos Integration (Week 2)

### 2.1 Authentication Module
Create `uhaul/google_photos/auth.py`:
- OAuth2 flow using google-auth-oauthlib
- Token storage and refresh
- Scopes required:
  - `photoslibrary.readonly` - Read photos
  - `photoslibrary.appendonly` - Upload photos (for recovery)

Implementation:
```python
class GooglePhotosAuth:
    def authenticate(self) -> Credentials
    def refresh_token(self) -> Credentials
    def get_credentials(self) -> Credentials
```

### 2.2 Photos Client
Create `uhaul/google_photos/client.py`:
- List all media items with pagination
- Filter by media type (photo/video)
- Filter by size (only large files)
- Get media item metadata
- Download media item binary
- Upload media item (for recovery)

Implementation:
```python
class GooglePhotosClient:
    def __init__(self, credentials: Credentials)

    def list_media_items(
        self,
        page_size: int = 100,
        min_size_mb: Optional[int] = None
    ) -> Iterator[MediaItem]

    def get_media_item(self, media_item_id: str) -> MediaItem

    def download_media(
        self,
        media_item: MediaItem,
        output_path: Path
    ) -> Path

    def upload_media(
        self,
        file_path: Path,
        description: Optional[str] = None
    ) -> str  # Returns media item ID
```

### 2.3 Data Models
Create `uhaul/google_photos/models.py`:
```python
@dataclass
class MediaItem:
    id: str
    filename: str
    mime_type: str
    creation_time: datetime
    width: int
    height: int
    base_url: str  # Download URL
    size_bytes: int
    metadata: dict  # EXIF, location, etc.
```

## Phase 3: AWS S3 Integration (Week 2-3)

### 3.1 S3 Client
Create `uhaul/aws_s3/client.py`:
- Upload to S3 Glacier Deep Archive
- List objects in bucket
- Initiate restore request
- Download from S3
- Get object metadata

Implementation:
```python
class S3GlacierClient:
    def __init__(self, bucket_name: str, region: str)

    def upload_file(
        self,
        file_path: Path,
        s3_key: str,
        metadata: dict
    ) -> str  # Returns S3 object version ID

    def initiate_restore(
        self,
        s3_key: str,
        days: int = 7,
        tier: str = "Bulk"  # Bulk (48h) or Standard (12h)
    ) -> str  # Returns restore request ID

    def check_restore_status(self, s3_key: str) -> RestoreStatus

    def download_file(
        self,
        s3_key: str,
        output_path: Path
    ) -> Path

    def list_objects(
        self,
        prefix: Optional[str] = None
    ) -> Iterator[S3Object]
```

### 3.2 Storage Class and Cost Optimization
- Use `DEEP_ARCHIVE` storage class by default
- Calculate cost estimates before migration
- Metadata stored in S3 object tags:
  - Original filename
  - Google Photos ID
  - Migration date
  - File hash (for verification)

### 3.3 Data Models
Create `uhaul/aws_s3/models.py`:
```python
@dataclass
class S3Object:
    key: str
    size_bytes: int
    storage_class: str
    last_modified: datetime
    metadata: dict

@dataclass
class RestoreStatus:
    in_progress: bool
    expiry_date: Optional[datetime]
    is_available: bool
```

## Phase 4: Core Migration Logic (Week 3)

### 4.1 Migration Service
Create `uhaul/core/migration.py`:
```python
class MigrationService:
    def __init__(
        self,
        google_client: GooglePhotosClient,
        s3_client: S3GlacierClient,
        db_session: Session
    )

    def create_migration_job(
        self,
        media_item_ids: List[str]
    ) -> MigrationJob

    def execute_migration(
        self,
        job_id: int,
        delete_after: bool = False
    ) -> MigrationResult

    def migrate_single_item(
        self,
        media_item: MediaItem
    ) -> PhotoRecord

    # Steps:
    # 1. Download from Google Photos to temp directory
    # 2. Verify file integrity
    # 3. Upload to S3 Glacier Deep Archive
    # 4. Store metadata in database
    # 5. (Optional) Delete from Google Photos
    # 6. Clean up temp files
```

### 4.2 Recovery Service
Create `uhaul/core/recovery.py`:
```python
class RecoveryService:
    def __init__(
        self,
        s3_client: S3GlacierClient,
        google_client: GooglePhotosClient,
        db_session: Session
    )

    def initiate_recovery(
        self,
        photo_record_ids: List[int],
        restore_tier: str = "Bulk"
    ) -> RecoveryJob

    def check_recovery_status(
        self,
        job_id: int
    ) -> RecoveryStatus

    def complete_recovery(
        self,
        job_id: int,
        upload_to_google: bool = True
    ) -> RecoveryResult

    # Steps:
    # 1. Initiate S3 Glacier restore (12-48 hours)
    # 2. Poll for restore completion
    # 3. Download from S3 to temp directory
    # 4. (Optional) Upload to Google Photos
    # 5. Notify user of completion
```

## Phase 5: Prefect Workflows (Week 4)

### 5.1 Workflow Definitions
Create `uhaul/workflows/migration_flow.py`:
```python
from prefect import flow, task

@task(retries=3, retry_delay_seconds=60)
def download_from_google_photos(media_item_id: str) -> Path:
    """Download single media item"""
    pass

@task(retries=3, retry_delay_seconds=60)
def upload_to_s3_glacier(file_path: Path, s3_key: str) -> str:
    """Upload to S3 Glacier Deep Archive"""
    pass

@task
def update_database_record(photo_record_id: int, status: str):
    """Update migration status"""
    pass

@task
def cleanup_temp_files(file_path: Path):
    """Delete temporary files"""
    pass

@flow(name="migrate-photos")
def migrate_photos_flow(media_item_ids: List[str]):
    """Main migration workflow"""
    for media_item_id in media_item_ids:
        # Download
        file_path = download_from_google_photos(media_item_id)

        # Upload
        s3_key = upload_to_s3_glacier(file_path, ...)

        # Update DB
        update_database_record(...)

        # Cleanup
        cleanup_temp_files(file_path)
```

Create `uhaul/workflows/recovery_flow.py`:
```python
@flow(name="recover-photos")
def recover_photos_flow(photo_record_ids: List[int]):
    """Recovery workflow with restore waiting"""
    # Initiate restores
    # Wait for completion (can take 12-48 hours)
    # Download and upload
    pass
```

### 5.2 Scheduled Workflows
Create `uhaul/workflows/scheduler.py`:
```python
from prefect.deployments import Deployment
from prefect.server.schemas.schedules import CronSchedule

# Auto-migrate large files every Sunday at 2 AM
deployment = Deployment.build_from_flow(
    flow=migrate_photos_flow,
    name="weekly-auto-migration",
    schedule=CronSchedule(cron="0 2 * * 0"),
    work_pool_name="uhaul-pool"
)
```

## Phase 6: Web Interface (Week 5)

### 6.1 Backend API (Flask)
Create `uhaul/web/app.py`:
```python
from flask import Flask, jsonify, request

app = Flask(__name__)

# Routes:
# GET /api/photos - List Google Photos with size info
# POST /api/migration/create - Create migration job
# GET /api/migration/jobs - List migration jobs
# GET /api/migration/jobs/<id> - Get job status
# POST /api/migration/jobs/<id>/start - Start migration

# GET /api/archive - List archived photos in S3
# POST /api/recovery/create - Create recovery job
# GET /api/recovery/jobs/<id> - Get recovery status

# GET /api/stats - Storage stats and cost estimates
```

### 6.2 Frontend (Simple HTML + JavaScript)
Create `uhaul/web/templates/index.html`:
- Photo browser with thumbnails
- File size indicators
- Selection interface (checkboxes)
- "Migrate Selected" button
- Job status dashboard
- Cost calculator

Or use React for richer UI:
- `uhaul/web/frontend/` with React app
- Components: PhotoGrid, MigrationDashboard, RecoveryPanel

## Phase 7: CLI Interface (Week 5)

Create `uhaul/cli/main.py`:
```python
import click

@click.group()
def cli():
    """U-Haul: Google Photos to S3 Glacier migration tool"""
    pass

@cli.command()
def auth():
    """Authenticate with Google Photos"""
    pass

@cli.command()
@click.option('--min-size', default=10, help='Minimum file size in MB')
def list(min_size):
    """List photos eligible for migration"""
    pass

@cli.command()
@click.argument('photo_ids', nargs=-1)
def migrate(photo_ids):
    """Migrate selected photos to S3"""
    pass

@cli.command()
def status():
    """Show migration job status"""
    pass

@cli.command()
@click.argument('photo_ids', nargs=-1)
def recover(photo_ids):
    """Recover photos from S3 to Google Photos"""
    pass

@cli.command()
def stats():
    """Show storage statistics and cost estimates"""
    pass
```

## Phase 8: Testing & Documentation (Week 6)

### 8.1 Unit Tests
- Test Google Photos client with mocked API
- Test S3 client with mocked boto3
- Test migration and recovery logic
- Test database models

### 8.2 Integration Tests
- End-to-end migration test with test account
- Prefect workflow testing

### 8.3 Documentation
- Setup guide with screenshots
- Google Cloud Project setup
- AWS S3 bucket setup
- Configuration guide
- Usage examples
- Troubleshooting guide

## Security Considerations

1. **Credentials Storage**
   - Never commit credentials to git
   - Use environment variables or secure credential storage
   - Google Photos tokens encrypted at rest
   - AWS credentials via IAM roles when possible

2. **Data Privacy**
   - Local temp files deleted after migration
   - S3 bucket with private ACL
   - Encryption at rest (S3 default)
   - Encryption in transit (HTTPS)

3. **Access Control**
   - Google Photos readonly scope by default
   - S3 bucket policy with least privilege
   - Web interface authentication (optional)

## Cost Estimation

### Storage Costs (100GB)
- **S3 Glacier Deep Archive**: $0.00099/GB/month = $0.099/month
- **S3 PUT requests**: $0.05 per 1,000 requests
  - For 1,000 photos: $0.05
- **Total monthly**: ~$0.10/month

### Recovery Costs
- **Restore request**: $0.02/GB (Bulk tier)
- **Data retrieval**: $0.02/GB
- **Total for 10GB restore**: ~$0.40

### Savings vs Google Photos
- Google One 100GB: $1.99/month
- U-Haul solution: $0.10/month
- **Annual savings**: ~$22.68/year

## Deployment Options

### Local Development
```bash
python -m uhaul.web.app
prefect server start
```

### Production Options
1. **Self-hosted**
   - Run on home server or Raspberry Pi
   - Prefect Cloud for orchestration

2. **Cloud Deployment**
   - AWS EC2 (t3.micro) for web interface
   - AWS Lambda for Prefect tasks
   - Estimated cost: $5-10/month

## Future Enhancements

1. **Multi-cloud support**
   - Azure Cool/Archive tier
   - Google Cloud Archive storage

2. **Smart selection**
   - ML-based duplicate detection
   - Quality-based archival suggestions

3. **Compression**
   - Lossy compression for old photos
   - Video transcoding to reduce size

4. **Mobile app**
   - iOS/Android app for on-the-go recovery

5. **Family sharing**
   - Multi-user support
   - Shared archival decisions

## Development Timeline

- **Week 1**: Core infrastructure, config, database
- **Week 2**: Google Photos integration
- **Week 3**: AWS S3 integration, migration logic
- **Week 4**: Prefect workflows
- **Week 5**: Web and CLI interfaces
- **Week 6**: Testing, documentation, polish

**Total estimated time**: 6 weeks for full implementation

## Getting Started - First Steps

1. Create Google Cloud Project
2. Enable Google Photos Library API
3. Create OAuth 2.0 credentials
4. Create AWS S3 bucket with Deep Archive lifecycle
5. Install dependencies: `pip install -r requirements.txt`
6. Run authentication: `python -m uhaul.cli auth`
7. Test listing photos: `python -m uhaul.cli list`

## Success Metrics

- Successfully migrate 100GB of photos
- Reduce monthly storage cost by >90%
- Migration workflow completes without manual intervention
- Recovery workflow completes within 48 hours
- Zero data loss (verify checksums)

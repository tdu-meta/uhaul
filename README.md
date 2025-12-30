# U-Haul: Google Photos to AWS S3 Glacier Migration Tool

A personal photo cold storage solution that automatically migrates photos and videos from Google Photos to AWS S3 Glacier Deep Archive.

## Features

- **Smart Selection**: Web interface to browse and select large photos/videos for migration
- **Google Photos Integration**: Connect and download from your Google Photos library
- **AWS S3 Glacier Deep Archive**: Ultra-low cost cold storage ($0.99/TB/month)
- **Automated Workflows**: Use Prefect for scheduled and recurring migrations
- **Recovery Option**: Restore files from S3 back to Google Photos when needed

## Cost Savings

- Google Storage (100GB): ~$1.99/month
- AWS S3 Glacier Deep Archive (100GB): ~$0.10/month
- **Savings**: ~95% reduction in storage costs

## Architecture

```
┌─────────────────┐
│  Web Interface  │
│   (Flask/React) │
└────────┬────────┘
         │
    ┌────▼─────┐
    │  Prefect │
    │ Workflows│
    └────┬─────┘
         │
    ┌────▼──────────────────┐
    │                       │
┌───▼────────┐    ┌────────▼─────┐
│Google Photos│    │   AWS S3     │
│    API      │    │Glacier Deep  │
│             │    │   Archive    │
└─────────────┘    └──────────────┘
```

## Quick Start

### Prerequisites

- Python 3.9+
- Google Cloud Project with Photos API enabled
- AWS Account with S3 access

### Installation

```bash
pip install -r requirements.txt
```

### Configuration

1. Set up Google Photos API credentials
2. Configure AWS credentials
3. Update `config.yaml` with your settings

### Run

```bash
# Start the web interface
python -m uhaul.web.app

# Run manual migration
python -m uhaul.cli migrate

# Start Prefect server and schedule workflows
prefect server start
python -m uhaul.workflows.schedule
```

## Project Structure

```
uhaul/
├── core/           # Core business logic
├── google_photos/  # Google Photos API integration
├── aws_s3/         # AWS S3 Glacier integration
├── workflows/      # Prefect workflow definitions
├── web/            # Web interface
└── cli/            # Command-line interface
```

## Workflow

### Migration (Google Photos → S3)
1. User selects photos/videos via web UI
2. Prefect workflow triggered
3. Download from Google Photos
4. Upload to S3 Glacier Deep Archive
5. Store metadata for recovery
6. (Optional) Delete from Google Photos

### Recovery (S3 → Google Photos)
1. User selects file from S3 inventory
2. Initiate S3 Glacier restore (12-48 hours)
3. Download from S3
4. Upload back to Google Photos

## License

MIT

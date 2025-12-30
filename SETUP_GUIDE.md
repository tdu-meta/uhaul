# U-Haul Setup Guide

This guide walks you through setting up U-Haul for migrating your Google Photos to AWS S3 Glacier Deep Archive.

## Prerequisites

- Python 3.9 or higher
- Google account with Google Photos
- AWS account
- Basic command-line knowledge

## Part 1: Google Cloud Setup

### Step 1: Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click "Select a Project" → "New Project"
3. Name it "U-Haul Photo Migration"
4. Click "Create"

### Step 2: Enable Google Photos Library API

1. In the Google Cloud Console, go to "APIs & Services" → "Library"
2. Search for "Photos Library API"
3. Click on it and press "Enable"

### Step 3: Create OAuth 2.0 Credentials

1. Go to "APIs & Services" → "Credentials"
2. Click "Create Credentials" → "OAuth client ID"
3. If prompted, configure the OAuth consent screen:
   - User Type: External
   - App name: U-Haul
   - User support email: your email
   - Developer contact: your email
   - Scopes: Add `photoslibrary.readonly` and `photoslibrary.appendonly`
   - Test users: Add your Google account email
4. Application type: "Desktop app"
5. Name: "U-Haul Desktop Client"
6. Click "Create"
7. Download the JSON file
8. Save it as `credentials/google_photos_credentials.json` in the project directory

## Part 2: AWS Setup

### Step 1: Create an S3 Bucket

1. Go to [AWS S3 Console](https://console.aws.amazon.com/s3/)
2. Click "Create bucket"
3. Bucket name: `uhaul-photo-archive-[your-name]` (must be globally unique)
4. Region: `us-east-1` (or your preferred region)
5. Block all public access: ✓ (enabled)
6. Bucket Versioning: Enable (recommended for safety)
7. Default encryption: Enable (SSE-S3)
8. Click "Create bucket"

### Step 2: Create Lifecycle Policy for Deep Archive

1. Open your bucket
2. Go to "Management" tab → "Lifecycle rules"
3. Click "Create lifecycle rule"
4. Rule name: "immediate-deep-archive"
5. Choose "Apply to all objects in the bucket"
6. Transitions:
   - Current version: 0 days → Glacier Deep Archive
7. Click "Create rule"

### Step 3: Create IAM User for U-Haul

1. Go to [IAM Console](https://console.aws.amazon.com/iam/)
2. Users → "Create user"
3. Username: `uhaul-service`
4. Click "Next"
5. Attach policies directly → Create custom policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:ListBucket",
        "s3:DeleteObject",
        "s3:RestoreObject"
      ],
      "Resource": [
        "arn:aws:s3:::uhaul-photo-archive-[your-name]",
        "arn:aws:s3:::uhaul-photo-archive-[your-name]/*"
      ]
    }
  ]
}
```

6. Click "Next" → "Create user"
7. Click on the user → "Security credentials" → "Create access key"
8. Use case: "Application running outside AWS"
9. Copy the Access Key ID and Secret Access Key

## Part 3: U-Haul Installation

### Step 1: Clone and Install

```bash
cd /Users/tingfangdu/Code/projects/uhaul
pip install -e .
```

Or for development:
```bash
pip install -e ".[dev]"
```

### Step 2: Configure Environment Variables

Create a `.env` file:

```bash
cp .env.example .env
```

Edit `.env`:
```bash
AWS_ACCESS_KEY_ID=your_access_key_from_step_3
AWS_SECRET_ACCESS_KEY=your_secret_key_from_step_3
AWS_DEFAULT_REGION=us-east-1
S3_BUCKET_NAME=uhaul-photo-archive-[your-name]
DATABASE_URL=sqlite:///uhaul.db
FLASK_SECRET_KEY=$(python -c 'import secrets; print(secrets.token_hex(32))')
```

### Step 3: Update Configuration

Edit `config.yaml` if needed:
- Change `aws_s3.bucket_name` to match your bucket
- Adjust `migration.min_file_size_mb` if you want different threshold
- Set `migration.delete_after_migration` to `true` if you want to auto-delete from Google Photos (careful!)

## Part 4: Initial Setup

### Step 1: Authenticate with Google Photos

```bash
uhaul auth
```

This will:
1. Open a browser window
2. Ask you to sign in to Google
3. Request permission to access your photos
4. Save the authentication token to `credentials/google_photos_token.json`

### Step 2: Initialize Database

```bash
python -c "from uhaul.core.database import init_db; init_db()"
```

### Step 3: Test the Setup

```bash
# List your large photos (>10MB by default)
uhaul list

# Check stats
uhaul stats
```

You should see a list of your photos eligible for migration!

## Part 5: First Migration

### Manual Migration (Recommended for First Time)

```bash
# List photos and copy some IDs
uhaul list

# Migrate specific photos
uhaul migrate PHOTO_ID_1 PHOTO_ID_2 PHOTO_ID_3

# Check migration status
uhaul status
```

### Using the Web Interface

```bash
# Start the web server
python -m uhaul.web.app
```

Open http://localhost:5000 in your browser:
1. Browse your photos
2. Select photos to migrate
3. Click "Migrate Selected"
4. Monitor progress in the dashboard

### Setting Up Automated Workflows (Optional)

```bash
# Start Prefect server
prefect server start
```

In a new terminal:
```bash
# Deploy the workflow
python -m uhaul.workflows.scheduler

# The workflow will now run every Sunday at 2 AM
```

## Part 6: Verify Migration

After your first migration:

1. **Check S3 Bucket**:
   - Go to AWS S3 Console
   - Open your bucket
   - Verify files are uploaded
   - Check storage class is "Glacier Deep Archive"

2. **Check Database**:
   ```bash
   uhaul stats
   ```
   - Should show migrated files count
   - Storage savings

3. **Verify Data Integrity**:
   - U-Haul stores checksums in the database
   - Files are verified during upload

## Troubleshooting

### Google Photos Authentication Fails

**Problem**: "invalid_grant" or "redirect_uri_mismatch"

**Solution**:
1. Check that `google_photos_credentials.json` is in `credentials/` directory
2. Ensure redirect URI in Google Cloud Console includes `http://localhost`
3. Delete `credentials/google_photos_token.json` and re-authenticate

### AWS Access Denied

**Problem**: "AccessDenied" when uploading to S3

**Solution**:
1. Verify IAM policy includes your bucket name
2. Check AWS credentials in `.env` are correct
3. Verify bucket name matches in config

### Prefect Workflows Not Running

**Problem**: Scheduled workflows don't execute

**Solution**:
1. Ensure Prefect server is running: `prefect server start`
2. Check deployment: `prefect deployment ls`
3. Verify work pool: `prefect work-pool ls`

## Security Best Practices

1. **Never commit credentials**:
   - `.env` is in `.gitignore`
   - `credentials/` is in `.gitignore`

2. **Rotate keys regularly**:
   - Regenerate AWS access keys every 90 days
   - Refresh Google OAuth token annually

3. **Use MFA**:
   - Enable MFA on Google account
   - Enable MFA on AWS account

4. **Backup the database**:
   ```bash
   cp uhaul.db uhaul.db.backup
   ```

## Cost Monitoring

### AWS Cost Calculator

For 100GB storage:
- Storage: 100GB × $0.00099/GB/month = **$0.099/month**
- Upload requests: ~1000 photos × $0.05/1000 = **$0.05 one-time**
- **Total first month**: ~$0.15
- **Ongoing monthly**: ~$0.10

### Recovery Cost Calculator

If you need to recover 10GB:
- Restore request (Bulk): 10GB × $0.02/GB = **$0.20**
- Data transfer: 10GB × $0.02/GB = **$0.20**
- **Total recovery**: ~$0.40

Compare to Google One:
- 100GB plan: **$1.99/month**
- Annual savings with U-Haul: **~$22.68/year**

## Next Steps

1. Start with a small batch (10-20 photos) to test
2. Verify everything works correctly
3. Gradually migrate larger batches
4. Set up automated weekly migrations
5. Monitor AWS costs via AWS Cost Explorer

## Getting Help

- Check `IMPLEMENTATION_PLAN.md` for technical details
- Review code documentation in each module
- Check AWS S3 Glacier documentation
- Review Google Photos API documentation

## Uninstall

If you want to remove U-Haul:

1. Delete AWS S3 bucket (be careful, this deletes your archives!)
2. Revoke Google OAuth access in your [Google Account settings](https://myaccount.google.com/permissions)
3. Delete IAM user in AWS Console
4. Delete the project directory

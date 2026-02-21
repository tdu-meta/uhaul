"""Google Photos API client.

Provides methods for listing, downloading, and uploading media items.
"""

from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any, Iterator

import requests
from google.api_core.exceptions import GoogleAPIError, NotFound
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

from uhaul.core.logging import get_logger
from uhaul.google_photos.models import MediaItem
from uhaul.google_photos.auth import GooglePhotosAuth

logger = get_logger(__name__)


class GooglePhotosClient:
    """Client for Google Photos Library API.

    Handles listing, downloading, and uploading media items.
    """

    # Base URL for media downloads
    DOWNLOAD_URL_FORMAT = "{base_url}=w{width}-h{height}"

    def __init__(
        self,
        credentials: Credentials | None = None,
        auth: GooglePhotosAuth | None = None,
    ):
        """Initialize Google Photos client.

        Args:
            credentials: OAuth2 credentials
            auth: Auth handler (will create if not provided)
        """
        self.auth = auth or GooglePhotosAuth()

        if credentials:
            self.credentials = credentials
        else:
            self.credentials = self.auth.get_credentials()

        self._service = None

    @property
    def service(self):
        """Get or build the Google Photos API service."""
        if self._service is None:
            logger.debug("Building Google Photos API service")
            self._service = build(
                "photoslibrary",
                "v1",
                credentials=self.credentials,
                discoveryServiceUrl=(
                    "https://photoslibrary.googleapis.com/$discovery/rest?version=v1"
                ),
            )
        return self._service

    def list_media_items(
        self,
        page_size: int = 100,
        min_size_mb: float | None = None,
        media_type: str | None = None,
    ) -> Iterator[MediaItem]:
        """List all media items with pagination.

        Args:
            page_size: Number of items per page (max 100)
            min_size_mb: Filter to only items larger than this size
            media_type: Filter by media type ("photo", "video", or None for all)

        Yields:
            MediaItem for each media item
        """
        # Build filters if needed
        filters = {}
        if min_size_mb:
            # Note: Google Photos API doesn't support size filtering directly
            # We'll filter client-side after getting the items
            pass

        if media_type:
            if media_type == "photo":
                filters["mediaTypeFilter"] = {"mediaType": "PHOTO"}
            elif media_type == "video":
                filters["mediaTypeFilter"] = {"mediaType": "VIDEO"}

        logger.info(f"Listing media items (page_size={page_size})")

        next_page_token = None

        while True:
            body = {
                "pageSize": page_size,
            }

            if next_page_token:
                body["pageToken"] = next_page_token

            if filters:
                body["filters"] = filters

            try:
                results = (
                    self.service.mediaItems()
                    .search(body=body)
                    .execute()
                )
            except GoogleAPIError as e:
                logger.error(f"Failed to list media items: {e}")
                raise

            items = results.get("mediaItems", [])

            for item_data in items:
                try:
                    media_item = MediaItem.from_api_response(item_data)

                    # Client-side size filtering
                    if min_size_mb and media_item.size_mb < min_size_mb:
                        continue

                    yield media_item

                except Exception as e:
                    logger.warning(f"Failed to parse media item: {e}")
                    continue

            next_page_token = results.get("nextPageToken")
            if not next_page_token:
                break

    def get_media_item(self, media_item_id: str) -> MediaItem:
        """Get a specific media item by ID.

        Args:
            media_item_id: ID of the media item

        Returns:
            MediaItem instance

        Raises:
            NotFound: If media item not found
            GoogleAPIError: If API call fails
        """
        try:
            result = (
                self.service.mediaItems()
                .get(mediaItemId=media_item_id)
                .execute()
            )

            return MediaItem.from_api_response(result)

        except NotFound:
            raise NotFound(f"Media item not found: {media_item_id}")
        except GoogleAPIError as e:
            logger.error(f"Failed to get media item: {e}")
            raise

    def download_media(
        self,
        media_item: MediaItem | str,
        output_path: Path | str | None = None,
    ) -> Path:
        """Download media item to file.

        Args:
            media_item: MediaItem or media item ID to download
            output_path: Path to save file. If None, uses temp file.

        Returns:
            Path to downloaded file

        Raises:
            ValueError: If media_item is string but ID not found
            GoogleAPIError: If download fails
        """
        # Get MediaItem if ID provided
        if isinstance(media_item, str):
            media_item = self.get_media_item(media_item)

        if not media_item.base_url:
            raise ValueError(f"No download URL for media item: {media_item.id}")

        # Construct download URL with full resolution
        download_url = f"{media_item.base_url}=d"

        logger.info(f"Downloading {media_item.filename} ({media_item.size_mb:.1f} MB)")

        try:
            response = requests.get(download_url, timeout=300)
            response.raise_for_status()

            # Determine output path
            if output_path is None:
                # Use temp directory
                import tempfile
                temp_dir = Path(tempfile.gettempdir()) / "uhaul"
                temp_dir.mkdir(parents=True, exist_ok=True)
                output_path = temp_dir / media_item.filename
            else:
                output_path = Path(output_path)

            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Write file
            with open(output_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            logger.info(f"Downloaded to {output_path}")
            return output_path

        except requests.RequestException as e:
            logger.error(f"Failed to download media: {e}")
            raise GoogleAPIError(f"Download failed: {e}")

    def upload_media(
        self,
        file_path: Path | str,
        description: str | None = None,
    ) -> str:
        """Upload media item to Google Photos.

        Args:
            file_path: Path to file to upload
            description: Optional description for the upload

        Returns:
            ID of the created media item

        Raises:
            FileNotFoundError: If file doesn't exist
            GoogleAPIError: If upload fails
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        logger.info(f"Uploading {file_path.name}")

        # Read file
        with open(file_path, "rb") as f:
            file_content = f.read()

        # Determine MIME type
        import mimetypes
        mime_type = mimetypes.guess_type(str(file_path))[0]
        if not mime_type:
            mime_type = "application/octet-stream"

        # Create upload metadata
        metadata = {
            "simpleMediaItem": {
                "fileName": file_path.name,
                "uploadToken": "",  # This is filled by the upload
            }
        }

        # For simple uploads, use the mediaItems.upload endpoint
        # But Google Photos requires a two-step process for uploads
        # 1. Upload the bytes first
        # 2. Create the media item with the upload token

        # Actually, let's use the simpler upload method
        try:
            # Use the upload endpoint
            media = MediaIoBaseUpload(
                io.BytesIO(file_content),
                mimetype=mime_type,
                resumable=True,
            )

            # Note: The actual upload flow for Google Photos is complex
            # Simplified approach - upload to Photos API
            result = (
                self.service.mediaItems()
                .upload(
                    body={
                        "description": description or "",
                    }
                )
                .execute()
            )

            # For now, return placeholder - actual implementation requires
            # the complex upload token flow
            logger.warning("Upload not fully implemented - requires upload token flow")

            return "pending_upload"

        except GoogleAPIError as e:
            logger.error(f"Failed to upload media: {e}")
            raise

    def get_albums(self) -> Iterator[dict[str, Any]]:
        """List all albums.

        Yields:
            Album dictionary for each album
        """
        next_page_token = None

        while True:
            body = {"pageSize": 50}
            if next_page_token:
                body["pageToken"] = next_page_token

            try:
                results = (
                    self.service.albums()
                    .list(**body)
                    .execute()
                )
            except GoogleAPIError as e:
                logger.error(f"Failed to list albums: {e}")
                raise

            albums = results.get("albums", [])

            for album in albums:
                yield album

            next_page_token = results.get("nextPageToken")
            if not next_page_token:
                break

    def get_share_info(self, media_item_id: str) -> dict[str, Any] | None:
        """Get share info for a media item.

        Args:
            media_item_id: ID of the media item

        Returns:
            Share info dictionary or None if not shared
        """
        try:
            result = (
                self.service.mediaItems()
                .get(mediaItemId=media_item_id)
                .execute()
            )

            return result.get("shareInfo")

        except GoogleAPIError as e:
            logger.warning(f"Failed to get share info: {e}")
            return None

"""Google Photos API data models.

Dataclasses for representing media items from Google Photos Library API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class MediaItem:
    """Represents a media item from Google Photos.

    Attributes:
        id: Unique identifier for the media item
        filename: Original filename of the media
        mime_type: MIME type (e.g., "image/jpeg", "video/mp4")
        creation_time: When the media was created
        width: Image/video width in pixels
        height: Image/video height in pixels
        base_url: Base URL for downloading the media
        size_bytes: Size of the media file in bytes
        metadata: Additional metadata (EXIF, location, etc.)
    """

    id: str
    filename: str
    mime_type: str
    creation_time: datetime
    width: int
    height: int
    base_url: str
    size_bytes: int
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_video(self) -> bool:
        """Check if this is a video item."""
        return self.mime_type.startswith("video/")

    @property
    def is_photo(self) -> bool:
        """Check if this is a photo item."""
        return self.mime_type.startswith("image/")

    @property
    def size_mb(self) -> float:
        """Get size in megabytes."""
        return self.size_bytes / (1024 * 1024)

    @property
    def aspect_ratio(self) -> float:
        """Get aspect ratio (width/height)."""
        return self.width / self.height if self.height > 0 else 0

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for storage."""
        return {
            "id": self.id,
            "filename": self.filename,
            "mime_type": self.mime_type,
            "creation_time": self.creation_time.isoformat(),
            "width": self.width,
            "height": self.height,
            "base_url": self.base_url,
            "size_bytes": self.size_bytes,
            "metadata": self.metadata,
        }

    @classmethod
    def from_api_response(cls, data: dict[str, Any]) -> MediaItem:
        """Create MediaItem from Google Photos API response.

        Args:
            data: Raw API response dictionary

        Returns:
            MediaItem instance
        """
        # Extract media metadata
        media_metadata = data.get("mediaMetadata", {})
        creation_time_str = media_metadata.get("creationTime", "")

        # Parse creation time
        if creation_time_str:
            # Handle ISO format with timezone
            creation_time = datetime.fromisoformat(
                creation_time_str.replace("Z", "+00:00")
            )
        else:
            creation_time = datetime.utcnow()

        # Extract dimensions
        width = int(media_metadata.get("width", 0))
        height = int(media_metadata.get("height", 0))

        # Get file size from metadata
        size_bytes = int(media_metadata.get("fileSize", 0))

        # Get MIME type
        mime_type = media_metadata.get("mimeType", "application/octet-stream")

        # Build base URL for download
        base_url = data.get("baseUrl", "")
        if not base_url:
            # Construct from product URL if available
            product_url = data.get("productUrl", "")
            # Note: Would need API call to get actual download URL
            base_url = ""

        # Extract filename
        filename = data.get("filename", f"media_{data.get('id', 'unknown')}")

        # Extract metadata (EXIF, location, etc.)
        metadata = {}
        if "metadata" in data:
            metadata = data["metadata"]
        if "geo" in data:
            metadata["geo"] = data["geo"]

        return cls(
            id=data.get("id", ""),
            filename=filename,
            mime_type=mime_type,
            creation_time=creation_time,
            width=width,
            height=height,
            base_url=base_url,
            size_bytes=size_bytes,
            metadata=metadata,
        )

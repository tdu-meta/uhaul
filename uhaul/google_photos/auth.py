"""Google Photos API authentication.

Handles OAuth2 flow for Google Photos Library API.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.api_core.exceptions import GoogleAPIError

from uhaul.core.logging import get_logger
from uhaul.core.config import get_settings

logger = get_logger(__name__)

# Default scopes for Google Photos API
DEFAULT_SCOPES = [
    "https://www.googleapis.com/auth/photoslibrary.readonly",
    "https://www.googleapis.com/auth/photoslibrary.appendonly",
]


class GooglePhotosAuth:
    """Handles authentication with Google Photos API.

    Supports OAuth2 flow with token storage and refresh.
    """

    def __init__(
        self,
        credentials_file: Path | str | None = None,
        token_file: Path | str | None = None,
        scopes: list[str] | None = None,
    ):
        """Initialize Google Photos authentication.

        Args:
            credentials_file: Path to OAuth2 client secrets JSON file
            token_file: Path to store/load OAuth2 token JSON file
            scopes: List of OAuth2 scopes to request
        """
        # Load from config if not specified
        if credentials_file is None or token_file is None:
            try:
                settings = get_settings()
                self.credentials_file = Path(settings.google_photos.credentials_file)
                self.token_file = Path(settings.google_photos.token_file)
                self.scopes = settings.google_photos.scopes
            except Exception:
                # Use defaults if settings not available
                self.credentials_file = Path("credentials/google_photos_credentials.json")
                self.token_file = Path("credentials/google_photos_token.json")
                self.scopes = DEFAULT_SCOPES
        else:
            self.credentials_file = Path(credentials_file)
            self.token_file = Path(token_file)
            self.scopes = scopes or DEFAULT_SCOPES

        logger.info(f"Google Photos auth initialized with scopes: {self.scopes}")

    def authenticate(self) -> Credentials:
        """Perform OAuth2 authentication flow.

        Opens browser for user to authorize the application.
        Saves token to file for future use.

        Returns:
            OAuth2 credentials

        Raises:
            FileNotFoundError: If credentials file not found
            GoogleAPIError: If authentication fails
        """
        if not self.credentials_file.exists():
            raise FileNotFoundError(
                f"Credentials file not found: {self.credentials_file}. "
                "Please download OAuth2 credentials from Google Cloud Console."
            )

        logger.info("Starting OAuth2 authentication flow")

        # Try to load existing token
        credentials = self._load_token()

        if credentials and credentials.valid:
            logger.info("Using existing credentials")
            return credentials

        # Need to re-authenticate
        if credentials and credentials.expired and credentials.refresh_token:
            logger.info("Refreshing expired credentials")
            try:
                credentials.refresh(Request())
                self._save_token(credentials)
                return credentials
            except Exception as e:
                logger.warning(f"Failed to refresh token: {e}. Re-authenticating...")

        # Perform full OAuth2 flow
        logger.info("Performing new OAuth2 authentication")
        flow = InstalledAppFlow.from_client_secrets_file(
            str(self.credentials_file),
            scopes=self.scopes,
        )

        # Use localhost for redirect
        credentials = flow.run_local_server(
            port=8080,
            prompt="consent",  # Force consent to get refresh token
            access_type="offline",  # Get refresh token
        )

        self._save_token(credentials)
        logger.info("Authentication successful")

        return credentials

    def get_credentials(self) -> Credentials:
        """Get current credentials, authenticating if necessary.

        Returns:
            Valid OAuth2 credentials
        """
        credentials = self._load_token()

        if credentials is None:
            return self.authenticate()

        if credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
                self._save_token(credentials)
            except Exception as e:
                logger.warning(f"Failed to refresh credentials: {e}")
                return self.authenticate()

        if not credentials.valid:
            return self.authenticate()

        return credentials

    def refresh_token(self) -> Credentials:
        """Force refresh of the current token.

        Returns:
            Refreshed OAuth2 credentials

        Raises:
            GoogleAPIError: If refresh fails
        """
        credentials = self._load_token()

        if credentials is None:
            raise GoogleAPIError("No credentials to refresh")

        if not credentials.refresh_token:
            raise GoogleAPIError("No refresh token available")

        credentials.refresh(Request())
        self._save_token(credentials)

        logger.info("Token refreshed successfully")
        return credentials

    def _load_token(self) -> Credentials | None:
        """Load credentials from token file.

        Returns:
            Credentials if file exists and valid, None otherwise
        """
        if not self.token_file.exists():
            logger.debug("No token file found")
            return None

        try:
            import json

            with open(self.token_file, "r") as f:
                token_data = json.load(f)

            credentials = Credentials.from_authorized_user_info(
                token_data,
                scopes=self.scopes,
            )

            logger.debug(f"Loaded credentials from {self.token_file}")
            return credentials

        except Exception as e:
            logger.warning(f"Failed to load token: {e}")
            return None

    def _save_token(self, credentials: Credentials) -> None:
        """Save credentials to token file.

        Args:
            credentials: Credentials to save
        """
        self.token_file.parent.mkdir(parents=True, exist_ok=True)

        import json

        token_data = credentials.to_json()

        # Parse and save as dict for cleaner formatting
        with open(self.token_file, "w") as f:
            # credentials.to_json() returns a string, need to parse
            token_dict = json.loads(token_data)
            json.dump(token_dict, f, indent=2)

        # Secure the token file
        self.token_file.chmod(0o600)
        logger.info(f"Token saved to {self.token_file}")

    def revoke_credentials(self) -> None:
        """Revoke and delete stored credentials."""
        try:
            credentials = self._load_token()
            if credentials and hasattr(credentials, "revoke"):
                credentials.revoke(Request())
        except Exception as e:
            logger.warning(f"Failed to revoke credentials: {e}")

        if self.token_file.exists():
            self.token_file.unlink()
            logger.info("Credentials revoked and deleted")

    def get_authorization_url(self) -> str:
        """Get the authorization URL for manual OAuth flow.

        Returns:
            URL to redirect user to for authorization
        """
        if not self.credentials_file.exists():
            raise FileNotFoundError(
                f"Credentials file not found: {self.credentials_file}"
            )

        flow = InstalledAppFlow.from_client_secrets_file(
            str(self.credentials_file),
            scopes=self.scopes,
        )

        # Get authorization URL without running local server
        return flow.authorization_url(
            access_type="offline",
            prompt="consent",
        )[0]

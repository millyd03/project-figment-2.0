import os
import time
from typing import Dict, Optional, List
import spotipy
from spotipy.oauth2 import SpotifyOAuth

# Load dotenv if python-dotenv is available (for local dev)
try:
    from dotenv import load_dotenv
    # Try loading from local dir or parent dir
    load_dotenv()
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
except ImportError:
    pass

# Define the scopes we need for the Figment Audio Service
SPOTIFY_SCOPES = [
    "user-read-private",
    "user-read-email",
    "user-follow-read",
    "playlist-read-private",
    "playlist-read-collaborative"
]

def get_secret(secret_id: str, default: str = "") -> str:
    """
    Attempts to retrieve a secret from Google Secret Manager.
    If Secret Manager client fails or is not enabled, falls back to environment variables.
    """
    use_sm = os.getenv("USE_SECRET_MANAGER", "false").lower() in ("true", "1", "yes")
    project_id = os.getenv("GCP_PROJECT_ID")

    if use_sm and project_id:
        try:
            from google.cloud import secret_manager
            client = secret_manager.SecretManagerServiceClient()
            name = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
            response = client.access_secret_version(request={"name": name})
            return response.payload.data.decode("UTF-8").strip()
        except Exception as e:
            # Print warning and fallback to env
            print(f"Warning: Failed to fetch secret '{secret_id}' from Secret Manager: {e}. Falling back to environment variables.")

    # Fallback to local environment variables
    return os.getenv(secret_id, default)

class SpotifyAuthManager:
    def __init__(self):
        self._cached_access_token: Optional[str] = None
        self._token_expires_at: float = 0.0

    def get_client_credentials(self) -> Dict[str, str]:
        """Fetch client credentials and refresh token from Secret Manager or environment."""
        client_id = get_secret("SPOTIFY_CLIENT_ID")
        client_secret = get_secret("SPOTIFY_CLIENT_SECRET")
        refresh_token = get_secret("SPOTIFY_REFRESH_TOKEN")
        redirect_uri = get_secret("SPOTIFY_REDIRECT_URI", "http://localhost:8000/v2/spotify/callback")
        
        return {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "redirect_uri": redirect_uri
        }

    def get_oauth_client(self, creds: Dict[str, str]) -> SpotifyOAuth:
        """Instantiate SpotifyOAuth helper."""
        return SpotifyOAuth(
            client_id=creds["client_id"],
            client_secret=creds["client_secret"],
            redirect_uri=creds["redirect_uri"],
            scope=" ".join(SPOTIFY_SCOPES)
        )

    def get_access_token(self) -> str:
        """
        Retrieves a valid access token. Checks if the cached access token is valid,
        otherwise uses the refresh token to get a new one.
        """
        now = time.time()
        # If we have a cached token and it hasn't expired yet (with a 60s buffer)
        if self._cached_access_token and self._token_expires_at > now + 60:
            return self._cached_access_token

        creds = self.get_client_credentials()
        if not creds["client_id"] or not creds["client_secret"]:
            raise ValueError("SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET must be configured.")

        # If we don't have a refresh token, we can't refresh automatically.
        if not creds["refresh_token"]:
            raise ValueError("SPOTIFY_REFRESH_TOKEN is not configured. Please authorize the service first.")

        # Refresh the token
        sp_oauth = self.get_oauth_client(creds)
        try:
            token_info = sp_oauth.refresh_access_token(creds["refresh_token"])
            if not token_info or "access_token" not in token_info:
                raise ValueError("Failed to obtain access token from refresh token.")
            
            self._cached_access_token = token_info["access_token"]
            self._token_expires_at = token_info.get("expires_at", now + token_info.get("expires_in", 3600))
            
            return self._cached_access_token
        except Exception as e:
            raise RuntimeError(f"Spotify authentication failed during token refresh: {e}")

    def get_spotify_client(self) -> spotipy.Spotify:
        """Returns a pre-authenticated Spotify client instance."""
        access_token = self.get_access_token()
        return spotipy.Spotify(auth=access_token)

    def get_authorize_url(self) -> str:
        """Generates the authorization URL for user authentication."""
        creds = self.get_client_credentials()
        if not creds["client_id"] or not creds["client_secret"]:
            raise ValueError("SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET must be configured to generate authorize URL.")
        sp_oauth = self.get_oauth_client(creds)
        return sp_oauth.get_authorize_url()

    def exchange_code_for_tokens(self, code: str) -> Dict[str, str]:
        """Exchanges an authorization code for access and refresh tokens."""
        creds = self.get_client_credentials()
        if not creds["client_id"] or not creds["client_secret"]:
            raise ValueError("SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET must be configured to exchange code.")
        sp_oauth = self.get_oauth_client(creds)
        token_info = sp_oauth.get_access_token(code, as_dict=True)
        return {
            "access_token": token_info.get("access_token", ""),
            "refresh_token": token_info.get("refresh_token", ""),
            "expires_in": token_info.get("expires_in", 0),
        }

# Global auth manager instance
auth_manager = SpotifyAuthManager()

def get_spotify_client() -> spotipy.Spotify:
    return auth_manager.get_spotify_client()

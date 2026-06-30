import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)

def test_health_check_disabled_sm():
    """
    Verifies /health behavior when Secret Manager is disabled and local env is empty.
    """
    with patch.dict("os.environ", {"USE_SECRET_MANAGER": "false", "SPOTIFY_CLIENT_ID": "", "SPOTIFY_CLIENT_SECRET": ""}):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["secret_manager"] == "disabled"
        assert data["spotify_credentials"] == "incomplete"

def test_health_check_enabled_sm():
    """
    Verifies /health behavior when Secret Manager is enabled and credentials are set.
    """
    import sys
    # Mocking standard inputs to verify correct statuses
    mock_sm_module = MagicMock()
    sys.modules["google"] = MagicMock()
    sys.modules["google.cloud"] = MagicMock()
    sys.modules["google.cloud.secret_manager"] = mock_sm_module

    with patch.dict("os.environ", {
        "USE_SECRET_MANAGER": "true",
        "GCP_PROJECT_ID": "test-project",
        "SPOTIFY_CLIENT_ID": "mock-id",
        "SPOTIFY_CLIENT_SECRET": "mock-secret",
        "SPOTIFY_REFRESH_TOKEN": "mock-refresh"
    }):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["secret_manager"] == "enabled"
        assert "fully configured" in data["spotify_credentials"]

    sys.modules.pop("google", None)
    sys.modules.pop("google.cloud", None)
    sys.modules.pop("google.cloud.secret_manager", None)

@patch("src.main.get_spotify_client")
def test_spotify_profile(mock_get_client):
    """
    Verifies the profile endpoint extracts data correctly from Spotify's current_user response.
    """
    mock_sp = MagicMock()
    mock_sp.current_user.return_value = {
        "id": "user123",
        "display_name": "Test User",
        "email": "test@example.com",
        "product": "premium",
        "country": "US",
        "images": [{"url": "https://example.com/img.jpg"}]
    }
    mock_get_client.return_value = mock_sp

    response = client.get("/v2/spotify/profile")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "user123"
    assert data["display_name"] == "Test User"
    assert data["email"] == "test@example.com"
    assert data["product"] == "premium"
    assert data["country"] == "US"
    assert data["image_url"] == "https://example.com/img.jpg"

@patch("src.main.get_spotify_client")
def test_spotify_followed_artists(mock_get_client):
    """
    Verifies the followed artists endpoint formats items correctly.
    """
    mock_sp = MagicMock()
    mock_sp.current_user_followed_artists.return_value = {
        "artists": {
            "items": [
                {
                    "id": "artist_id",
                    "name": "Good Music Maker",
                    "genres": ["jazz", "lofi"],
                    "popularity": 75,
                    "images": [{"url": "https://example.com/artist.jpg"}]
                }
            ]
        }
    }
    mock_get_client.return_value = mock_sp

    response = client.get("/v2/spotify/followed-artists")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["id"] == "artist_id"
    assert data[0]["name"] == "Good Music Maker"
    assert data[0]["genres"] == ["jazz", "lofi"]
    assert data[0]["popularity"] == 75
    assert data[0]["image_url"] == "https://example.com/artist.jpg"

@patch("src.main.get_spotify_client")
def test_spotify_playlists(mock_get_client):
    """
    Verifies the playlists endpoint formats items correctly.
    """
    mock_sp = MagicMock()
    mock_sp.current_user_playlists.return_value = {
        "items": [
            {
                "id": "playlist_id",
                "name": "My Favorite Tracks",
                "description": "Songs I listen to on repeat",
                "public": True,
                "collaborative": False,
                "owner": {"display_name": "Antigravity Agent"},
                "tracks": {"total": 42},
                "images": [{"url": "https://example.com/playlist.jpg"}]
            }
        ]
    }
    mock_get_client.return_value = mock_sp

    response = client.get("/v2/spotify/playlists")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["id"] == "playlist_id"
    assert data[0]["name"] == "My Favorite Tracks"
    assert data[0]["description"] == "Songs I listen to on repeat"
    assert data[0]["public"] is True
    assert data[0]["collaborative"] is False
    assert data[0]["owner_name"] == "Antigravity Agent"
    assert data[0]["track_count"] == 42
    assert data[0]["image_url"] == "https://example.com/playlist.jpg"

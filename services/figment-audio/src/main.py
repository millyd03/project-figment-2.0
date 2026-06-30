import os
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse

from src.auth import auth_manager, get_spotify_client
from src.spotify import get_user_profile, get_followed_artists, get_user_playlists

app = FastAPI(
    title="Project FIGMENT - Figment Audio Service",
    description="Microservice for interacting with Spotify data (user profiles, followed artists, playlists). Built as a skill for Gemini Spark.",
    version="2.0.0",
)

@app.get("/health")
def health_check():
    """
    Checks basic service health, configuration, and connectivity to GCP Secret Manager.
    """
    use_sm = os.getenv("USE_SECRET_MANAGER", "false").lower() in ("true", "1", "yes")
    project_id = os.getenv("GCP_PROJECT_ID")
    
    secret_manager_status = "disabled"
    if use_sm:
        if not project_id:
            secret_manager_status = "misconfigured (missing GCP_PROJECT_ID)"
        else:
            try:
                from google.cloud import secret_manager
                client = secret_manager.SecretManagerServiceClient()
                secret_manager_status = "enabled"
            except Exception as e:
                secret_manager_status = f"failed to load: {e}"

    spotify_creds_status = "incomplete"
    try:
        creds = auth_manager.get_client_credentials()
        if creds["client_id"] and creds["client_secret"]:
            spotify_creds_status = "credentials loaded"
            if creds["refresh_token"]:
                spotify_creds_status = "fully configured (refresh token present)"
    except Exception as e:
        spotify_creds_status = f"error checking credentials: {e}"

    return {
        "status": "ok",
        "secret_manager": secret_manager_status,
        "spotify_credentials": spotify_creds_status
    }

@app.get("/v2/spotify/profile")
def spotify_profile():
    """
    Retrieves the authenticated Spotify user profile.
    
    Returns details such as display name, email, product tier, country, and profile image URL.
    """
    try:
        sp = get_spotify_client()
        return get_user_profile(sp)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/v2/spotify/followed-artists")
def spotify_followed_artists(
    limit: int = Query(default=50, ge=1, le=50, description="The maximum number of artists to return (max 50)")
):
    """
    Retrieves a list of artists followed by the authenticated user.
    """
    try:
        sp = get_spotify_client()
        return get_followed_artists(sp, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/v2/spotify/playlists")
def spotify_playlists(
    limit: int = Query(default=50, ge=1, le=50, description="The maximum number of playlists to return (max 50)")
):
    """
    Retrieves metadata for all playlists owned or followed by the authenticated user.
    """
    try:
        sp = get_spotify_client()
        return get_user_playlists(sp, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/v2/spotify/login")
def spotify_login():
    """
    Utility endpoint to initiate the Spotify OAuth2 flow.
    Redirects the user to Spotify's authorization page.
    """
    try:
        auth_url = auth_manager.get_authorize_url()
        return RedirectResponse(url=auth_url)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate authorization URL: {e}. Make sure SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET are configured."
        )

@app.get("/v2/spotify/callback")
def spotify_callback(
    code: Optional[str] = Query(default=None, description="The OAuth2 code returned from Spotify"),
    error: Optional[str] = Query(default=None, description="Error code returned from Spotify if auth failed")
):
    """
    Utility callback endpoint for Spotify OAuth2 flow.
    Exchanges the authorization code for an initial refresh token and prints it out.
    """
    if error:
        raise HTTPException(status_code=400, detail=f"Spotify authorization error: {error}")
    if not code:
        raise HTTPException(status_code=400, detail="Missing authorization code.")
    try:
        tokens = auth_manager.exchange_code_for_tokens(code)
        return {
            "message": "Authorization successful! Copy the refresh token below and save it to your environment/Secret Manager configuration.",
            "SPOTIFY_REFRESH_TOKEN": tokens.get("refresh_token"),
            "access_token": tokens.get("access_token"),
            "expires_in": tokens.get("expires_in")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to exchange code: {e}")

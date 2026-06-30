import spotipy
from typing import List, Dict, Any, Optional

def get_user_profile(sp: spotipy.Spotify) -> Dict[str, Any]:
    """
    Fetches the authenticated user's Spotify profile information.
    """
    data = sp.current_user()
    images = data.get("images", [])
    image_url = images[0].get("url") if images else None
    
    return {
        "id": data.get("id"),
        "display_name": data.get("display_name"),
        "email": data.get("email"),
        "product": data.get("product"),
        "country": data.get("country"),
        "image_url": image_url
    }

def get_followed_artists(sp: spotipy.Spotify, limit: int = 50) -> List[Dict[str, Any]]:
    """
    Retrieves the list of artists currently followed by the user.
    """
    # Spotify API returns followed artists nested inside "artists" object
    results = sp.current_user_followed_artists(limit=limit)
    artists = results.get("artists", {}).get("items", [])
    
    extracted = []
    for artist in artists:
        images = artist.get("images", [])
        image_url = images[0].get("url") if images else None
        extracted.append({
            "id": artist.get("id"),
            "name": artist.get("name"),
            "genres": artist.get("genres", []),
            "popularity": artist.get("popularity"),
            "image_url": image_url
        })
    return extracted

def get_user_playlists(sp: spotipy.Spotify, limit: int = 50) -> List[Dict[str, Any]]:
    """
    Retrieves the metadata for all playlists owned or followed by the user.
    """
    results = sp.current_user_playlists(limit=limit)
    playlists = results.get("items", [])
    
    extracted = []
    for pl in playlists:
        images = pl.get("images", [])
        image_url = images[0].get("url") if images else None
        owner_name = pl.get("owner", {}).get("display_name") or pl.get("owner", {}).get("id")
        extracted.append({
            "id": pl.get("id"),
            "name": pl.get("name"),
            "description": pl.get("description"),
            "public": pl.get("public"),
            "collaborative": pl.get("collaborative"),
            "owner_name": owner_name,
            "track_count": pl.get("tracks", {}).get("total", 0),
            "image_url": image_url
        })
    return extracted

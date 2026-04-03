"""
core/spotify_client.py
~~~~~~~~~~~~~~~~~~~~~~
Separated Spotify API operations.
Each function takes a spotipy.Spotify client and performs a single responsibility.
"""

import spotipy
from config import VIBESHIFT_PLAYLIST_NAME
from core.logger import logger


def fetch_recent_tracks(sp: spotipy.Spotify, limit: int = 50) -> list[dict]:
    """Fetch the user's recently played tracks from Spotify.

    Returns:
        List of dicts with 'name' and 'artists' keys.
    """
    logger.info(f"Fetching last {limit} recently played tracks...")
    results = sp.current_user_recently_played(limit=limit)
    tracks = []
    for item in results.get("items", []):
        track = item.get("track", {})
        artists = ", ".join([a.get("name", "Unknown") for a in track.get("artists", [])])
        tracks.append({"name": track.get("name", "Unknown"), "artists": artists})

    logger.info(f"Fetched {len(tracks)} tracks from listening history")
    return tracks


def search_and_verify_tracks(
    sp: spotipy.Spotify,
    recommendations: list,
    memory_check_fn: callable = None,
) -> tuple[list[str], list[str]]:
    """Search Spotify for each recommended track, verify existence, and filter through memory.

    Args:
        memory_check_fn: Optional — pass None to skip memory filtering (bot mode).

    Returns:
        Tuple of (verified_track_uris, verified_track_ids).
    """
    verified_uris = []
    verified_ids = []
    hallucinated = 0
    filtered_by_memory = 0

    logger.info(f"Verifying {len(recommendations)} LLM recommendations against Spotify...")

    for rec in recommendations:
        query = f"track:{rec.title} artist:{rec.artist}"
        try:
            search_res = sp.search(q=query, type="track", limit=1)
            items = search_res.get("tracks", {}).get("items", [])
        except spotipy.SpotifyException as e:
            logger.warning(f"Search failed for '{rec.title}' by {rec.artist}: {e}")
            hallucinated += 1
            continue

        if not items:
            logger.debug(f"Not found on Spotify: '{rec.title}' by {rec.artist}")
            hallucinated += 1
            continue

        track = items[0]
        track_id = track["id"]
        track_uri = track["uri"]

        # Only apply memory filter if a check function is provided
        if memory_check_fn and memory_check_fn(track_id):
            logger.debug(f"Already recommended: '{track['name']}' — skipping")
            filtered_by_memory += 1
            continue

        verified_uris.append(track_uri)
        verified_ids.append(track_id)
        logger.debug(f"Verified: '{track['name']}' by {track['artists'][0]['name']}")

    logger.info(
        f"Verification complete: {len(verified_ids)} verified, "
        f"{hallucinated} hallucinated/not found, {filtered_by_memory} filtered by memory"
    )
    return verified_uris, verified_ids


def get_or_create_vibeshift_playlist(sp: spotipy.Spotify) -> tuple[str, str]:
    """Find the existing VibeShift Drop playlist or create it fresh.

    Instead of creating a new playlist every time, we reuse one persistent playlist.
    This keeps the user's Spotify library clean.

    Returns:
        Tuple of (playlist_id, playlist_url)
    """
    logger.info(f"Looking for existing '{VIBESHIFT_PLAYLIST_NAME}' playlist...")

    # Search through the user's existing playlists
    try:
        playlists = sp.current_user_playlists(limit=50)
        for pl in playlists.get("items", []):
            if pl and pl.get("name") == VIBESHIFT_PLAYLIST_NAME:
                playlist_id = pl["id"]
                playlist_url = pl.get("external_urls", {}).get("spotify", "")
                logger.info(f"Found existing playlist: {playlist_url}")
                return playlist_id, playlist_url
    except Exception as e:
        logger.warning(f"Could not search existing playlists: {e}")

    # Not found — create it
    logger.info(f"Creating new '{VIBESHIFT_PLAYLIST_NAME}' playlist...")
    playlist = sp.current_user_playlist_create(
        name=VIBESHIFT_PLAYLIST_NAME,
        public=False,
        description="Your on-demand VibeShift drop. Refreshes every time you ask.",
    )
    playlist_id = playlist["id"]
    playlist_url = playlist.get("external_urls", {}).get("spotify", "")
    logger.info(f"Created new playlist: {playlist_url}")
    return playlist_id, playlist_url


def overwrite_playlist_tracks(
    sp: spotipy.Spotify,
    playlist_id: str,
    track_uris: list[str],
) -> None:
    """Replace all tracks in an existing playlist with a new set.

    Uses replace (not add) so the playlist always contains only the fresh tracks.
    Handles batching for >100 tracks automatically.
    """
    logger.info(f"Overwriting playlist {playlist_id} with {len(track_uris)} tracks...")

    # Replace clears the playlist and sets the first 100
    first_batch = track_uris[:100]
    sp.playlist_replace_items(playlist_id=playlist_id, items=first_batch)

    # Add any remaining batches
    for i in range(100, len(track_uris), 100):
        batch = track_uris[i:i + 100]
        sp.playlist_add_items(playlist_id=playlist_id, items=batch)
        logger.debug(f"Added additional batch of {len(batch)} tracks")

    logger.info("Playlist tracks replaced successfully")


def create_playlist(
    sp: spotipy.Spotify,
    name: str,
    description: str,
    track_uris: list[str],
) -> dict:
    """Create a brand new playlist and add tracks. Used for scheduler/manual mode."""
    logger.info(f"Creating new playlist: '{name}' with {len(track_uris)} tracks...")
    playlist = sp.current_user_playlist_create(
        name=name,
        public=False,
        description=description,
    )
    playlist_id = playlist["id"]
    playlist_url = playlist.get("external_urls", {}).get("spotify", "N/A")
    logger.info(f"Playlist created: {playlist_url}")

    for i in range(0, len(track_uris), 100):
        batch = track_uris[i:i + 100]
        sp.playlist_add_items(playlist_id=playlist_id, items=batch)

    return playlist

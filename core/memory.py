"""
core/memory.py
~~~~~~~~~~~~~~
Track memory functions — thin wrapper over the database layer.
Checks if tracks have been recommended before and saves new ones.
"""

from database.db_session import get_db
from database.models import RecommendedTrack
from core.logger import logger


def track_exists(spotify_id: str) -> bool:
    """Check if a Spotify track ID has already been recommended.
    
    Args:
        spotify_id: The Spotify track ID to check.
    
    Returns:
        True if the track was previously recommended, False otherwise.
    """
    with get_db() as db:
        exists = db.query(RecommendedTrack).filter(
            RecommendedTrack.spotify_id == spotify_id
        ).first() is not None
        return exists


def save_tracks(spotify_ids: list[str]) -> int:
    """Save a batch of track IDs to the memory database.
    
    Skips any IDs that already exist (idempotent).
    
    Args:
        spotify_ids: List of Spotify track IDs to save.
    
    Returns:
        Number of new tracks actually saved.
    """
    saved_count = 0
    with get_db() as db:
        for track_id in spotify_ids:
            existing = db.query(RecommendedTrack).filter(
                RecommendedTrack.spotify_id == track_id
            ).first()
            if not existing:
                db.add(RecommendedTrack(spotify_id=track_id))
                saved_count += 1
        # Commit happens automatically via context manager
    
    logger.info(f"Memory: Saved {saved_count} new tracks (of {len(spotify_ids)} total)")
    return saved_count


def get_memory_count() -> int:
    """Returns the total number of tracks stored in memory."""
    with get_db() as db:
        return db.query(RecommendedTrack).count()

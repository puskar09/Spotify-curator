"""
core/curator.py
~~~~~~~~~~~~~~~
Master orchestrator — runs the full curation pipeline.
Supports two modes:
  - Bot mode (overwrite=True): refreshes the single VibeShift Drop playlist on demand
  - Scheduler mode (overwrite=False): creates a new dated playlist
"""

from dataclasses import dataclass
from typing import Optional

from api.spotify_auth import get_spotify_client
from core.spotify_client import (
    fetch_recent_tracks,
    search_and_verify_tracks,
    create_playlist,
    get_or_create_vibeshift_playlist,
    overwrite_playlist_tracks,
)
from core.llm_analyzer import analyze_history
from core.memory import track_exists, save_tracks
from core.twilio_client import send_whatsapp_notification
from core.logger import logger
from database.db_session import get_db
from database.models import CurationLog
from config import PLAYLIST_SONGS_COUNT, USE_MEMORY_FILTER


@dataclass
class CurationResult:
    """Structured result of a curation run."""
    success: bool
    status: str  # success, partial, failed, no_auth, no_tracks, all_filtered
    message: str
    sub_genre: Optional[str] = None
    playlist_url: Optional[str] = None
    tracks_recommended: int = 0
    tracks_verified: int = 0
    tracks_added: int = 0
    whatsapp_sent: bool = False
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "status": self.status,
            "message": self.message,
            "sub_genre": self.sub_genre,
            "playlist_url": self.playlist_url,
            "tracks_recommended": self.tracks_recommended,
            "tracks_verified": self.tracks_verified,
            "tracks_added": self.tracks_added,
            "whatsapp_sent": self.whatsapp_sent,
            "error": self.error,
        }


def run_curation_job(
    trigger: str = "manual",
    song_count: int = None,
    use_memory_filter: bool = None,
    overwrite_playlist: bool = True,
    reply_to: str = None,          # WhatsApp number to reply to (bot mode)
) -> CurationResult:
    """Execute the full VibeShift curation pipeline.

    Args:
        trigger: 'manual', 'scheduler', or 'whatsapp'
        song_count: Number of songs to curate. Defaults to PLAYLIST_SONGS_COUNT from config.
        use_memory_filter: Whether to skip previously recommended tracks.
        overwrite_playlist: If True, refreshes the single VibeShift Drop playlist.
                           If False, creates a new dated playlist.
        reply_to: WhatsApp number to send the result back to (bot mode).
    """
    # Apply config defaults if not overridden
    if song_count is None:
        song_count = PLAYLIST_SONGS_COUNT
    if use_memory_filter is None:
        use_memory_filter = USE_MEMORY_FILTER

    logger.info("=" * 55)
    logger.info(f"CURATION JOB STARTED — trigger={trigger}, songs={song_count}, overwrite={overwrite_playlist}")
    logger.info("=" * 55)

    sub_genre = None
    tracks_recommended = 0
    tracks_verified = 0
    tracks_added = 0
    playlist_url = None
    whatsapp_sent = False

    try:
        # ── Step 1: Spotify client ──
        logger.info("[1/7] Getting Spotify client...")
        sp = get_spotify_client()
        if not sp:
            _log_curation(trigger, "no_auth", error_message="No Spotify auth token")
            return CurationResult(
                success=False, status="no_auth",
                message="Not authenticated with Spotify. Visit http://127.0.0.1:8000/login first."
            )

        # ── Step 2: Fetch history ──
        logger.info("[2/7] Fetching listening history...")
        tracks = fetch_recent_tracks(sp, limit=50)
        if not tracks:
            _log_curation(trigger, "no_tracks", error_message="Empty history")
            return CurationResult(
                success=False, status="no_tracks",
                message="No listening history found. Play some music on Spotify first!"
            )

        # ── Step 3: Gemini analysis ──
        logger.info("[3/7] Analyzing vibe with Gemini LLM...")
        analysis = analyze_history(tracks, song_count=song_count)
        sub_genre = analysis.sub_genre_obsession
        recommendations = analysis.recommendation_queries
        tracks_recommended = len(recommendations)
        logger.info(f"Vibe detected: '{sub_genre}' — {tracks_recommended} recommendations")

        # ── Step 4: Verify + filter ──
        logger.info("[4/7] Verifying on Spotify...")
        memory_fn = track_exists if use_memory_filter else None
        verified_uris, verified_ids = search_and_verify_tracks(
            sp=sp,
            recommendations=recommendations,
            memory_check_fn=memory_fn,
        )
        tracks_verified = len(verified_ids)

        if not verified_uris:
            _log_curation(trigger, "all_filtered", sub_genre=sub_genre,
                          tracks_recommended=tracks_recommended)
            return CurationResult(
                success=False, status="all_filtered",
                message="All recommendations were hallucinated or already in memory. Try again!",
                sub_genre=sub_genre, tracks_recommended=tracks_recommended,
            )

        # ── Step 5: Create / overwrite playlist ──
        logger.info("[5/7] Creating playlist...")

        if overwrite_playlist:
            # Bot mode: reuse the single persistent playlist
            playlist_id, playlist_url = get_or_create_vibeshift_playlist(sp)
            overwrite_playlist_tracks(sp, playlist_id, verified_uris)
            # Update the description to reflect the new vibe
            sp.playlist_change_details(
                playlist_id=playlist_id,
                description=f"Obsession: {sub_genre} — refreshed by VibeShift"
            )
        else:
            # Scheduler / manual mode: create a fresh dated playlist
            from datetime import datetime
            date_str = datetime.now().strftime("%Y-%m-%d")
            playlist_data = create_playlist(
                sp=sp,
                name=f"VibeShift: {sub_genre}",
                description=f"Curated by VibeShift AI on {date_str}. Vibe: {sub_genre}",
                track_uris=verified_uris,
            )
            playlist_url = playlist_data.get("external_urls", {}).get("spotify")

        tracks_added = len(verified_uris)

        # ── Step 6: Memory ──
        if use_memory_filter:
            logger.info("[6/7] Saving to memory...")
            save_tracks(verified_ids)
        else:
            logger.info("[6/7] Memory filter off — skipping save")

        # ── Step 7: Notify ──
        logger.info("[7/7] Sending notification...")
        if reply_to:
            # Bot mode: reply directly to the person who asked
            from core.twilio_client import send_whatsapp_reply
            whatsapp_sent = send_whatsapp_reply(
                to=reply_to,
                sub_genre=sub_genre,
                playlist_url=playlist_url,
                track_count=tracks_added,
            )
        else:
            # Manual / scheduler mode: notify the configured number
            whatsapp_sent = send_whatsapp_notification(
                sub_genre=sub_genre,
                playlist_url=playlist_url,
                track_count=tracks_added,
            )

        # ── Done ──
        logger.info("CURATION COMPLETE")
        logger.info(f"  Vibe: {sub_genre}")
        logger.info(f"  Playlist: {playlist_url}")
        logger.info(f"  Tracks: {tracks_added} added")

        _log_curation(
            trigger=trigger, status="success", sub_genre=sub_genre,
            tracks_recommended=tracks_recommended, tracks_verified=tracks_verified,
            tracks_added=tracks_added, playlist_url=playlist_url,
            whatsapp_sent=whatsapp_sent,
        )

        return CurationResult(
            success=True, status="success",
            message="Playlist ready!",
            sub_genre=sub_genre, playlist_url=playlist_url,
            tracks_recommended=tracks_recommended,
            tracks_verified=tracks_verified,
            tracks_added=tracks_added,
            whatsapp_sent=whatsapp_sent,
        )

    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}"
        logger.error(f"CURATION FAILED: {error_msg}", exc_info=True)
        _log_curation(trigger=trigger, status="failed", sub_genre=sub_genre,
                      tracks_recommended=tracks_recommended, error_message=error_msg)
        return CurationResult(
            success=False, status="failed",
            message=f"Curation failed: {error_msg}",
            sub_genre=sub_genre, tracks_recommended=tracks_recommended,
            error=error_msg,
        )


def _log_curation(
    trigger: str, status: str,
    sub_genre: str = None, tracks_recommended: int = 0,
    tracks_verified: int = 0, tracks_added: int = 0,
    playlist_url: str = None, whatsapp_sent: bool = False,
    error_message: str = None,
):
    """Write a curation run entry to CurationLog for audit trail."""
    try:
        with get_db() as db:
            db.add(CurationLog(
                sub_genre=sub_genre,
                tracks_recommended=tracks_recommended,
                tracks_verified=tracks_verified,
                tracks_added=tracks_added,
                playlist_url=playlist_url,
                status=status,
                error_message=error_message,
                trigger=trigger,
                whatsapp_sent=whatsapp_sent,
            ))
        logger.debug(f"Curation logged (status: {status})")
    except Exception as e:
        logger.error(f"Failed to log curation: {e}")

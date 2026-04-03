"""
api/routes.py
~~~~~~~~~~~~~
FastAPI route definitions for VibeShift.
Routes are thin — they delegate to the curator and spotify_client modules.
"""

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse, HTMLResponse
import spotipy

from api.spotify_auth import get_spotify_oauth, get_spotify_client
from core.curator import run_curation_job
from core.spotify_client import fetch_recent_tracks
from core.llm_analyzer import analyze_history
from core.memory import get_memory_count
from core.logger import logger
from database.db_session import get_db, init_db
from database.models import CurationLog

# Initialize database tables on module load
init_db()

router = APIRouter()


# ──────────────────────────────────────────────
# Core Routes
# ──────────────────────────────────────────────

@router.get("/")
def root():
    """Health check and welcome endpoint."""
    return {
        "app": "VibeShift",
        "version": "2.0",
        "description": "Personal AI Music Curator",
        "endpoints": {
            "/login": "Authenticate with Spotify",
            "/generate-playlist": "Generate a curated playlist",
            "/run-now": "Trigger a full curation job",
            "/status": "View app status and scheduler info",
            "/history": "View your recent Spotify listening history",
            "/analyze": "Test the LLM analyzer without creating a playlist",
            "/curation-history": "View past curation run logs",
        }
    }


@router.get("/login", response_class=HTMLResponse)
def login():
    """Renders a page with the Spotify authorization link."""
    sp_oauth = get_spotify_oauth()
    auth_url = sp_oauth.get_authorize_url()
    logger.info("Login page served — user redirecting to Spotify OAuth")
    return f"""
    <html>
    <head><title>VibeShift - Login</title></head>
    <body style="font-family: sans-serif; text-align: center; padding: 50px; background: #191414; color: #fff;">
        <h1 style="color: #1DB954;">VibeShift</h1>
        <p>AI-Powered Personal Music Curator</p>
        <a href="{auth_url}" style="display:inline-block; margin-top:20px; padding:15px 40px;
           background:#1DB954; color:#fff; text-decoration:none; border-radius:30px;
           font-size:18px; font-weight:bold;">
            Login with Spotify
        </a>
    </body>
    </html>
    """


@router.get("/callback")
def callback(request: Request, code: str = None, error: str = None):
    """Spotify OAuth callback — exchanges code for access token."""
    if error:
        logger.error(f"Spotify OAuth error: {error}")
        raise HTTPException(status_code=400, detail=f"Spotify Auth Error: {error}")

    if not code:
        logger.error("No authorization code received from Spotify")
        raise HTTPException(status_code=400, detail="No authorization code provided by Spotify")

    sp_oauth = get_spotify_oauth()
    try:
        sp_oauth.get_access_token(code)
        logger.info("Spotify OAuth token obtained and cached successfully")
        return RedirectResponse(url="/status")
    except Exception as e:
        logger.error(f"Failed to exchange OAuth code for token: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get token: {str(e)}")


# ──────────────────────────────────────────────
# Curation Endpoints
# ──────────────────────────────────────────────

@router.get("/generate-playlist")
def generate_playlist():
    """Generate a curated playlist (convenience alias for /run-now)."""
    return _execute_curation(trigger="manual")


@router.post("/run-now")
def run_now():
    """Manually trigger a full curation job (same as scheduler would run)."""
    return _execute_curation(trigger="manual")


def _execute_curation(trigger: str) -> dict:
    """Internal function that runs the curation pipeline and returns the result."""
    logger.info(f"Curation triggered via API (trigger: {trigger})")
    
    result = run_curation_job(trigger=trigger)
    
    if result.status == "no_auth":
        return RedirectResponse(url="/login")
    
    if not result.success:
        status_code = {
            "no_tracks": 400,
            "all_filtered": 200,
            "failed": 500,
        }.get(result.status, 500)
        
        if status_code >= 400:
            raise HTTPException(status_code=status_code, detail=result.to_dict())
    
    return result.to_dict()


# ──────────────────────────────────────────────
# Information Endpoints
# ──────────────────────────────────────────────

@router.get("/status")
def get_status():
    """View the current status of VibeShift — auth, memory, last run, scheduler."""
    # Check Spotify auth
    sp = get_spotify_client()
    spotify_authenticated = sp is not None
    spotify_user = None
    
    if sp:
        try:
            me = sp.current_user()
            spotify_user = {
                "id": me.get("id"),
                "display_name": me.get("display_name"),
                "product": me.get("product", "unknown"),
            }
        except Exception:
            spotify_authenticated = False
    
    # Get memory stats
    memory_count = get_memory_count()
    
    # Get last curation run
    last_run = None
    try:
        with get_db() as db:
            latest = db.query(CurationLog).order_by(CurationLog.id.desc()).first()
            if latest:
                last_run = latest.to_dict()
    except Exception:
        pass
    
    # Get scheduler info (injected by main.py at startup)
    from main import get_scheduler_info
    scheduler_info = get_scheduler_info()
    
    return {
        "app": "VibeShift",
        "version": "2.0",
        "spotify": {
            "authenticated": spotify_authenticated,
            "user": spotify_user,
        },
        "memory": {
            "tracks_in_memory": memory_count,
        },
        "last_curation_run": last_run,
        "scheduler": scheduler_info,
    }


@router.get("/history")
def get_history():
    """Fetch and display the last 50 played tracks from Spotify."""
    sp = get_spotify_client()
    if not sp:
        return RedirectResponse(url="/login")

    try:
        tracks = fetch_recent_tracks(sp, limit=50)
        return {"count": len(tracks), "tracks": tracks}
    except spotipy.SpotifyException as e:
        logger.error(f"Failed to fetch listening history: {e}")
        raise HTTPException(status_code=500, detail=f"Spotify API Error: {str(e)}")


@router.get("/analyze")
def test_analyzer():
    """Test endpoint — runs the LLM analyzer without creating a playlist."""
    sp = get_spotify_client()
    if not sp:
        return RedirectResponse(url="/login")

    try:
        tracks = fetch_recent_tracks(sp, limit=50)
        if not tracks:
            raise HTTPException(status_code=400, detail="No listening history found.")

        analysis = analyze_history(tracks)
        result = analysis.model_dump() if hasattr(analysis, "model_dump") else analysis.dict()
        logger.info(f"LLM analysis completed: {analysis.sub_genre_obsession}")
        return result

    except spotipy.SpotifyException as e:
        logger.error(f"Spotify error during analysis: {e}")
        raise HTTPException(status_code=500, detail=f"Spotify API Error: {str(e)}")
    except Exception as e:
        logger.error(f"LLM error during analysis: {e}")
        raise HTTPException(status_code=500, detail=f"LLM Error: {str(e)}")


@router.get("/curation-history")
def get_curation_history(limit: int = 20):
    """View the log of past curation runs."""
    try:
        with get_db() as db:
            logs = (
                db.query(CurationLog)
                .order_by(CurationLog.id.desc())
                .limit(limit)
                .all()
            )
            return {
                "count": len(logs),
                "runs": [log.to_dict() for log in logs],
            }
    except Exception as e:
        logger.error(f"Failed to fetch curation history: {e}")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

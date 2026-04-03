# VibeShift Architecture

## Overview
VibeShift is a personal AI music curator that runs daily. It consists of a **FastAPI server** for OAuth + API endpoints and **APScheduler** for automated daily curation. The LLM analyzes your listening patterns, identifies your sub-genre obsession, and creates fresh Spotify playlists.

## Folder Structure
```text
VibeShift/
├── main.py                 # FastAPI app + APScheduler lifecycle
├── config.py               # Environment variables + startup validation
├── requirements.txt        # Python dependencies
├── .env                    # Environment variables (git-ignored)
├── data/
│   ├── memory.db           # SQLite — recommended tracks + curation logs
│   └── vibeshift.log       # Persistent application log file
├── api/
│   ├── routes.py           # FastAPI routes (/login, /status, /run-now, etc.)
│   └── spotify_auth.py     # Spotipy OAuth manager + token caching
├── core/
│   ├── curator.py          # Master orchestrator — runs the full curation pipeline
│   ├── spotify_client.py   # Spotify API operations (fetch, search, create playlist)
│   ├── llm_analyzer.py     # Gemini LLM integration for vibe analysis
│   ├── twilio_client.py    # WhatsApp notifications via Twilio (optional)
│   ├── memory.py           # Track memory filter (has it been recommended before?)
│   └── logger.py           # Centralized logging (console + file)
└── database/
    ├── models.py           # SQLAlchemy models (RecommendedTrack, CurationLog)
    └── db_session.py       # Engine, session factory, context manager
```

## Data Flow
```
Scheduler (daily) OR Manual (/run-now)
        │
        ▼
   curator.py  ◄── Master Orchestrator
        │
        ├──► spotify_client.fetch_recent_tracks()
        │       └── Spotify API: GET /me/player/recently-played
        │
        ├──► llm_analyzer.analyze_history()
        │       └── Gemini: Identify sub-genre + 10 recommendations
        │
        ├──► spotify_client.search_and_verify_tracks()
        │       ├── Spotify API: GET /search (per track)
        │       └── memory.track_exists() — SQLite filter
        │
        ├──► spotify_client.create_playlist()
        │       ├── Spotify API: POST /me/playlists
        │       └── Spotify API: POST /playlists/{id}/tracks
        │
        ├──► memory.save_tracks()
        │       └── SQLite: INSERT INTO recommended_tracks
        │
        ├──► twilio_client.send_whatsapp_notification()
        │       └── Twilio API (optional)
        │
        └──► CurationLog — audit trail to database
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check + endpoint list |
| GET | `/login` | Spotify OAuth login page |
| GET | `/callback` | OAuth callback (handles token exchange) |
| GET | `/status` | App status: auth, memory, scheduler, last run |
| GET | `/generate-playlist` | Generate a curated playlist (alias for run-now) |
| POST | `/run-now` | Manually trigger full curation pipeline |
| GET | `/history` | View last 50 played Spotify tracks |
| GET | `/analyze` | Test LLM analyzer (no playlist created) |
| GET | `/curation-history` | View past curation run logs |

## Key Design Decisions

1. **`/me/playlists` over `/users/{id}/playlists`**: Spotify blocks the legacy endpoint for dev-mode apps. We use `current_user_playlist_create()`.
2. **Graceful Twilio**: WhatsApp is fully optional. If Twilio isn't configured, the app runs normally.
3. **CurationLog**: Every run is logged to SQLite with status, error messages, and metadata — even failures.
4. **APScheduler in-process**: Runs inside the FastAPI process (BackgroundScheduler) rather than requiring a separate worker.

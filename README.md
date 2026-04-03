# VibeShift

> Personal AI music curator that analyzes your Spotify listening patterns, identifies your sub-genre obsession, and creates fresh playlists daily — then notifies you via WhatsApp.

## Features

- **AI-Powered Curation**: Gemini LLM analyzes your last 50 tracks to identify your current vibe
- **Daily Automation**: APScheduler runs the curation job automatically every day
- **Memory System**: SQLite ensures the AI never recommends a song twice
- **Spotify Integration**: Creates private playlists directly in your account
- **WhatsApp Notifications**: Get notified via Twilio when a new playlist drops (optional)
- **Curation Logs**: Full audit trail of every run stored in the database
- **Structured Logging**: All activity logged to console + `data/vibeshift.log`

## Quick Start

### 1. Clone and install dependencies
```bash
cd "Spotify bot"
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. Configure environment
Edit `.env` with your credentials:

```env
# Required — Spotify (developer.spotify.com/dashboard)
SPOTIPY_CLIENT_ID=your_client_id
SPOTIPY_CLIENT_SECRET=your_client_secret
SPOTIPY_REDIRECT_URI=http://127.0.0.1:8000/callback

# Required — Gemini AI (aistudio.google.com)
GOOGLE_API_KEY=your_gemini_key

# Optional — Scheduler (24h IST)
CURATION_HOUR=10
CURATION_MINUTE=0

# Optional — Twilio WhatsApp
# TWILIO_ACCOUNT_SID=your_sid
# TWILIO_AUTH_TOKEN=your_token
# TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886
# YOUR_WHATSAPP_NUMBER=whatsapp:+91XXXXXXXXXX
```

### 3. Spotify Developer Setup
1. Go to [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard)
2. Create an app (or use existing)
3. **Settings > APIs used**: Make sure **Web API** is checked
4. **Settings > Redirect URIs**: Add `http://127.0.0.1:8000/callback`
5. **Settings > User Management**: Add your Spotify email
6. Copy Client ID and Client Secret to `.env`

### 4. Run the server
```bash
python main.py
```

### 5. Authenticate
Open your browser and go to: **http://127.0.0.1:8000/login**

After authorizing with Spotify, you'll be redirected to the `/status` page.

### 6. Generate your first playlist
- **Browser**: Visit `http://127.0.0.1:8000/generate-playlist`
- **API**: `POST http://127.0.0.1:8000/run-now`
- **Automatic**: The scheduler runs daily at the configured time (default 10:00 AM IST)

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| GET | `/` | Health check + endpoint list |
| GET | `/login` | Spotify OAuth login page |
| GET | `/status` | Auth status, memory stats, scheduler info |
| GET | `/generate-playlist` | Generate a curated playlist |
| POST | `/run-now` | Manually trigger full curation |
| GET | `/history` | View Spotify listening history |
| GET | `/analyze` | Test LLM analyzer (no playlist) |
| GET | `/curation-history` | View past curation logs |

## Project Structure
```
VibeShift/
├── main.py              # FastAPI + APScheduler entry point
├── config.py            # Config loading + validation
├── api/
│   ├── routes.py        # API endpoints
│   └── spotify_auth.py  # OAuth management
├── core/
│   ├── curator.py       # Master orchestrator
│   ├── spotify_client.py # Spotify API operations
│   ├── llm_analyzer.py  # Gemini LLM analysis
│   ├── twilio_client.py # WhatsApp (optional)
│   ├── memory.py        # Track deduplication
│   └── logger.py        # Centralized logging
├── database/
│   ├── models.py        # SQLAlchemy models
│   └── db_session.py    # Database session management
└── data/
    ├── memory.db        # SQLite database
    └── vibeshift.log    # Application logs
```

## Troubleshooting

| Error | Fix |
|-------|-----|
| 403 Forbidden on playlist creation | Check Spotify Dashboard: APIs > Web API must be enabled. Add email to User Management. Delete `.spotipyoauthcache` and re-login. |
| No listening history | Play some songs on Spotify first, then try again. |
| LLM hallucinations | Normal — the verify step filters them out. If all 10 fail, try again. |
| Token expired | The app auto-refreshes. If it fails, delete `.spotipyoauthcache` and re-login at `/login`. |

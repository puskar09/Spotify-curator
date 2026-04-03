"""
config.py
~~~~~~~~~
Centralized configuration — loads all environment variables and validates critical ones.
All modules import settings from here, never directly from os.getenv().
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

# ──────────────────────────────────────────────
# Spotify Config (Required)
# ──────────────────────────────────────────────
SPOTIPY_CLIENT_ID = os.getenv("SPOTIPY_CLIENT_ID")
SPOTIPY_CLIENT_SECRET = os.getenv("SPOTIPY_CLIENT_SECRET")
SPOTIPY_REDIRECT_URI = os.getenv("SPOTIPY_REDIRECT_URI", "http://127.0.0.1:8000/callback")

# ──────────────────────────────────────────────
# LLM Config (At least one required)
# ──────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# ──────────────────────────────────────────────
# Twilio Config (Required for WhatsApp bot)
# ──────────────────────────────────────────────
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")       # e.g. whatsapp:+14155238886
YOUR_WHATSAPP_NUMBER = os.getenv("YOUR_WHATSAPP_NUMBER")           # e.g. whatsapp:+919876543210

# ──────────────────────────────────────────────
# Scheduler Config (disabled by default in bot mode)
# ──────────────────────────────────────────────
ENABLE_SCHEDULER = os.getenv("ENABLE_SCHEDULER", "false").lower() == "true"
CURATION_HOUR = int(os.getenv("CURATION_HOUR", "10"))
CURATION_MINUTE = int(os.getenv("CURATION_MINUTE", "0"))

# ──────────────────────────────────────────────
# Bot Config
# ──────────────────────────────────────────────
# Number of songs the bot curates per request
PLAYLIST_SONGS_COUNT = int(os.getenv("PLAYLIST_SONGS_COUNT", "20"))

# If True, filters out previously recommended tracks (bot mode: off = you get fresh picks every time)
USE_MEMORY_FILTER = os.getenv("USE_MEMORY_FILTER", "false").lower() == "true"

# Name of the persistent overwrite playlist in Spotify
VIBESHIFT_PLAYLIST_NAME = os.getenv("VIBESHIFT_PLAYLIST_NAME", "VibeShift Drop")

# ──────────────────────────────────────────────
# Database
# ──────────────────────────────────────────────
DB_PATH = os.getenv("DB_PATH", "sqlite:///data/memory.db")


# ──────────────────────────────────────────────
# Startup Validation
# ──────────────────────────────────────────────
def validate_config():
    """Validates required environment variables are set.
    Prints clear errors instead of crashing with cryptic KeyError later."""
    errors = []
    warnings = []

    # Required
    if not SPOTIPY_CLIENT_ID:
        errors.append("SPOTIPY_CLIENT_ID is not set")
    if not SPOTIPY_CLIENT_SECRET:
        errors.append("SPOTIPY_CLIENT_SECRET is not set")
    if not GOOGLE_API_KEY and not ANTHROPIC_API_KEY:
        errors.append("No LLM API key set — provide GOOGLE_API_KEY or ANTHROPIC_API_KEY")

    # Optional warnings
    if not TWILIO_ACCOUNT_SID:
        warnings.append("TWILIO_ACCOUNT_SID not set — WhatsApp bot will not work")
    if not YOUR_WHATSAPP_NUMBER:
        warnings.append("YOUR_WHATSAPP_NUMBER not set — bot cannot reply to you")

    if errors:
        print("\n[CONFIG ERROR] Missing required environment variables:")
        for e in errors:
            print(f"  - {e}")
        print("\nSet these in your .env file and restart.\n")
        sys.exit(1)

    if warnings:
        for w in warnings:
            print(f"[CONFIG WARNING] {w}")


validate_config()

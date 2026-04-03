"""
core/twilio_client.py
~~~~~~~~~~~~~~~~~~~~~
WhatsApp notification and reply via Twilio.
Gracefully skips if Twilio credentials aren't configured.
"""

from config import (
    TWILIO_ACCOUNT_SID,
    TWILIO_AUTH_TOKEN,
    TWILIO_WHATSAPP_NUMBER,
    YOUR_WHATSAPP_NUMBER,
)
from core.logger import logger


def is_twilio_configured() -> bool:
    """Check if all Twilio credentials are present."""
    return all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN,
                TWILIO_WHATSAPP_NUMBER, YOUR_WHATSAPP_NUMBER])


def _get_client():
    """Returns a Twilio REST client, or None if not configured."""
    if not is_twilio_configured():
        return None
    try:
        from twilio.rest import Client
        return Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    except ImportError:
        logger.warning("Twilio library not installed — run: pip install twilio")
        return None
    except Exception as e:
        logger.error(f"Failed to create Twilio client: {e}")
        return None


def send_whatsapp_reply(
    to: str,
    sub_genre: str,
    playlist_url: str,
    track_count: int,
) -> bool:
    """Send a WhatsApp reply back to whoever triggered the bot.

    Args:
        to: The WhatsApp number to reply to (e.g. 'whatsapp:+919876543210').
        sub_genre: The detected sub-genre obsession name.
        playlist_url: Direct Spotify URL to the playlist.
        track_count: Number of tracks added.

    Returns:
        True if message was sent, False otherwise.
    """
    client = _get_client()
    if not client:
        logger.info("Twilio not configured — skipping WhatsApp reply")
        return False

    try:
        body = (
            f"*VibeShift Drop* \n\n"
            f"Your vibe: *{sub_genre}*\n"
            f"{track_count} fresh tracks just for you\n\n"
            f"*Tap to play:*\n{playlist_url}\n\n"
            f"_Send any message to get another drop_"
        )
        message = client.messages.create(
            body=body,
            from_=TWILIO_WHATSAPP_NUMBER,
            to=to,
        )
        logger.info(f"WhatsApp reply sent to {to} (SID: {message.sid})")
        return True
    except Exception as e:
        logger.error(f"Failed to send WhatsApp reply: {e}")
        return False


def send_whatsapp_notification(
    sub_genre: str,
    playlist_url: str,
    track_count: int,
) -> bool:
    """Proactively send a WhatsApp notification to YOUR_WHATSAPP_NUMBER.
    Used by scheduler/manual mode.

    Returns:
        True if sent, False otherwise.
    """
    if not is_twilio_configured():
        logger.info("Twilio not configured — skipping WhatsApp notification")
        return False

    return send_whatsapp_reply(
        to=YOUR_WHATSAPP_NUMBER,
        sub_genre=sub_genre,
        playlist_url=playlist_url,
        track_count=track_count,
    )

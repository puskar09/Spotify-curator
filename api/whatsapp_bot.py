"""
api/whatsapp_bot.py
~~~~~~~~~~~~~~~~~~~
WhatsApp bot webhook endpoint for VibeShift.

Flow:
  1. User sends ANY message to the Twilio WhatsApp sandbox number
  2. Twilio POSTs the message to this endpoint
  3. We instantly reply "Curating your drop..." via TwiML
  4. A background thread runs the full curation pipeline
  5. When done, we send the playlist link back via Twilio API

Setup:
  1. Get Twilio credentials from twilio.com/console
  2. Fill TWILIO_* vars in .env
  3. Run ngrok: ngrok http 8000
  4. In Twilio Console > Messaging > WhatsApp Sandbox Settings:
     Paste: https://YOUR-NGROK-URL.ngrok-free.app/whatsapp
     Method: HTTP POST → Save
"""

import threading
from fastapi import APIRouter, Form, Request
from fastapi.responses import Response

from core.curator import run_curation_job
from core.logger import logger
from core.twilio_client import is_twilio_configured

router = APIRouter()


def _run_curation_in_background(sender_number: str):
    """Runs curation in a background thread so we can reply to Twilio instantly.
    
    Twilio requires a response within 15 seconds, but curation takes ~30-60s.
    We respond immediately with a TwiML acknowledgment, then do the work.
    """
    logger.info(f"Background curation thread started for {sender_number}")
    try:
        result = run_curation_job(
            trigger="whatsapp",
            overwrite_playlist=True,   # Always overwrite the single VibeShift Drop playlist
            reply_to=sender_number,    # Send the result back to who asked
        )
        if result.success:
            logger.info(f"Bot curation succeeded for {sender_number}: {result.playlist_url}")
        else:
            logger.warning(f"Bot curation failed for {sender_number}: {result.status} — {result.message}")
            # Send an error message back
            _send_error_reply(sender_number, result)
    except Exception as e:
        logger.error(f"Bot curation crashed for {sender_number}: {e}", exc_info=True)
        _send_error_reply(sender_number, None)


def _send_error_reply(to: str, result):
    """Send an error message back to the user if curation fails."""
    from core.twilio_client import _get_client, TWILIO_WHATSAPP_NUMBER
    client = _get_client()
    if not client:
        return
    try:
        if result and result.status == "no_auth":
            body = (
                "VibeShift needs Spotify access.\n"
                "Open this link to login:\n"
                "http://127.0.0.1:8000/login\n\n"
                "Then text me again!"
            )
        elif result and result.status == "no_tracks":
            body = "Play some songs on Spotify first, then ask me again!"
        elif result and result.status == "all_filtered":
            body = "Having trouble finding new tracks for your vibe. Try again in a bit!"
        else:
            body = "Something went wrong curating your playlist. Try texting me again!"

        from config import TWILIO_WHATSAPP_NUMBER as _num
        client.messages.create(body=body, from_=_num, to=to)
    except Exception as e:
        logger.error(f"Failed to send error reply: {e}")


def _twiml_response(message: str) -> Response:
    """Build a valid TwiML XML response that Twilio accepts."""
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Message>{message}</Message>
</Response>"""
    return Response(content=xml, media_type="application/xml")


@router.post("/whatsapp")
async def whatsapp_webhook(
    request: Request,
    Body: str = Form(default=""),
    From: str = Form(default=""),
    To: str = Form(default=""),
):
    """Twilio WhatsApp webhook — called when you send any message to the bot number.
    
    Responds instantly with an acknowledgment, then curates in background.
    """
    sender = From.strip()
    message_body = Body.strip()

    logger.info(f"WhatsApp message received from {sender}: '{message_body[:50]}'")

    if not sender:
        logger.warning("Received WhatsApp webhook with no sender — ignoring")
        return _twiml_response("")

    # Fire curation in background thread — Twilio needs the HTTP response within 15s
    thread = threading.Thread(
        target=_run_curation_in_background,
        args=(sender,),
        daemon=True,
    )
    thread.start()

    # Instant acknowledgment reply
    ack_messages = [
        "Analyzing your vibe...\n\nI'll send you the playlist link in about 30 seconds!",
    ]
    return _twiml_response(ack_messages[0])


@router.get("/whatsapp-status")
def whatsapp_status():
    """Check if the WhatsApp bot is configured and ready."""
    from config import (
        TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN,
        TWILIO_WHATSAPP_NUMBER, YOUR_WHATSAPP_NUMBER,
        PLAYLIST_SONGS_COUNT, USE_MEMORY_FILTER,
    )

    configured = all([
        TWILIO_ACCOUNT_SID,
        TWILIO_AUTH_TOKEN,
        TWILIO_WHATSAPP_NUMBER,
        YOUR_WHATSAPP_NUMBER,
    ])

    return {
        "bot_configured": configured,
        "twilio_number": TWILIO_WHATSAPP_NUMBER or "NOT SET",
        "your_number": YOUR_WHATSAPP_NUMBER or "NOT SET",
        "songs_per_drop": PLAYLIST_SONGS_COUNT,
        "memory_filter": USE_MEMORY_FILTER,
        "instructions": {
            "step_1": "Fill TWILIO_* vars in .env",
            "step_2": "Run: ngrok http 8000 (in a new terminal)",
            "step_3": "In Twilio Console > Sandbox Settings > paste: https://YOUR-NGROK-URL/whatsapp",
            "step_4": "Send any WhatsApp message to the Twilio sandbox number",
            "step_5": "Get your playlist link back in ~30 seconds!",
        }
    }

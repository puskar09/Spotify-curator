"""
main.py
~~~~~~~
VibeShift Application Entry Point.
- FastAPI server for API endpoints and OAuth
- APScheduler for daily automated curation (disabled by default in bot mode)
- WhatsApp bot via Twilio webhook
"""

from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager
from fastapi import FastAPI
import uvicorn

from config import ENABLE_SCHEDULER, CURATION_HOUR, CURATION_MINUTE
from core.logger import logger


# ──────────────────────────────────────────────
# Scheduler Setup
# ──────────────────────────────────────────────

scheduler = None
_scheduler_started = False


def _scheduled_curation_job():
    logger.info("Scheduler triggered daily curation job")
    try:
        from core.curator import run_curation_job
        result = run_curation_job(trigger="scheduler", overwrite_playlist=False)
        logger.info(f"Scheduled curation completed: {result.status}")
    except Exception as e:
        logger.error(f"Scheduled curation crashed: {e}", exc_info=True)


def get_scheduler_info() -> dict:
    return {
        "enabled": _scheduler_started,
        "daily_curation_time": f"{CURATION_HOUR:02d}:{CURATION_MINUTE:02d} IST" if ENABLE_SCHEDULER else "Disabled (bot mode)",
        "next_run": (
            scheduler.get_jobs()[0].next_run_time.isoformat()
            if _scheduler_started and scheduler and scheduler.get_jobs()
            else "Scheduler disabled — using WhatsApp bot instead"
        ),
    }


# ──────────────────────────────────────────────
# App Lifecycle
# ──────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler, _scheduler_started

    logger.info("=" * 60)
    logger.info("VIBESHIFT SERVER STARTING")
    logger.info("=" * 60)

    # Initialize database
    from database.db_session import init_db
    init_db()
    logger.info("Database initialized")

    # Start scheduler only if enabled
    if ENABLE_SCHEDULER:
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger

        scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
        scheduler.add_job(
            _scheduled_curation_job,
            trigger=CronTrigger(hour=CURATION_HOUR, minute=CURATION_MINUTE),
            id="daily_curation",
            name="Daily VibeShift Curation",
            replace_existing=True,
        )
        scheduler.start()
        _scheduler_started = True
        logger.info(f"Scheduler started — daily curation at {CURATION_HOUR:02d}:{CURATION_MINUTE:02d} IST")
    else:
        logger.info("Scheduler DISABLED — running in WhatsApp bot mode")

    logger.info("Server ready at http://127.0.0.1:8000")
    logger.info("Login at http://127.0.0.1:8000/login")
    logger.info("WhatsApp bot status: http://127.0.0.1:8000/whatsapp-status")

    yield  # App runs here

    logger.info("Shutting down...")
    if scheduler and _scheduler_started:
        scheduler.shutdown(wait=False)
    logger.info("VibeShift stopped")


# ──────────────────────────────────────────────
# FastAPI App
# ──────────────────────────────────────────────

app = FastAPI(
    title="VibeShift API",
    description="Personal AI Music Curator — WhatsApp on-demand playlist bot.",
    version="3.0",
    lifespan=lifespan,
)

from api.routes import router as api_router
from api.whatsapp_bot import router as whatsapp_router

app.include_router(api_router)
app.include_router(whatsapp_router)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

"""
database/models.py
~~~~~~~~~~~~~~~~~~
SQLAlchemy ORM models for VibeShift.
All models inherit from the shared Base in db_session.py.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text
from database.db_session import Base


class RecommendedTrack(Base):
    """Tracks that have already been recommended to the user.
    Used as a memory filter to prevent the AI from suggesting duplicates."""
    
    __tablename__ = "recommended_tracks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    spotify_id = Column(String(64), unique=True, index=True, nullable=False)
    added_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f"<RecommendedTrack(spotify_id='{self.spotify_id}', added_at='{self.added_at}')>"


class CurationLog(Base):
    """Log of each curation run — whether triggered by scheduler or manually.
    Provides an audit trail and powers the /curation-history endpoint."""
    
    __tablename__ = "curation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    sub_genre = Column(String(256), nullable=True)
    tracks_recommended = Column(Integer, default=0)
    tracks_verified = Column(Integer, default=0)
    tracks_added = Column(Integer, default=0)
    playlist_url = Column(String(512), nullable=True)
    status = Column(String(32), nullable=False, default="pending")  # pending, success, partial, failed
    error_message = Column(Text, nullable=True)
    trigger = Column(String(32), default="manual")  # manual, scheduler
    whatsapp_sent = Column(Boolean, default=False)

    def __repr__(self):
        return f"<CurationLog(id={self.id}, status='{self.status}', sub_genre='{self.sub_genre}')>"
    
    def to_dict(self):
        """Serialize to dictionary for API responses."""
        return {
            "id": self.id,
            "run_at": self.run_at.isoformat() if self.run_at else None,
            "sub_genre": self.sub_genre,
            "tracks_recommended": self.tracks_recommended,
            "tracks_verified": self.tracks_verified,
            "tracks_added": self.tracks_added,
            "playlist_url": self.playlist_url,
            "status": self.status,
            "error_message": self.error_message,
            "trigger": self.trigger,
            "whatsapp_sent": self.whatsapp_sent,
        }

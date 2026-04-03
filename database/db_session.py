"""
database/db_session.py
~~~~~~~~~~~~~~~~~~~~~~
Centralized SQLAlchemy engine and session management.
All database access flows through this module to ensure a single
engine instance, consistent connection args, and proper cleanup.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from contextlib import contextmanager
from config import DB_PATH


# Shared declarative base — all models inherit from this
Base = declarative_base()

# Ensure the data/ directory exists before creating the SQLite file
_db_file = DB_PATH.replace("sqlite:///", "")
if _db_file and not _db_file.startswith(":memory:"):
    os.makedirs(os.path.dirname(os.path.abspath(_db_file)), exist_ok=True)

# Single engine instance for the entire application
engine = create_engine(
    DB_PATH,
    connect_args={"check_same_thread": False},  # Required for SQLite + FastAPI threads
    pool_pre_ping=True,  # Verify connections are alive before using them
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Creates all tables defined by models that inherit from Base.
    Safe to call multiple times — only creates tables that don't exist."""
    from database import models  # noqa: F401 — triggers model registration
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_db() -> Session:
    """Context manager for database sessions with automatic cleanup.
    
    Usage:
        with get_db() as db:
            db.query(Model).all()
    
    Commits on success, rolls back on exception, always closes.
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

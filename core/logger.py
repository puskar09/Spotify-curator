"""
core/logger.py
~~~~~~~~~~~~~~
Centralized logging configuration for VibeShift.
All modules should import `logger` from here instead of using print().

Usage:
    from core.logger import logger
    logger.info("Playlist created", extra={"playlist_id": "abc123"})
"""

import logging
import os
import sys
from datetime import datetime


# Ensure log directory exists
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "vibeshift.log")


class VibeShiftFormatter(logging.Formatter):
    """Custom formatter with clean, readable output."""

    FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
    DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

    def format(self, record):
        formatter = logging.Formatter(self.FORMAT, datefmt=self.DATE_FORMAT)
        return formatter.format(record)


def setup_logger(name: str = "vibeshift", level: int = logging.INFO) -> logging.Logger:
    """Creates and configures the application logger.
    
    Returns a logger with:
    - Console handler (stdout) for development visibility
    - File handler (data/vibeshift.log) for persistent audit trail
    """
    _logger = logging.getLogger(name)
    
    # Prevent duplicate handlers if called multiple times
    if _logger.handlers:
        return _logger

    _logger.setLevel(level)
    formatter = VibeShiftFormatter()

    # Console handler — writes to stdout for terminal visibility
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    _logger.addHandler(console_handler)

    # File handler — persistent log file for audit trail
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    _logger.addHandler(file_handler)

    # Prevent log propagation to root logger (avoids duplicate output)
    _logger.propagate = False

    return _logger


# Singleton logger instance — import this everywhere
logger = setup_logger()

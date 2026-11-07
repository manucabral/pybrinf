"""Exceptions raised by pybrinf."""

from __future__ import annotations


class BrinfError(Exception):
    """Base exception for pybrinf errors."""


class SystemBrinfError(BrinfError):
    """Unsupported operating system or failed system command."""


class BrowserError(BrinfError):
    """Unsupported, missing or failed browser operation."""


class ProfileNotFoundError(BrowserError):
    """Requested browser profile directory was not found."""


class DatabaseError(BrinfError):
    """Failed to copy, open or query a browser SQLite database."""


class SessionError(BrinfError):
    """Missing or unreadable browser session store."""


class ParserError(SessionError):
    """Corrupted or unsupported binary session file."""


class FileError(BrinfError):
    """Failed to read or write an exported file."""

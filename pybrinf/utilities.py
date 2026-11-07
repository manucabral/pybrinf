"""Utility helpers for timestamps, queries and browser catalog lookups."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from pybrinf.browsers import BROWSERS, SUPPORTED_BROWSERS, get_browser_spec
from pybrinf.discovery import SUPPORTED_SYSTEMS, WINDOWS_USER_CHOICE_KEYS, normalize_platform
from pybrinf.exceptions import BrowserError
from pybrinf.queries import (
    DOWNLOAD_QUERY,
    MOZ_BOOKMARKS_QUERY,
    MOZ_DOWNLOAD_QUERY,
    MOZ_WEBSITE_QUERY,
    WEBSITE_QUERY,
)

WEBKIT_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)
UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


class Utilities:
    """Shared constants and conversion helpers for pybrinf."""

    BROWSERS = BROWSERS
    SUPPORTED_SYSTEMS = list(SUPPORTED_SYSTEMS)
    SUPPORTED_BROWSERS = list(SUPPORTED_BROWSERS)
    DEFAULT_BROWSER_KEY = WINDOWS_USER_CHOICE_KEYS[1]
    LINUX_DEFAULT_BROWSER = ["xdg-settings", "get", "default-web-browser"]
    KILL_PROCESS = "taskkill /f /im {}"
    SEARCH_PROCESS = 'tasklist /FI "IMAGENAME eq {}" /FO CSV /NH'
    SEARCH_TITLE = 'tasklist /fi "imagename eq {}" /fo list /v'

    @staticmethod
    def system() -> str:
        """Return the normalized system identifier (win32, linux or darwin)."""
        return normalize_platform()

    @staticmethod
    def _parse_limit_offset(**kwargs: Any) -> tuple[int, int]:
        raw_limit = kwargs.get("limit")
        raw_offset = kwargs.get("offset")
        limit = int(raw_limit) if raw_limit is not None and raw_limit != "" else -1
        offset = int(raw_offset) if raw_offset is not None and raw_offset != "" else 0
        if offset < 0:
            raise ValueError("offset must be greater than or equal to 0")
        return limit, offset

    @staticmethod
    def set_filter(query: str, **kwargs: Any) -> str:
        """Append validated integer LIMIT and OFFSET clauses to a SQL query."""
        limit, offset = Utilities._parse_limit_offset(**kwargs)
        base = query.rstrip()
        return f"{base}\nLIMIT {limit} OFFSET {offset}"

    @staticmethod
    def website_query(chromium: bool, **kwargs: Any) -> str:
        """Build the browsing history SQL query for Chromium or Firefox."""
        query = WEBSITE_QUERY if chromium else MOZ_WEBSITE_QUERY
        return Utilities.set_filter(query, **kwargs)

    @staticmethod
    def download_query(chromium: bool, **kwargs: Any) -> str:
        """Build the downloads SQL query for Chromium or Firefox."""
        query = DOWNLOAD_QUERY if chromium else MOZ_DOWNLOAD_QUERY
        return Utilities.set_filter(query, **kwargs)

    @staticmethod
    def bookmark_query(**kwargs: Any) -> str:
        """Build the Firefox bookmarks SQL query."""
        return Utilities.set_filter(MOZ_BOOKMARKS_QUERY, **kwargs)

    @staticmethod
    def get_browser_data(name: str) -> dict[str, Any]:
        """Return the legacy browser configuration dictionary for the given browser name."""
        spec = get_browser_spec(name)
        if spec is None:
            raise BrowserError("The browser is not supported.")
        return spec.to_legacy_dict()

    @staticmethod
    def date_to_int(date: datetime | None) -> int:
        """Convert a datetime object into a sortable integer (YYYYMMDDHHMMSS)."""
        if date is None:
            return 0
        return int(date.strftime("%Y%m%d%H%M%S"))

    @staticmethod
    def webkit_to_date(webkit: int | float | None) -> datetime:
        """Convert a WebKit timestamp (microseconds since 1601-01-01 UTC) to a UTC datetime."""
        if not webkit or webkit <= 0:
            return UNIX_EPOCH
        try:
            return WEBKIT_EPOCH + timedelta(microseconds=int(webkit))
        except OverflowError:
            return UNIX_EPOCH

    @staticmethod
    def unix_to_date(unix: int | float | None) -> datetime:
        """Convert a Firefox PRTime/Unix timestamp (microseconds or seconds) to a UTC datetime."""
        if not unix or unix <= 0:
            return datetime.now(tz=timezone.utc)
        value = float(unix)
        if value > 1e14:
            seconds = value / 1_000_000.0
        elif value > 1e11:
            seconds = value / 1_000.0
        else:
            seconds = value
        try:
            return UNIX_EPOCH + timedelta(seconds=seconds)
        except OverflowError:
            return UNIX_EPOCH

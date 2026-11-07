"""Main entry point for querying browsers installed on the host system."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pybrinf.browser import Browser
from pybrinf.browsers import BROWSER_SPECS, SUPPORTED_BROWSERS, get_browser_spec
from pybrinf.discovery import (
    SUPPORTED_SYSTEMS,
    detect_default_browser_spec,
    normalize_platform,
)
from pybrinf.exceptions import BrinfError, BrowserError, SystemBrinfError
from pybrinf.models import BookmarkItem, DownloadItem, HistoryItem
from pybrinf.utilities import Utilities


def _normalize_exclude(exclude: str | Iterable[str] | None) -> set[str]:
    if not exclude:
        return set()
    if isinstance(exclude, str):
        cleaned = exclude.strip().lower()
        return {cleaned} if cleaned else set()
    return {str(item).strip().lower() for item in exclude if str(item).strip()}


class Brinf:
    """Coordinate discovery and data extraction across installed desktop browsers."""

    def __init__(self, auto_init: bool = True, os_name: str | None = None) -> None:
        self._utils = Utilities()
        self._initial_os = normalize_platform(os_name)
        self._os = self._initial_os
        self._browser: Browser | None = None
        self._initialized = bool(auto_init)

    def _require_initialized(self) -> None:
        if not self._initialized:
            raise BrinfError("The Brinf instance is not initialized.")
        if self._os not in SUPPORTED_SYSTEMS:
            raise SystemBrinfError(f"System {self._os} is not supported.")

    def init(self) -> None:
        """Validate system support and resolve the default browser."""
        if self._os == "Unknown":
            self._os = self._initial_os
        if self._os not in SUPPORTED_SYSTEMS:
            raise SystemBrinfError(f"System {self._os} is not supported.")
        spec = detect_default_browser_spec(self._os)
        self._browser = Browser.from_spec(spec, os_name=self._os)
        self._initialized = True

    def reset(self) -> None:
        """Reset initialization state and clear cached browser references."""
        self._initialized = False
        self._os = "Unknown"
        self._browser = None

    def installed_browsers(
        self,
        exclude: str | Iterable[str] | None = None,
    ) -> list[Browser]:
        """Return a list of installed browsers on the current operating system."""
        self._require_initialized()
        excluded = _normalize_exclude(exclude)
        browsers: list[Browser] = []
        for spec in BROWSER_SPECS:
            if self._os not in spec.os_support:
                continue
            if spec.key.lower() in excluded or spec.name.lower() in excluded:
                continue
            instance = Browser.from_spec(spec, os_name=self._os)
            if instance.installed:
                browsers.append(instance)
        if not browsers:
            raise BrowserError("None browser could be found.")
        return browsers

    @property
    def supported_browsers(self) -> list[str]:
        """Return the list of supported browser keys."""
        return list(SUPPORTED_BROWSERS)

    @property
    def default_browser(self) -> Browser:
        """Return the system's default web browser."""
        self._require_initialized()
        if self._browser is None:
            spec = detect_default_browser_spec(self._os)
            self._browser = Browser.from_spec(spec, os_name=self._os)
        return self._browser

    def history(self, reverse: bool = True, **kwargs: Any) -> list[HistoryItem]:
        """Aggregate and sort browsing history across all installed browsers."""
        self._require_initialized()
        query_kwargs = dict(kwargs)
        exclude = query_kwargs.pop("exclude", None)
        browsers = self.installed_browsers(exclude=exclude)
        items: list[HistoryItem] = []
        for browser in browsers:
            try:
                items.extend(browser.history(**query_kwargs))
            except Exception:
                continue
        return sorted(
            items,
            key=lambda x: Utilities.date_to_int(x.last_visit),
            reverse=reverse,
        )

    def downloads(self, reverse: bool = True, **kwargs: Any) -> list[DownloadItem]:
        """Aggregate and sort downloads across all installed browsers."""
        self._require_initialized()
        query_kwargs = dict(kwargs)
        exclude = query_kwargs.pop("exclude", None)
        browsers = self.installed_browsers(exclude=exclude)
        items: list[DownloadItem] = []
        for browser in browsers:
            try:
                items.extend(browser.downloads(**query_kwargs))
            except Exception:
                continue
        return sorted(
            items,
            key=lambda x: Utilities.date_to_int(x.start_time),
            reverse=reverse,
        )

    def bookmarks(self, reverse: bool = True, **kwargs: Any) -> list[BookmarkItem]:
        """Aggregate and sort bookmarks across all installed browsers."""
        self._require_initialized()
        query_kwargs = dict(kwargs)
        exclude = query_kwargs.pop("exclude", None)
        browsers = self.installed_browsers(exclude=exclude)
        items: list[BookmarkItem] = []
        for browser in browsers:
            try:
                items.extend(browser.bookmarks(**query_kwargs))
            except Exception:
                continue
        return sorted(
            items,
            key=lambda x: Utilities.date_to_int(x.date_added),
            reverse=reverse,
        )

    def browser(self, name: str) -> Browser:
        """Return a Browser instance for the given browser name."""
        self._require_initialized()
        spec = get_browser_spec(name)
        if spec is None:
            raise BrowserError(f"The browser {name} is not supported.")
        try:
            return Browser.from_spec(spec, os_name=self._os)
        except Exception as exc:
            raise BrowserError("The browser could not be found.") from exc

"""Typed data models for browser metadata, history, downloads, bookmarks and sessions."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from pybrinf.exceptions import SystemBrinfError


def _serialize_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


@dataclass(frozen=True)
class BrowserSpec:
    """Static definition of a supported browser across operating systems."""

    key: str
    name: str
    fullname: str
    engine: str
    progid_patterns: tuple[str, ...]
    desktop_patterns: tuple[str, ...]
    processes: dict[str, tuple[str, ...]]
    app_paths: dict[str, tuple[str, ...]]
    data_dirs: dict[str, tuple[str, ...]]
    flat_profile: bool = False

    @property
    def chromium(self) -> bool:
        """Return True when the browser uses a Chromium profile structure."""
        return self.engine == "chromium"

    @property
    def os_support(self) -> list[str]:
        """Return the list of supported sys.platform keys for this browser."""
        return [platform for platform, paths in self.data_dirs.items() if paths]

    def to_legacy_dict(self) -> dict[str, Any]:
        """Return a dictionary compatible with legacy Browser(**data) callers."""
        return {
            "key": self.key,
            "name": self.name,
            "fullname": self.fullname,
            "progid": self.progid_patterns[0] if self.progid_patterns else "",
            "chromium": self.chromium,
            "engine": self.engine,
            "process": {k: (v[0] if v else "") for k, v in self.processes.items()},
            "app_path": {k: (v[0] if v else "") for k, v in self.app_paths.items()},
            "local_path": {k: (v[0] if v else "") for k, v in self.data_dirs.items()},
            "os_support": self.os_support,
            "spec": self,
        }


@dataclass(frozen=True)
class ProfileInfo:
    """Resolved browser profile directory on disk."""

    name: str
    path: Path
    display_name: str = ""
    is_default: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation of the profile."""
        return {
            "name": self.name,
            "path": str(self.path),
            "display_name": self.display_name or self.name,
            "is_default": self.is_default,
        }


@dataclass
class HistoryItem:
    """Single browsing history visit summary."""

    browser: str
    url: str
    title: str = ""
    visit_count: int = 0
    last_visit: datetime | None = None
    profile: str = "Default"

    @property
    def domain(self) -> str:
        """Return the hostname extracted from the URL."""
        if not self.url:
            return ""
        return urlsplit(self.url).hostname or ""

    def is_from(self, domain: str) -> bool:
        """Return True if the entry belongs to or matches the given domain string."""
        needle = domain.strip().lower()
        if not needle:
            return False
        host = self.domain.lower()
        return needle in host or needle in self.url.lower()

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary of the history entry."""
        return {
            "browser": self.browser,
            "profile": self.profile,
            "url": self.url,
            "title": self.title,
            "visit_count": self.visit_count,
            "last_visit": _serialize_datetime(self.last_visit),
            "domain": self.domain,
        }


@dataclass
class DownloadItem:
    """Single browser download record."""

    browser: str
    url: str
    path: str = ""
    total_bytes: int = 0
    start_time: datetime | None = None
    end_time: datetime | None = None
    tab_url: str = ""
    mime_type: str = ""
    state: str = ""
    profile: str = "Default"

    @property
    def bytes(self) -> int:
        """Alias for total_bytes kept for compatibility with 0.0.x."""
        return self.total_bytes

    def open(self) -> Path:
        """Open the directory containing the downloaded file in the system file manager."""
        if not self.path:
            raise SystemBrinfError("Download record does not have a local file path.")
        target = Path(self.path)
        directory = target.parent if target.suffix or not target.is_dir() else target
        if not directory.exists():
            raise SystemBrinfError(f"Directory does not exist: {directory}")
        platform = sys.platform
        try:
            if platform == "win32":
                os.startfile(str(directory))  # type: ignore[attr-defined]
            elif platform == "darwin":
                subprocess.run(["open", str(directory)], check=True)
            elif platform.startswith("linux"):
                subprocess.run(["xdg-open", str(directory)], check=True)
            else:
                raise SystemBrinfError(f"Unsupported platform: {platform}")
        except SystemBrinfError:
            raise
        except Exception as exc:
            raise SystemBrinfError(f"Failed to open directory {directory}") from exc
        return directory

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary of the download record."""
        return {
            "browser": self.browser,
            "profile": self.profile,
            "url": self.url,
            "tab_url": self.tab_url,
            "path": self.path,
            "total_bytes": self.total_bytes,
            "start_time": _serialize_datetime(self.start_time),
            "end_time": _serialize_datetime(self.end_time),
            "mime_type": self.mime_type,
            "state": self.state,
        }


@dataclass
class BookmarkItem:
    """Single browser bookmark entry."""

    browser: str
    title: str
    url: str
    folder: str = ""
    date_added: datetime | None = None
    profile: str = "Default"

    @property
    def domain(self) -> str:
        """Return the hostname extracted from the bookmark URL."""
        if not self.url:
            return ""
        return urlsplit(self.url).hostname or ""

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary of the bookmark."""
        return {
            "browser": self.browser,
            "profile": self.profile,
            "title": self.title,
            "url": self.url,
            "folder": self.folder,
            "date_added": _serialize_datetime(self.date_added),
            "domain": self.domain,
        }


@dataclass
class SessionTab:
    """Tab reconstructed from a local Chromium SNSS or Firefox mozLz4 session file."""

    browser: str
    id: int
    index: int
    url: str
    title: str = ""
    window_id: int = 0
    pinned: bool = False
    closed: bool = False
    active: bool = False
    profile: str = "Default"

    @property
    def is_active(self) -> bool:
        """Return True when this tab is marked as the selected tab."""
        return self.active

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary of the session tab."""
        return {
            "browser": self.browser,
            "profile": self.profile,
            "id": self.id,
            "window_id": self.window_id,
            "index": self.index,
            "url": self.url,
            "title": self.title,
            "pinned": self.pinned,
            "closed": self.closed,
            "active": self.active,
        }


@dataclass
class LiveTab:
    """Tab returned by a browser's remote debugging endpoint."""

    browser: str
    id: str = ""
    title: str = ""
    url: str = ""
    type: str = "page"
    description: str = ""
    devtools_frontend_url: str = ""
    web_socket_debugger_url: str = ""
    favicon_url: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_cdp(cls, browser: str, payload: dict[str, Any]) -> LiveTab:
        """Create a LiveTab instance from a Chrome DevTools Protocol /json entry."""
        return cls(
            browser=browser,
            id=str(payload.get("id") or ""),
            title=str(payload.get("title") or ""),
            url=str(payload.get("url") or ""),
            type=str(payload.get("type") or "page"),
            description=str(payload.get("description") or ""),
            devtools_frontend_url=str(payload.get("devtoolsFrontendUrl") or ""),
            web_socket_debugger_url=str(payload.get("webSocketDebuggerUrl") or ""),
            favicon_url=str(payload.get("faviconUrl") or ""),
            raw=dict(payload),
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary of the live tab."""
        return {
            "browser": self.browser,
            "id": self.id,
            "title": self.title,
            "url": self.url,
            "type": self.type,
            "description": self.description,
            "devtools_frontend_url": self.devtools_frontend_url,
            "web_socket_debugger_url": self.web_socket_debugger_url,
            "favicon_url": self.favicon_url,
        }


# Aliases kept for compatibility with earlier pybrinf releases.
History = HistoryItem
Downloaded = DownloadItem
Tab = LiveTab

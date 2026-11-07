"""pybrinf - Browser discovery, history, downloads, bookmarks and session reader for Python."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

from pybrinf.__main__ import Brinf
from pybrinf.browser import Browser
from pybrinf.browsers import BROWSER_SPECS, SUPPORTED_BROWSERS, get_browser_spec
from pybrinf.exceptions import (
    BrinfError,
    BrowserError,
    DatabaseError,
    FileError,
    ParserError,
    ProfileNotFoundError,
    SessionError,
    SystemBrinfError,
)
from pybrinf.export import (
    export_csv,
    export_json,
    read_parquet,
    save_parquet,
    to_dataframe,
    to_records,
)
from pybrinf.models import (
    BookmarkItem,
    BrowserSpec,
    Downloaded,
    DownloadItem,
    History,
    HistoryItem,
    LiveTab,
    ProfileInfo,
    SessionTab,
    Tab,
)
from pybrinf.session import Session
from pybrinf.utilities import Utilities

try:
    __version__ = _version("pybrinf")
except PackageNotFoundError:
    __version__ = "0.1.0"

__all__ = [
    "BookmarkItem",
    "Brinf",
    "BrinfError",
    "Browser",
    "BrowserError",
    "BrowserSpec",
    "BROWSER_SPECS",
    "DatabaseError",
    "DownloadItem",
    "Downloaded",
    "FileError",
    "History",
    "HistoryItem",
    "LiveTab",
    "ParserError",
    "ProfileInfo",
    "ProfileNotFoundError",
    "SUPPORTED_BROWSERS",
    "Session",
    "SessionError",
    "SessionTab",
    "SystemBrinfError",
    "Tab",
    "Utilities",
    "export_csv",
    "export_json",
    "get_browser_spec",
    "read_parquet",
    "save_parquet",
    "to_dataframe",
    "to_records",
]

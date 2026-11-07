"""Browser client for inspecting metadata, profiles, history, downloads, bookmarks and tabs."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from pybrinf.bookmarks import read_chromium_bookmarks, read_firefox_bookmarks
from pybrinf.browsers import get_browser_spec
from pybrinf.database import Database
from pybrinf.discovery import (
    detect_browser_version,
    discover_profiles,
    expand_os_path,
    is_process_running,
    normalize_platform,
    resolve_app_path,
    resolve_profile_path,
)
from pybrinf.exceptions import BrowserError
from pybrinf.models import (
    BookmarkItem,
    BrowserSpec,
    DownloadItem,
    HistoryItem,
    LiveTab,
    ProfileInfo,
)
from pybrinf.session import Session
from pybrinf.utilities import Utilities


class Browser:
    """Represent a desktop web browser and provide access to its local data stores."""

    def __init__(self, os_: str | None = None, **kwargs: Any) -> None:
        self._os = normalize_platform(os_)
        spec: BrowserSpec | None = kwargs.get("spec")
        if spec is None and kwargs.get("name"):
            spec = get_browser_spec(str(kwargs["name"]))
        self._spec = spec

        self._key = str(kwargs.get("key") or (spec.key if spec else "") or "").lower()
        self._name = str(kwargs.get("name") or (spec.name if spec else "") or "")
        self._fullname = str(kwargs.get("fullname") or (spec.fullname if spec else self._name))
        self._chromium = bool(
            kwargs["chromium"]
            if "chromium" in kwargs and kwargs["chromium"] is not None
            else (spec.chromium if spec else True)
        )
        self._engine = "chromium" if self._chromium else "firefox"

        raw_app_path = kwargs.get("app_path")
        if isinstance(raw_app_path, dict):
            self._default_app_template = str(raw_app_path.get(self._os, "") or "")
        elif isinstance(raw_app_path, str):
            self._default_app_template = raw_app_path
        else:
            self._default_app_template = ""

        raw_local_path = kwargs.get("local_path")
        if isinstance(raw_local_path, dict):
            self._default_local_template = str(raw_local_path.get(self._os, "") or "")
        elif isinstance(raw_local_path, str):
            self._default_local_template = raw_local_path
        else:
            self._default_local_template = ""

        raw_process = kwargs.get("process")
        if isinstance(raw_process, dict):
            self._process = str(raw_process.get(self._os, "") or "")
        elif isinstance(raw_process, str):
            self._process = raw_process
        elif spec is not None:
            procs = spec.processes.get(self._os, ())
            self._process = procs[0] if procs else ""
        else:
            self._process = ""

        self._custom_app_path: str | None = None
        self._custom_local_path: str | None = None
        self._dev_tools = False

    @classmethod
    def from_spec(cls, spec: BrowserSpec, os_name: str | None = None) -> Browser:
        """Create a Browser instance from a BrowserSpec definition."""
        platform = normalize_platform(os_name)
        return cls(platform, **spec.to_legacy_dict())

    def __str__(self) -> str:
        return f"Browser(name={self.name})"

    def __repr__(self) -> str:
        return self.__str__()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Browser):
            return False
        return self.name == other.name and self.process == other.process

    @property
    def key(self) -> str:
        """Return the lowercase identifier key of the browser."""
        return self._key or self._name.lower()

    @property
    def name(self) -> str:
        """Return the short display name of the browser."""
        return self._name

    @property
    def fullname(self) -> str:
        """Return the full display name of the browser."""
        return self._fullname

    @property
    def process(self) -> str:
        """Return the primary executable process name of the browser."""
        return self._process

    @property
    def chromium(self) -> bool:
        """Return True if the browser is Chromium-based."""
        return self._chromium

    @property
    def engine(self) -> str:
        """Return the browser storage engine ('chromium' or 'firefox')."""
        return self._engine

    @property
    def app_path(self) -> str:
        """Return the resolved executable path of the browser."""
        if self._custom_app_path is not None:
            expanded = expand_os_path(self._custom_app_path, self._os)
            if expanded is None:
                raise BrowserError("Error while getting the app path.")
            return str(expanded)

        if self._spec is not None:
            return str(resolve_app_path(self._spec, self._os))

        expanded = expand_os_path(self._default_app_template, self._os)
        if expanded is None:
            raise BrowserError("Error while getting the app path.")
        return str(expanded)

    @property
    def path(self) -> str:
        """Return the filesystem path of the default browser profile."""
        return str(self._resolve_profile(None).path)

    def _resolve_profile(self, profile: str | None = None) -> ProfileInfo:
        if self._spec is not None:
            return resolve_profile_path(
                self._spec,
                os_name=self._os,
                profile=profile,
                override_local_path=self._custom_local_path,
            )

        raw_target = self._custom_local_path or self._default_local_template
        expanded = expand_os_path(raw_target, self._os)
        if expanded is None:
            raise BrowserError("Error while getting the profile path.")
        if self._chromium:
            if profile and (expanded / profile).is_dir():
                target = expanded / profile
                return ProfileInfo(name=profile, path=target, display_name=profile, is_default=False)
            if (expanded / "Default").is_dir() and not (expanded / "History").exists():
                target = expanded / (profile or "Default")
                return ProfileInfo(
                    name=target.name,
                    path=target,
                    display_name=target.name,
                    is_default=(target.name == "Default"),
                )
            return ProfileInfo(
                name=expanded.name,
                path=expanded,
                display_name=expanded.name,
                is_default=True,
            )

        fallback_spec = get_browser_spec("firefox")
        if fallback_spec is not None:
            return resolve_profile_path(
                fallback_spec,
                os_name=self._os,
                profile=profile,
                override_local_path=expanded,
            )
        raise BrowserError("Error while getting the profile path.")

    def profiles(self) -> list[ProfileInfo]:
        """Return all discovered user profiles for this browser."""
        if self._spec is not None:
            return discover_profiles(
                self._spec,
                os_name=self._os,
                override_local_path=self._custom_local_path,
            )
        return [self._resolve_profile(None)]

    @property
    def dev_tools(self) -> bool:
        """Return True when remote debugging mode is enabled for open()."""
        return self._dev_tools

    @dev_tools.setter
    def dev_tools(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError("The value must be a boolean.")
        if not self._chromium:
            raise BrowserError("Dev tools are only available for chromium based browsers. Sorry")
        self._dev_tools = value

    @property
    def installed(self) -> bool:
        """Return True when the browser executable exists on disk."""
        try:
            target = Path(self.app_path)
        except BrowserError:
            return False
        return target.is_file()

    @property
    def running(self) -> bool:
        """Return True when the browser process is currently active."""
        process_names: tuple[str, ...] = (
            self._spec.processes.get(self._os, (self._process,))
            if self._spec is not None
            else (self._process,)
        )
        return is_process_running(process_names, browser_name=self.name, os_name=self._os)

    @property
    def version(self) -> str:
        """Return the version string of the installed browser."""
        if not self.installed:
            raise BrowserError("The browser is not installed.")
        spec = self._spec or get_browser_spec(self.name)
        if spec is None:
            raise BrowserError("Unknown error while getting the browser version.")
        return detect_browser_version(spec, Path(self.app_path), os_name=self._os)

    def set_app_path(self, path: str | Path) -> None:
        """Override the executable path for this browser instance."""
        self._custom_app_path = str(path)

    def set_local_path(self, path: str | Path) -> None:
        """Override the local user data or profile directory path for this browser instance."""
        self._custom_local_path = str(path)

    def _ensure_installed(self) -> None:
        if self._custom_local_path is not None and Path(self._custom_local_path).exists():
            return
        if not self.installed:
            raise BrowserError("The browser is not installed.")

    def _history_database(self, profile: str | None = None) -> tuple[Database, ProfileInfo]:
        self._ensure_installed()
        prof = self._resolve_profile(profile)
        filename = "History" if self._chromium else "places.sqlite"
        db_path = prof.path / filename
        temp_root = os.environ.get("TEMP") if self._os == "win32" else tempfile.gettempdir()
        return Database(path=db_path, bypass=True, to=temp_root), prof

    def open(self, port: int = 9222) -> bool:
        """Launch a new instance of the browser."""
        if not self.installed:
            raise BrowserError("The browser is not installed.")
        if self.running:
            raise BrowserError("The browser is already running. Please close it first.")
        try:
            args = (
                [self.app_path, f"--remote-debugging-port={int(port)}"]
                if self.dev_tools
                else [self.app_path]
            )
            subprocess.Popen(args)
            return True
        except Exception as exc:
            raise BrowserError("Error while opening the browser.") from exc

    def open_url(self, url: str) -> bool:
        """Open a URL in the browser."""
        if not self.installed:
            raise BrowserError("The browser is not installed.")
        try:
            subprocess.Popen([self.app_path, url])
            return True
        except Exception as exc:
            raise BrowserError("Error while opening the browser.") from exc

    def close(self) -> bool:
        """Terminate running processes of the browser."""
        if not self.installed:
            raise BrowserError("The browser is not installed.")
        if self._os == "win32":
            cmd = ["taskkill", "/f", "/im", self.process]
        else:
            target = self.name.lower() if self.name == "Chrome" else self.process
            cmd = ["pkill", "-f", target]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False)
            return proc.returncode == 0
        except Exception as exc:
            raise BrowserError("Unknown error while closing the browser.") from exc

    def session(self, profile: str | None = None) -> Session:
        """Return a Session reader for the browser's default or specified profile."""
        self._ensure_installed()
        prof = self._resolve_profile(profile)
        return Session(prof.path, self.fullname, engine=self._engine, profile=prof.name)

    def downloads(self, profile: str | None = None, **kwargs: Any) -> list[DownloadItem]:
        """Return downloaded items recorded by the browser."""
        db_history, prof = self._history_database(profile=profile)
        with db_history:
            rows = db_history.execute(Utilities.download_query(self._chromium, **kwargs))

        items: list[DownloadItem] = []
        for row in rows:
            total_bytes = int(row[0] or 0)
            file_path = str(row[1] or "")
            raw_start = row[2]
            raw_end = row[3]
            tab_url = str(row[4] or "")
            url = str(row[5] or "")
            if self._chromium:
                start_time = Utilities.webkit_to_date(raw_start)
                end_time = Utilities.webkit_to_date(raw_end)
            else:
                start_time = Utilities.unix_to_date(raw_start)
                end_time = Utilities.unix_to_date(raw_end)
            items.append(
                DownloadItem(
                    browser=self.fullname,
                    url=url,
                    path=file_path,
                    total_bytes=total_bytes,
                    start_time=start_time,
                    end_time=end_time,
                    tab_url=tab_url,
                    profile=prof.name,
                )
            )
        return items

    def history(
        self,
        profile: str | None = None,
        domain: str | None = None,
        **kwargs: Any,
    ) -> list[HistoryItem]:
        """Return browsing history entries from the browser."""
        db_history, prof = self._history_database(profile=profile)
        with db_history:
            rows = db_history.execute(Utilities.website_query(self._chromium, **kwargs))

        items: list[HistoryItem] = []
        for row in rows:
            url = str(row[0] or "")
            title = str(row[1] or "")
            visit_count = int(row[2] or 0)
            raw_visit = row[3]
            last_visit = (
                Utilities.webkit_to_date(raw_visit)
                if self._chromium
                else Utilities.unix_to_date(raw_visit)
            )
            entry = HistoryItem(
                browser=self.fullname,
                url=url,
                title=title,
                visit_count=visit_count,
                last_visit=last_visit,
                profile=prof.name,
            )
            if domain and not entry.is_from(domain):
                continue
            items.append(entry)
        return items

    def bookmarks(self, profile: str | None = None, **kwargs: Any) -> list[BookmarkItem]:
        """Return bookmarks stored in the browser profile."""
        self._ensure_installed()
        prof = self._resolve_profile(profile)
        if self._chromium:
            return read_chromium_bookmarks(
                prof.path,
                browser=self.fullname,
                profile=prof.name,
                limit=kwargs.get("limit"),
                offset=int(kwargs.get("offset") or 0),
            )
        temp_root = os.environ.get("TEMP") if self._os == "win32" else tempfile.gettempdir()
        return read_firefox_bookmarks(
            prof.path,
            browser=self.fullname,
            profile=prof.name,
            temp_dir=temp_root,
            **kwargs,
        )

    def tabs(self, port: int = 9222, timeout: float = 3.0) -> list[LiveTab]:
        """Return open page tabs exposed by the Chromium remote debugging port."""
        if not self.installed and self._custom_local_path is None:
            raise BrowserError("The browser is not installed.")
        if not self._chromium:
            raise BrowserError("Only chromium based browsers are supported.")
        if not self.dev_tools:
            raise BrowserError("The browser is not in dev tools mode. Please enable it.")

        endpoint = f"http://localhost:{int(port)}/json"
        try:
            with urllib.request.urlopen(endpoint, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8", errors="replace"))
        except Exception as exc:
            raise BrowserError("Error while getting the tabs.") from exc

        if not isinstance(data, list):
            return []
        return [
            LiveTab.from_cdp(self.fullname, tab_data)
            for tab_data in data
            if isinstance(tab_data, dict) and tab_data.get("type") == "page"
        ]

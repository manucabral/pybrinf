"""Browser session discovery and tab reconstruction for Chromium and Firefox."""

from __future__ import annotations

from pathlib import Path

from pybrinf.commands import (
    CommandTabNavigation,
    SetPinnedState,
    SetSelectedNavigationIndex,
    SetTabIndexInWindow,
    SetTabWindow,
    TabClosed,
)
from pybrinf.exceptions import SessionError
from pybrinf.models import SessionTab
from pybrinf.mozlz4 import parse_firefox_session
from pybrinf.parser import Parser

FIREFOX_SESSION_CANDIDATES: tuple[str, ...] = (
    "sessionstore-backups/recovery.jsonlz4",
    "sessionstore-backups/recovery.baklz4",
    "sessionstore-backups/previous.jsonlz4",
    "sessionstore.jsonlz4",
)


class Session:
    """Read open and recent tabs from a Chromium or Firefox profile session store."""

    def __init__(
        self,
        path: str | Path,
        browser: str,
        engine: str = "chromium",
        profile: str = "Default",
    ) -> None:
        self._profile_path = Path(path)
        self.browser = browser
        self.engine = engine.lower()
        self.profile = profile

        if self.engine == "firefox" or "firefox" in browser.lower():
            self.engine = "firefox"
            self._path = self._resolve_firefox_dir(self._profile_path)
        else:
            self._path = self._resolve_chromium_dir(self._profile_path)

    @staticmethod
    def _resolve_chromium_dir(profile_path: Path) -> Path:
        sessions_subdir = profile_path / "Sessions"
        if sessions_subdir.is_dir():
            return sessions_subdir
        if profile_path.is_dir() and any(
            child.name.startswith(("Session_", "Tabs_", "Current Session", "Current Tabs"))
            for child in profile_path.iterdir()
            if child.is_file()
        ):
            return profile_path
        raise SessionError("Sessions folder not found")

    @staticmethod
    def _resolve_firefox_dir(profile_path: Path) -> Path:
        if not profile_path.is_dir():
            raise SessionError("Sessions folder not found")
        backups = profile_path / "sessionstore-backups"
        if backups.is_dir() or (profile_path / "sessionstore.jsonlz4").is_file():
            return profile_path
        if any(
            child.suffix in (".jsonlz4", ".baklz4")
            for child in profile_path.iterdir()
            if child.is_file()
        ):
            return profile_path
        raise SessionError("Sessions folder not found")

    def _latest_chromium_file(self) -> Path:
        candidates = [
            entry
            for entry in self._path.iterdir()
            if entry.is_file()
            and (
                entry.name.startswith("Session_")
                or entry.name.startswith("Tabs_")
                or entry.name in ("Current Session", "Current Tabs", "Last Session", "Last Tabs")
            )
            and entry.stat().st_size >= 8
        ]
        if not candidates:
            raise SessionError("No Session files found")

        session_prefixed = [c for c in candidates if c.name.startswith("Session_")]
        pool = session_prefixed if session_prefixed else candidates
        pool.sort(key=lambda item: (item.stat().st_mtime_ns, item.name), reverse=True)
        return pool[0]

    def _latest_firefox_file(self) -> Path:
        for rel in FIREFOX_SESSION_CANDIDATES:
            candidate = self._profile_path / Path(rel)
            if candidate.is_file() and candidate.stat().st_size > 0:
                return candidate
        direct = sorted(
            (
                f
                for f in self._path.iterdir()
                if f.is_file() and f.suffix in (".jsonlz4", ".baklz4")
            ),
            key=lambda item: item.stat().st_mtime_ns,
            reverse=True,
        )
        if direct:
            return direct[0]
        raise SessionError("No Session files found")

    @property
    def filename(self) -> str:
        """Return the filename of the active session file."""
        if self.engine == "firefox":
            return self._latest_firefox_file().name
        return self._latest_chromium_file().name

    def _parse_chromium_tabs(self, include_closed: bool = False) -> list[SessionTab]:
        file_path = self._latest_chromium_file()
        parser = Parser(file_path)
        commands = parser.commands

        tab_navs = [
            cmd for cmd in commands if isinstance(cmd, CommandTabNavigation)
        ]
        if not tab_navs:
            return []

        window_by_tab: dict[int, int] = {}
        tab_index_in_win: dict[int, int] = {}
        selected_nav_by_tab: dict[int, int] = {}
        pinned_by_tab: dict[int, bool] = {}
        closed_tabs: set[int] = set()
        last_selected_tab_id: int | None = None

        for cmd in commands:
            if isinstance(cmd, SetTabWindow):
                window_by_tab[cmd.tab_id] = cmd.window_id
            elif isinstance(cmd, SetTabIndexInWindow):
                tab_index_in_win[cmd.tab_id] = cmd.index
            elif isinstance(cmd, SetSelectedNavigationIndex):
                selected_nav_by_tab[cmd.tab_id] = cmd.index
                last_selected_tab_id = cmd.tab_id
            elif isinstance(cmd, SetPinnedState):
                pinned_by_tab[cmd.tab_id] = cmd.pinned
            elif isinstance(cmd, TabClosed):
                closed_tabs.add(cmd.tab_id)
            elif isinstance(cmd, CommandTabNavigation):
                closed_tabs.discard(cmd.tab_id)

        navs_by_tab: dict[int, dict[int, CommandTabNavigation]] = {}
        latest_nav_by_tab: dict[int, CommandTabNavigation] = {}
        for nav in tab_navs:
            navs_by_tab.setdefault(nav.tab_id, {})[nav.index] = nav
            latest_nav_by_tab[nav.tab_id] = nav

        if last_selected_tab_id is None and tab_navs:
            last_selected_tab_id = tab_navs[-1].tab_id

        result: list[SessionTab] = []
        for tab_id, nav_map in navs_by_tab.items():
            is_closed = tab_id in closed_tabs
            if is_closed and not include_closed:
                continue
            target_nav_idx = selected_nav_by_tab.get(tab_id)
            chosen_nav = (
                nav_map.get(target_nav_idx)
                if target_nav_idx is not None and target_nav_idx in nav_map
                else latest_nav_by_tab[tab_id]
            )
            result.append(
                SessionTab(
                    browser=self.browser,
                    id=tab_id,
                    index=tab_index_in_win.get(tab_id, chosen_nav.index),
                    url=chosen_nav.url,
                    title=chosen_nav.title,
                    window_id=window_by_tab.get(tab_id, 0),
                    pinned=pinned_by_tab.get(tab_id, False),
                    closed=is_closed,
                    active=(tab_id == last_selected_tab_id and not is_closed),
                    profile=self.profile,
                )
            )

        if result and not any(t.active for t in result):
            for tab in result:
                if not tab.closed:
                    tab.active = True
                    break
        return result

    def tabs(self, include_closed: bool = False) -> list[SessionTab]:
        """Return all open (and optionally closed) tabs from the latest session file."""
        if self.engine == "firefox":
            return parse_firefox_session(
                self._latest_firefox_file(),
                browser=self.browser,
                profile=self.profile,
                include_closed=include_closed,
            )
        return self._parse_chromium_tabs(include_closed=include_closed)

    @property
    def current_tab(self) -> SessionTab:
        """Return the currently active tab from the latest session."""
        all_tabs = self.tabs(include_closed=False)
        for tab in all_tabs:
            if tab.active:
                return tab
        if all_tabs:
            return all_tabs[0]
        raise SessionError("No active tabs found in session")

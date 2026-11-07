"""Test suite helpers and fixtures for pybrinf."""

from __future__ import annotations

import json
import sqlite3
import struct
from contextlib import closing
from pathlib import Path

from pybrinf.commands import CommandType
from pybrinf.mozlz4 import compress_mozlz4
from pybrinf.parser import SNSS_SIGNATURE


def build_snss_navigation_command(
    tab_id: int,
    index: int,
    url: str,
    title: str,
) -> bytes:
    """Build a binary Chromium SNSS UpdateTabNavigation command record."""
    url_bytes = url.encode("utf-8")
    url_pad = (4 - (len(url_bytes) % 4)) % 4

    title_bytes = title.encode("utf-16-le")
    title_pad = (4 - (len(title_bytes) % 4)) % 4

    pickle_body = (
        struct.pack("<II", tab_id, index)
        + struct.pack("<I", len(url_bytes))
        + url_bytes
        + (b"\x00" * url_pad)
        + struct.pack("<I", len(title))
        + title_bytes
        + (b"\x00" * title_pad)
    )
    payload = struct.pack("<I", len(pickle_body)) + pickle_body
    cmd_size = 1 + len(payload)
    return struct.pack("<HB", cmd_size, CommandType.UpdateTabNavigation.value) + payload


def build_snss_selected_nav_command(tab_id: int, index: int) -> bytes:
    """Build a binary Chromium SNSS SetSelectedNavigationIndex command record."""
    payload = struct.pack("<II", tab_id, index)
    return struct.pack("<HB", 1 + len(payload), CommandType.SetSelectedNavigationIndex.value) + payload


def build_snss_pinned_command(tab_id: int, pinned: bool) -> bytes:
    """Build a binary Chromium SNSS SetPinnedState command record."""
    payload = struct.pack("<II", tab_id, 1 if pinned else 0)
    return struct.pack("<HB", 1 + len(payload), CommandType.SetPinnedState.value) + payload


def build_snss_closed_command(tab_id: int) -> bytes:
    """Build a binary Chromium SNSS TabClosed command record."""
    payload = struct.pack("<II", tab_id, 0)
    return struct.pack("<HB", 1 + len(payload), CommandType.TabClosed.value) + payload


def write_sample_snss_file(target: Path) -> Path:
    """Write a complete SNSS session file with multiple tabs and navigation commands."""
    target.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack("<II", SNSS_SIGNATURE, 1)
    records = b"".join(
        [
            # Tab 1: title length 6 ("GitHub" -> 12 UTF-16 bytes, multiple of 4)
            build_snss_navigation_command(1, 0, "https://github.com", "GitHub"),
            build_snss_pinned_command(1, True),
            # Tab 2: two navigations, odd UTF-16 byte length ("Python Docs" -> 11 chars -> 22 bytes)
            build_snss_navigation_command(2, 0, "https://docs.python.org/3/", "Python Docs"),
            build_snss_navigation_command(
                2, 1, "https://docs.python.org/3/library/sqlite3.html", "sqlite3"
            ),
            build_snss_selected_nav_command(2, 1),
            # Tab 3: opened and then closed
            build_snss_navigation_command(3, 0, "https://example.com/closed", "Closed Tab"),
            build_snss_closed_command(3),
            # Select Tab 2 as the active tab
            build_snss_selected_nav_command(2, 1),
        ]
    )
    target.write_bytes(header + records)
    return target


def create_chromium_profile(profile_dir: Path) -> Path:
    """Populate a Chromium profile directory with History SQLite, Bookmarks JSON and Sessions."""
    profile_dir.mkdir(parents=True, exist_ok=True)
    history_db = profile_dir / "History"
    with closing(sqlite3.connect(str(history_db))) as conn:
        conn.execute(
            """
            CREATE TABLE urls (
                id INTEGER PRIMARY KEY,
                url TEXT,
                title TEXT,
                visit_count INTEGER,
                last_visit_time INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE downloads (
                id INTEGER PRIMARY KEY,
                total_bytes INTEGER,
                current_path TEXT,
                target_path TEXT,
                start_time INTEGER,
                end_time INTEGER,
                tab_url TEXT,
                mime_type TEXT,
                state INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE downloads_url_chains (
                id INTEGER,
                chain_index INTEGER,
                url TEXT
            )
            """
        )
        conn.executemany(
            "INSERT INTO urls (id, url, title, visit_count, last_visit_time) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "https://github.com/manucabral/pybrinf", "pybrinf repo", 12, 13350000000000000),
                (2, "https://pypi.org/project/pybrinf/", "pybrinf PyPI", 4, 13350000100000000),
                (3, "https://docs.python.org/3/", "Python Documentation", 8, 13350000200000000),
            ],
        )
        conn.executemany(
            """
            INSERT INTO downloads (
                id, total_bytes, current_path, target_path, start_time, end_time, tab_url, mime_type, state
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    1,
                    1048576,
                    "/tmp/python-3.12.tar.xz",
                    "/tmp/python-3.12.tar.xz",
                    13350000050000000,
                    13350000060000000,
                    "https://www.python.org/downloads/",
                    "application/x-xz",
                    1,
                ),
                (
                    2,
                    2048,
                    "/tmp/notes.txt",
                    "/tmp/notes.txt",
                    13350000090000000,
                    13350000095000000,
                    "https://example.com/",
                    "text/plain",
                    1,
                ),
            ],
        )
        conn.executemany(
            "INSERT INTO downloads_url_chains (id, chain_index, url) VALUES (?, ?, ?)",
            [
                (1, 0, "https://www.python.org/ftp/python/3.12.0/Python-3.12.0.tar.xz"),
                (1, 1, "https://cdn.python.org/ftp/python/3.12.0/Python-3.12.0.tar.xz"),
                (2, 0, "https://example.com/notes.txt"),
            ],
        )
        conn.commit()

    bookmarks_payload = {
        "roots": {
            "bookmark_bar": {
                "name": "Bookmarks bar",
                "type": "folder",
                "children": [
                    {
                        "name": "Python",
                        "type": "url",
                        "url": "https://www.python.org/",
                        "date_added": "13350000010000000",
                    },
                    {
                        "name": "Dev",
                        "type": "folder",
                        "children": [
                            {
                                "name": "GitHub",
                                "type": "url",
                                "url": "https://github.com/",
                                "date_added": "13350000020000000",
                            }
                        ],
                    },
                ],
            }
        }
    }
    (profile_dir / "Bookmarks").write_text(json.dumps(bookmarks_payload), encoding="utf-8")
    write_sample_snss_file(profile_dir / "Sessions" / "Session_13350000999999999")
    return profile_dir


def create_firefox_root(firefox_root: Path) -> Path:
    """Populate a Firefox root directory with profiles.ini, places.sqlite and recovery.jsonlz4."""
    profile_dir = firefox_root / "Profiles" / "abcd1234.default-release"
    profile_dir.mkdir(parents=True, exist_ok=True)
    ini_content = (
        "[Install4F96D1932A9F858E]\n"
        "Default=Profiles/abcd1234.default-release\n"
        "Locked=1\n\n"
        "[Profile0]\n"
        "Name=default-release\n"
        "IsRelative=1\n"
        "Path=Profiles/abcd1234.default-release\n"
        "Default=1\n"
    )
    (firefox_root / "profiles.ini").write_text(ini_content, encoding="utf-8")

    places_db = profile_dir / "places.sqlite"
    with closing(sqlite3.connect(str(places_db))) as conn:
        conn.execute(
            """
            CREATE TABLE moz_places (
                id INTEGER PRIMARY KEY,
                url TEXT,
                title TEXT,
                visit_count INTEGER,
                last_visit_date INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE moz_annos (
                id INTEGER PRIMARY KEY,
                place_id INTEGER,
                content TEXT,
                dateAdded INTEGER,
                lastModified INTEGER
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE moz_bookmarks (
                id INTEGER PRIMARY KEY,
                type INTEGER,
                fk INTEGER,
                parent INTEGER,
                title TEXT,
                dateAdded INTEGER
            )
            """
        )
        conn.executemany(
            "INSERT INTO moz_places (id, url, title, visit_count, last_visit_date) VALUES (?, ?, ?, ?, ?)",
            [
                (1, "https://mozilla.org/en-US/", "Mozilla", 5, 1700000000000000),
                (2, "https://developer.mozilla.org/", "MDN Web Docs", 15, 1700000500000000),
            ],
        )
        conn.executemany(
            "INSERT INTO moz_annos (id, place_id, content, dateAdded, lastModified) VALUES (?, ?, ?, ?, ?)",
            [
                (1, 1, "file:///tmp/firefox-installer.exe", 1700000100000000, 1700000200000000),
            ],
        )
        conn.executemany(
            "INSERT INTO moz_bookmarks (id, type, fk, parent, title, dateAdded) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, 2, None, 0, "Bookmarks Menu", 1700000000000000),
                (2, 1, 2, 1, "MDN Reference", 1700000300000000),
            ],
        )
        conn.commit()

    session_payload = {
        "selectedWindow": 1,
        "windows": [
            {
                "selected": 2,
                "tabs": [
                    {
                        "entries": [{"url": "https://mozilla.org/", "title": "Internet for people"}],
                        "index": 1,
                        "pinned": True,
                    },
                    {
                        "entries": [
                            {"url": "https://developer.mozilla.org/", "title": "MDN"},
                            {"url": "https://developer.mozilla.org/en-US/docs/Web", "title": "Web Docs"},
                        ],
                        "index": 2,
                        "pinned": False,
                    },
                ],
                "_closedTabs": [
                    {
                        "title": "Closed Firefox Tab",
                        "state": {
                            "entries": [{"url": "https://addons.mozilla.org/", "title": "Add-ons"}],
                            "pinned": False,
                        },
                    }
                ],
            }
        ],
    }
    session_dir = profile_dir / "sessionstore-backups"
    session_dir.mkdir(parents=True, exist_ok=True)
    compressed = compress_mozlz4(json.dumps(session_payload).encode("utf-8"))
    (session_dir / "recovery.jsonlz4").write_bytes(compressed)
    return profile_dir

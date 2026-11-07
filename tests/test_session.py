"""Offline unit tests for Chromium SNSS and Firefox mozLz4 sessions."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pybrinf.exceptions import ParserError, SessionError
from pybrinf.models import SessionTab
from pybrinf.mozlz4 import compress_mozlz4, decompress_mozlz4
from pybrinf.parser import Parser
from pybrinf.session import Session
from tests import create_chromium_profile, create_firefox_root


class TestSession(unittest.TestCase):
    """Test Session and Parser implementations on synthetic binary session files."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="pybrinf_test_session_")
        self.root = Path(self._tmp.name)
        self.chrome_profile = create_chromium_profile(self.root / "Chrome" / "Default")
        self.firefox_profile = create_firefox_root(self.root / "Firefox")

        self.chrome_session = Session(
            self.chrome_profile,
            "Google Chrome",
            engine="chromium",
            profile="Default",
        )
        self.firefox_session = Session(
            self.firefox_profile,
            "Mozilla Firefox",
            engine="firefox",
            profile="default-release",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_chromium_session_filename_and_tabs(self) -> None:
        self.assertTrue(self.chrome_session.filename.startswith("Session_"))
        tabs = self.chrome_session.tabs()
        self.assertEqual(len(tabs), 2)
        self.assertIsInstance(tabs[0], SessionTab)

        # Tab 1 has an even-byte UTF-16 title ("GitHub" = 12 bytes) and is pinned
        self.assertEqual(tabs[0].id, 1)
        self.assertEqual(tabs[0].title, "GitHub")
        self.assertEqual(tabs[0].url, "https://github.com")
        self.assertTrue(tabs[0].pinned)
        self.assertFalse(tabs[0].active)

        # Tab 2 is the active tab at navigation index 1
        self.assertEqual(tabs[1].id, 2)
        self.assertEqual(tabs[1].title, "sqlite3")
        self.assertEqual(
            tabs[1].url,
            "https://docs.python.org/3/library/sqlite3.html",
        )
        self.assertTrue(tabs[1].active)

    def test_chromium_current_tab_and_closed_tabs(self) -> None:
        current = self.chrome_session.current_tab
        self.assertIsInstance(current, SessionTab)
        self.assertEqual(current.id, 2)
        self.assertTrue(current.is_active)

        all_tabs = self.chrome_session.tabs(include_closed=True)
        self.assertEqual(len(all_tabs), 3)
        closed_tab = next(t for t in all_tabs if t.id == 3)
        self.assertTrue(closed_tab.closed)

    def test_firefox_mozlz4_session_tabs(self) -> None:
        self.assertEqual(self.firefox_session.filename, "recovery.jsonlz4")
        tabs = self.firefox_session.tabs()
        self.assertEqual(len(tabs), 2)
        self.assertTrue(tabs[0].pinned)
        self.assertEqual(tabs[0].url, "https://mozilla.org/")
        self.assertTrue(tabs[1].active)
        self.assertEqual(tabs[1].url, "https://developer.mozilla.org/en-US/docs/Web")

        with_closed = self.firefox_session.tabs(include_closed=True)
        self.assertEqual(len(with_closed), 3)
        self.assertTrue(with_closed[2].closed)

    def test_mozlz4_round_trip_and_invalid_header(self) -> None:
        raw = b'{"windows": []}'
        packed = compress_mozlz4(raw)
        self.assertEqual(decompress_mozlz4(packed), raw)
        with self.assertRaises(ParserError):
            decompress_mozlz4(b"not_mozlz4_data")

    def test_invalid_snss_raises_parser_error(self) -> None:
        bad_file = self.root / "corrupt.snss"
        bad_file.write_bytes(b"BAD!0000")
        with self.assertRaises(ParserError):
            _ = Parser(bad_file).commands

    def test_missing_session_folder_raises_session_error(self) -> None:
        with self.assertRaises(SessionError):
            Session(self.root / "empty_folder", "Google Chrome")


if __name__ == "__main__":
    unittest.main()

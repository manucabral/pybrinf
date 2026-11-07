"""Offline unit tests for the Browser class across Chromium and Firefox."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from pybrinf.__main__ import Brinf
from pybrinf.exceptions import BrowserError
from pybrinf.models import BookmarkItem, Downloaded, History, LiveTab
from pybrinf.session import Session
from tests import create_chromium_profile, create_firefox_root


class TestBrowser(unittest.TestCase):
    """Test Browser methods using temporary synthetic profiles."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="pybrinf_test_browser_")
        self.root = Path(self._tmp.name)

        self.chrome_exe = self.root / "Chrome" / "Application" / "chrome.exe"
        self.chrome_exe.parent.mkdir(parents=True, exist_ok=True)
        self.chrome_exe.write_bytes(b"MZ")
        (self.chrome_exe.parent / "124.0.6367.118").mkdir()

        self.chrome_user_data = self.root / "ChromeUserData"
        create_chromium_profile(self.chrome_user_data / "Default")
        create_chromium_profile(self.chrome_user_data / "Profile 1")

        self.firefox_exe = self.root / "Firefox" / "firefox.exe"
        self.firefox_exe.parent.mkdir(parents=True, exist_ok=True)
        self.firefox_exe.write_bytes(b"MZ")
        self.firefox_data = self.root / "FirefoxData"
        create_firefox_root(self.firefox_data)

        self.brinf = Brinf(auto_init=True, os_name="win32")
        self.browser = self.brinf.browser("chrome")
        self.browser.set_app_path(self.chrome_exe)
        self.browser.set_local_path(self.chrome_user_data)

        self.firefox = self.brinf.browser("firefox")
        self.firefox.set_app_path(self.firefox_exe)
        self.firefox.set_local_path(self.firefox_data)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_browser_metadata_and_installation(self) -> None:
        self.assertEqual(self.browser.name, "Chrome")
        self.assertEqual(self.browser.fullname, "Google Chrome")
        self.assertTrue(self.browser.installed)
        self.assertEqual(self.browser.version, "124.0.6367.118")
        self.assertTrue(self.browser.path.endswith("Default"))

    def test_browser_not_installed(self) -> None:
        missing = self.brinf.browser("brave")
        missing.set_app_path(self.root / "nonexistent" / "brave.exe")
        self.assertFalse(missing.installed)
        with self.assertRaises(BrowserError):
            _ = missing.version

    def test_discover_multiple_profiles(self) -> None:
        profiles = self.browser.profiles()
        names = [p.name for p in profiles]
        self.assertIn("Default", names)
        self.assertIn("Profile 1", names)

    def test_chromium_history_and_domain_filter(self) -> None:
        history = self.browser.history(limit=2)
        self.assertEqual(len(history), 2)
        self.assertIsInstance(history[0], History)
        self.assertEqual(history[0].url, "https://docs.python.org/3/")
        self.assertEqual(history[0].domain, "docs.python.org")

        gh_only = self.browser.history(domain="github.com")
        self.assertEqual(len(gh_only), 1)
        self.assertTrue(gh_only[0].is_from("github.com"))

    def test_chromium_downloads_deduplicates_redirect_chain(self) -> None:
        downloads = self.browser.downloads(limit=2)
        self.assertEqual(len(downloads), 2)
        self.assertIsInstance(downloads[0], Downloaded)
        self.assertEqual(downloads[0].bytes, 2048)

    def test_firefox_history_downloads_and_bookmarks(self) -> None:
        history = self.firefox.history()
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0].url, "https://developer.mozilla.org/")
        self.assertEqual(history[0].last_visit.year, 2023)

        downloads = self.firefox.downloads()
        self.assertEqual(len(downloads), 1)
        self.assertEqual(downloads[0].start_time.year, 2023)
        self.assertEqual(downloads[0].end_time.year, 2023)

        bookmarks = self.firefox.bookmarks()
        self.assertEqual(len(bookmarks), 1)
        self.assertIsInstance(bookmarks[0], BookmarkItem)
        self.assertEqual(bookmarks[0].title, "MDN Reference")
        self.assertEqual(bookmarks[0].folder, "Bookmarks Menu")

    def test_chromium_bookmarks(self) -> None:
        bookmarks = self.browser.bookmarks()
        self.assertEqual(len(bookmarks), 2)
        self.assertEqual(bookmarks[0].title, "GitHub")
        self.assertEqual(bookmarks[0].folder, "Bookmarks bar/Dev")

    def test_session_returns_session_instance(self) -> None:
        self.assertIsInstance(self.browser.session(), Session)
        self.assertIsInstance(self.firefox.session(), Session)

    def test_devtools_tabs_and_validation(self) -> None:
        with self.assertRaises(BrowserError):
            self.firefox.dev_tools = True
        with self.assertRaises(TypeError):
            self.browser.dev_tools = "yes"  # type: ignore[assignment]

        self.browser.dev_tools = True
        cdp_payload = [
            {
                "id": "tab-1",
                "type": "page",
                "title": "PyBrinf Docs",
                "url": "https://github.com/manucabral/pybrinf",
            },
            {
                "id": "worker-1",
                "type": "service_worker",
                "title": "SW",
                "url": "https://github.com/sw.js",
            },
        ]
        fake_response = MagicMock()
        fake_response.__enter__.return_value = io.BytesIO(json.dumps(cdp_payload).encode("utf-8"))
        with patch("urllib.request.urlopen", return_value=fake_response):
            tabs = self.browser.tabs()
        self.assertEqual(len(tabs), 1)
        self.assertIsInstance(tabs[0], LiveTab)
        self.assertEqual(tabs[0].title, "PyBrinf Docs")


if __name__ == "__main__":
    unittest.main()

"""Offline unit tests for the Brinf coordinator class."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pybrinf.__main__ import Brinf
from pybrinf.browser import Browser
from pybrinf.exceptions import BrinfError, BrowserError
from pybrinf.models import Downloaded, History
from tests import create_chromium_profile, create_firefox_root


class TestBrinf(unittest.TestCase):
    """Test Brinf discovery, exclusion filters and multi-browser aggregation."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="pybrinf_test_main_")
        self.root = Path(self._tmp.name)

        self.chrome_profile = create_chromium_profile(self.root / "ChromeData" / "Default")
        self.firefox_profile = create_firefox_root(self.root / "FirefoxData")

        self.chrome_exe = self.root / "chrome.exe"
        self.chrome_exe.write_bytes(b"MZ")
        self.firefox_exe = self.root / "firefox.exe"
        self.firefox_exe.write_bytes(b"MZ")

        self.brinf = Brinf(auto_init=True, os_name="win32")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_get_browser_and_invalid_browser(self) -> None:
        browser = self.brinf.browser("chrome")
        self.assertIsInstance(browser, Browser)
        self.assertEqual(browser.name, "Chrome")

        with self.assertRaises(BrowserError):
            self.brinf.browser("chrofox")

    def test_reset_requires_reinit(self) -> None:
        self.brinf.reset()
        with self.assertRaises(BrinfError):
            _ = self.brinf.default_browser
        with self.assertRaises(BrinfError):
            self.brinf.installed_browsers()
        with self.assertRaises(BrinfError):
            self.brinf.history()

    def test_default_browser_with_mocked_detector(self) -> None:
        from pybrinf.browsers import get_browser_spec

        chrome_spec = get_browser_spec("chrome")
        with patch("pybrinf.__main__.detect_default_browser_spec", return_value=chrome_spec):
            self.brinf.init()
            default = self.brinf.default_browser
            self.assertEqual(default.name, "Chrome")

    def test_installed_browsers_string_and_list_exclude(self) -> None:
        chrome = self.brinf.browser("chrome")
        chrome.set_app_path(self.chrome_exe)
        chrome.set_local_path(self.root / "ChromeData")

        firefox = self.brinf.browser("firefox")
        firefox.set_app_path(self.firefox_exe)
        firefox.set_local_path(self.root / "FirefoxData")

        def fake_from_spec(spec, os_name=None):
            if spec.key == "chrome":
                return chrome
            if spec.key == "firefox":
                return firefox
            b = Browser(os_name, **spec.to_legacy_dict())
            b.set_app_path(self.root / "missing" / f"{spec.key}.exe")
            return b

        with patch.object(Browser, "from_spec", side_effect=fake_from_spec):
            installed = self.brinf.installed_browsers()
            self.assertEqual([b.name for b in installed], ["Chrome", "Firefox"])

            # Passing a string 'chrome' must exclude only Chrome, not letters c-h-r-o-m-e
            without_chrome = self.brinf.installed_browsers(exclude="chrome")
            self.assertEqual([b.name for b in without_chrome], ["Firefox"])

            history = self.brinf.history(limit=2)
            self.assertIsInstance(history[0], History)
            self.assertEqual(len(history), 4)

            downloads = self.brinf.downloads(limit=1)
            self.assertIsInstance(downloads[0], Downloaded)
            self.assertEqual(len(downloads), 2)

            bookmarks = self.brinf.bookmarks()
            self.assertEqual(len(bookmarks), 3)

    def test_supported_browsers(self) -> None:
        browsers = self.brinf.supported_browsers
        self.assertIsInstance(browsers, list)
        self.assertIn("chrome", browsers)
        self.assertIn("firefox", browsers)


if __name__ == "__main__":
    unittest.main()

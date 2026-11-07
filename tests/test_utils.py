"""Tests for Utilities helpers."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from pybrinf.exceptions import BrowserError
from pybrinf.utilities import Utilities


class TestUtilities(unittest.TestCase):
    """Unit tests for query building, browser lookup and timestamp conversion."""

    def setUp(self) -> None:
        self.utilities = Utilities()

    def test_get_browser_data(self) -> None:
        browser = self.utilities.get_browser_data("chrome")
        self.assertIsInstance(browser, dict)
        self.assertEqual(browser["name"], "Chrome")

    def test_get_browser_data_unsupported(self) -> None:
        with self.assertRaises(BrowserError):
            self.utilities.get_browser_data("unknown-browser")

    def test_get_website_query(self) -> None:
        query = self.utilities.website_query(True, limit=10, offset=0)
        self.assertIn("LIMIT 10", query)
        self.assertIn("OFFSET 0", query)

    def test_get_download_query(self) -> None:
        query = self.utilities.download_query(True, limit=10, offset=0)
        self.assertIn("LIMIT 10", query)
        self.assertIn("OFFSET 0", query)

    def test_set_filter_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValueError):
            self.utilities.website_query(True, limit="10; DROP TABLE urls")
        with self.assertRaises(ValueError):
            self.utilities.website_query(True, offset=-5)

    def test_date_to_int(self) -> None:
        date = self.utilities.date_to_int(datetime.now(tz=timezone.utc))
        self.assertIsInstance(date, int)
        self.assertEqual(self.utilities.date_to_int(None), 0)

    def test_wrong_date_to_int(self) -> None:
        with self.assertRaises(AttributeError):
            self.utilities.date_to_int("not a datetime")  # type: ignore[arg-type]

    def test_webkit_and_unix_timestamp_conversion(self) -> None:
        webkit_dt = self.utilities.webkit_to_date(13350000000000000)
        self.assertEqual(webkit_dt.tzinfo, timezone.utc)
        self.assertGreater(webkit_dt.year, 2020)

        unix_dt = self.utilities.unix_to_date(1700000000000000)
        self.assertEqual(unix_dt.tzinfo, timezone.utc)
        self.assertEqual(unix_dt.year, 2023)


if __name__ == "__main__":
    unittest.main()

"""Tests for SQLite WAL copying, JSON/CSV exports and optional pandas/pyarrow extras."""

from __future__ import annotations

import builtins
import csv
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pybrinf.database import Database
from pybrinf.exceptions import DatabaseError
from pybrinf.export import (
    export_csv,
    export_json,
    read_parquet,
    save_parquet,
    to_dataframe,
    to_records,
)
from pybrinf.models import HistoryItem
from pybrinf.utilities import Utilities


class TestDatabaseAndExports(unittest.TestCase):
    """Verify WAL-aware SQLite copies and export formats with and without optional extras."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="pybrinf_test_export_")
        self.root = Path(self._tmp.name)
        self.sample_items = [
            HistoryItem(
                browser="Google Chrome",
                url="https://github.com/manucabral/pybrinf",
                title="pybrinf",
                visit_count=10,
                last_visit=Utilities.webkit_to_date(13350000000000000),
                profile="Default",
            ),
            HistoryItem(
                browser="Mozilla Firefox",
                url="https://docs.python.org/3/",
                title="Python Docs",
                visit_count=5,
                last_visit=Utilities.unix_to_date(1700000000000000),
                profile="default-release",
            ),
        ]

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_database_copies_wal_and_cleans_up_temp_dir(self) -> None:
        db_file = self.root / "History"
        conn = sqlite3.connect(str(db_file))
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE urls (url TEXT, visit_count INTEGER)")
        conn.execute("INSERT INTO urls VALUES ('https://example.org', 3)")
        conn.commit()

        # Keep the WAL connection open while Database copies and queries it
        try:
            with Database(path=db_file, bypass=True, to=self.root) as db:
                temp_copy = Path(db.path)
                self.assertTrue(temp_copy.is_file())
                self.assertNotEqual(temp_copy, db_file)
                rows = db.execute("SELECT url, visit_count FROM urls WHERE visit_count >= ?", (1,))
                self.assertEqual(rows, [("https://example.org", 3)])
            self.assertFalse(temp_copy.exists())
        finally:
            conn.close()

    def test_database_missing_file_raises_database_error(self) -> None:
        with self.assertRaises(DatabaseError):
            Database(path=self.root / "missing.sqlite", bypass=True, to=self.root)

    def test_export_json_and_csv(self) -> None:
        json_path = export_json(self.sample_items, self.root / "out" / "history.json")
        loaded = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded[0]["domain"], "github.com")

        csv_path = export_csv(self.sample_items, self.root / "out" / "history.csv")
        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["browser"], "Mozilla Firefox")

    def test_optional_dependencies_blocked_raise_clear_import_error(self) -> None:
        real_import = builtins.__import__

        def block_optional(name, *args, **kwargs):
            if name in ("pandas", "pyarrow", "pyarrow.parquet"):
                raise ImportError(f"Blocked optional import: {name}")
            return real_import(name, *args, **kwargs)

        with patch.dict(sys.modules, {"pandas": None, "pyarrow": None, "pyarrow.parquet": None}):
            with patch("builtins.__import__", side_effect=block_optional):
                # Base to_records / export_json must still work when pandas/pyarrow are absent
                records = to_records(self.sample_items)
                self.assertEqual(len(records), 2)

                with self.assertRaises(ImportError) as ctx_pd:
                    to_dataframe(self.sample_items)
                self.assertIn("pybrinf[pandas]", str(ctx_pd.exception))

                with self.assertRaises(ImportError) as ctx_pa:
                    save_parquet(self.sample_items, self.root / "snap.parquet")
                self.assertIn("pybrinf[parquet]", str(ctx_pa.exception))

                with self.assertRaises(ImportError) as ctx_pa_read:
                    read_parquet(self.root / "snap.parquet")
                self.assertIn("pybrinf[parquet]", str(ctx_pa_read.exception))

    def test_dataframe_and_parquet_round_trip_when_installed(self) -> None:
        try:
            import pandas  # noqa: F401
        except ImportError:
            pass
        else:
            df = to_dataframe(self.sample_items)
            self.assertEqual(len(df), 2)
            self.assertIn("url", df.columns)

        try:
            import pyarrow  # noqa: F401
        except ImportError:
            pass
        else:
            parquet_path = save_parquet(self.sample_items, self.root / "out" / "history.parquet")
            self.assertTrue(parquet_path.is_file())
            rows = read_parquet(parquet_path)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["url"], "https://github.com/manucabral/pybrinf")


if __name__ == "__main__":
    unittest.main()

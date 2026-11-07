"""SQLite connection and temporary WAL-aware copy management."""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
from collections.abc import Sequence
from pathlib import Path
from types import TracebackType
from typing import Any

from pybrinf.exceptions import DatabaseError


class Database:
    """Connect to a browser SQLite database using an isolated temporary copy when requested."""

    def __init__(self, path: str | Path, **kwargs: Any) -> None:
        self._source_path = Path(path)
        self._bypass = bool(kwargs.get("bypass", False))
        self._temp_root = kwargs.get("to")
        self._temp_dir: Path | None = None
        self._conn: sqlite3.Connection | None = None
        self._cursor: sqlite3.Cursor | None = None

        if self._bypass:
            self._path = self._copy_to_temp(self._source_path, self._temp_root)
        else:
            self._path = self._source_path

    @property
    def path(self) -> str:
        """Return the active filesystem path of the SQLite database."""
        return str(self._path)

    @property
    def connected(self) -> bool:
        """Return True when the SQLite connection is currently open."""
        return self._conn is not None

    def _copy_to_temp(self, from_path: Path, to_root: str | Path | None) -> Path:
        """Copy the SQLite database and any WAL/SHM sidecar files into an isolated temp folder."""
        if not from_path.is_file():
            raise DatabaseError(f"Cannot copy the database: {from_path} does not exist")
        try:
            base_dir = str(to_root) if to_root else None
            temp_dir = Path(tempfile.mkdtemp(prefix="pybrinf_db_", dir=base_dir))
            self._temp_dir = temp_dir
            target = temp_dir / from_path.name
            shutil.copy2(from_path, target)
            for suffix in ("-wal", "-shm"):
                sidecar = from_path.with_name(from_path.name + suffix)
                if sidecar.is_file():
                    shutil.copy2(sidecar, temp_dir / sidecar.name)
            return target
        except Exception as exc:
            self._cleanup_temp()
            raise DatabaseError("Cannot copy the database") from exc

    def _cleanup_temp(self) -> None:
        """Remove temporary database copies from disk."""
        if self._temp_dir is not None and self._temp_dir.exists():
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None
        elif self._bypass and self._path.exists() and self._path != self._source_path:
            try:
                self._path.unlink()
            except OSError:
                pass

    def connect(self) -> None:
        """Open a SQLite connection to the database."""
        if self.connected:
            raise DatabaseError("Database is already connected")
        if not self._path.exists():
            raise DatabaseError(f"Database file not found: {self._path}")
        try:
            self._conn = sqlite3.connect(str(self._path))
            self._cursor = self._conn.cursor()
        except Exception as exc:
            raise DatabaseError("Cannot connect to the database") from exc

    def execute(self, query: str, params: Sequence[Any] = ()) -> list[tuple[Any, ...]]:
        """Execute a SQL query with optional bound parameters and return all rows."""
        if not self.connected or self._cursor is None:
            raise DatabaseError("Database is not connected")
        try:
            self._cursor.execute(query, tuple(params))
            return self._cursor.fetchall()
        except Exception as exc:
            raise DatabaseError("Cannot execute the query") from exc

    def close(self) -> None:
        """Close the SQLite connection and delete temporary copies."""
        if self._conn is not None:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass
            self._conn = None
            self._cursor = None
        self._cleanup_temp()

    def __enter__(self) -> Database:
        if not self.connected:
            self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

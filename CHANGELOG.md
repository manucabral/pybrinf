# Changelog

## [0.1.0] - 2026-11-07

### Added

- Cross-platform browser, executable and multi-profile discovery across Windows, Linux and macOS for Chrome, Firefox, Edge, Brave, Opera, Vivaldi, Yandex, Chromium and Arc.
- Pure-Python Firefox `mozLz4` session reader (`pybrinf.mozlz4`) supporting `recovery.jsonlz4`, `previous.jsonlz4` and `sessionstore.jsonlz4` without external dependencies.
- Bookmark extraction (`Browser.bookmarks`, `Brinf.bookmarks`) for Chromium `Bookmarks` JSON files and Firefox `places.sqlite` databases.
- Export helpers (`to_records`, `export_json`, `export_csv`, `to_dataframe`, `save_parquet`, `read_parquet`) with lazy imports for optional `pandas` and `pyarrow` extras.
- `Browser.profiles()` method returning `ProfileInfo` metadata and profile-scoped `history()`, `downloads()`, `bookmarks()` and `session()` queries.
- Offline unit test suite covering SQLite WAL copies, binary `SNSS` commands, `mozLz4` decompression, registry/process discovery and export formats.
- `pyproject.toml` build configuration, Ruff linting (`FA102`) and GitHub Actions wheel installation checks across Python 3.9–3.13.

### Changed

- `Brinf()` initializes automatically by default while preserving `brinf.init()` and `brinf.reset()` for existing callers.
- Replaced `History`, `Downloaded`, `SessionTab` and `Tab` classes with typed dataclasses in `pybrinf.models` (`pybrinf.item` re-exports all models for compatibility).
- Replaced deprecated `datetime.utcfromtimestamp` and Windows `WMIC` process queries with timezone-aware UTC datetimes and `tasklist`/`pgrep`.
- `Database` copies SQLite files along with `-wal` and `-shm` sidecar files into isolated temporary directories and supports context manager cleanup.

### Fixed

- Fixed `Reader.string16` decoding in Chromium `SNSS` session files so UTF-16LE titles of any byte length decode properly with 4-byte Pickle alignment.
- Fixed `Brinf.installed_browsers(exclude=...)` when `exclude` is passed as a string so the browser name is not split into single characters.
- Fixed `DownloadItem` timestamp conversion for Firefox downloads where `end_time` was previously overwritten with a WebKit epoch calculation.
- Fixed Windows registry access in `Register.openkey` to use `winreg.KEY_READ` instead of `winreg.KEY_ALL_ACCESS`.
- Fixed pinned tab state tracking in `Session` when multiple tabs are pinned or unpinned in the same session file.

### Removed

- Removed unfinished `pybrinf/file.py` module and `.pylintrc` configuration.

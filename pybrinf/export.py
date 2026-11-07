"""Data serialization and optional DataFrame/Parquet export helpers."""

from __future__ import annotations

import csv
import dataclasses
import importlib
import json
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

from pybrinf.exceptions import FileError


def _normalize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    return value


def to_records(items: Iterable[Any]) -> list[dict[str, Any]]:
    """Convert an iterable of pybrinf items, dataclasses or mappings into plain dictionaries."""
    records: list[dict[str, Any]] = []
    for item in items:
        if hasattr(item, "to_dict") and callable(item.to_dict):
            raw = item.to_dict()
        elif dataclasses.is_dataclass(item) and not isinstance(item, type):
            raw = dataclasses.asdict(item)
        elif isinstance(item, dict):
            raw = dict(item)
        else:
            raise TypeError(f"Unsupported item type for export: {type(item)!r}")
        records.append({str(k): _normalize_value(v) for k, v in raw.items()})
    return records


def export_json(items: Iterable[Any], path: str | Path, indent: int = 2) -> Path:
    """Write items to a UTF-8 JSON file and return the output path."""
    target = Path(path)
    records = to_records(items)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(records, indent=indent, ensure_ascii=False)
        target.write_text(payload, encoding="utf-8")
    except Exception as exc:
        raise FileError(f"Error while writing JSON file: {target}") from exc
    return target


def export_csv(items: Iterable[Any], path: str | Path) -> Path:
    """Write items to a UTF-8 CSV file and return the output path."""
    target = Path(path)
    records = to_records(items)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="") as handle:
            if not records:
                return target
            fieldnames = list(records[0].keys())
            writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
    except Exception as exc:
        raise FileError(f"Error while writing CSV file: {target}") from exc
    return target


def to_dataframe(items: Iterable[Any]) -> Any:
    """Convert items into a pandas.DataFrame (requires pybrinf[pandas])."""
    try:
        pd = importlib.import_module("pandas")
    except ImportError as exc:
        raise ImportError(
            'pandas is required for DataFrame export. Install it with: pip install "pybrinf[pandas]"'
        ) from exc
    records = to_records(items)
    return pd.DataFrame.from_records(records)


def save_parquet(items: Iterable[Any], path: str | Path) -> Path:
    """Save items to a Parquet file using PyArrow without requiring pandas."""
    try:
        pa = importlib.import_module("pyarrow")
        pq = importlib.import_module("pyarrow.parquet")
    except ImportError as exc:
        raise ImportError(
            'pyarrow is required for Parquet export. Install it with: pip install "pybrinf[parquet]"'
        ) from exc

    target = Path(path)
    records = to_records(items)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        table = pa.Table.from_pylist(records)
        pq.write_table(table, str(target))
    except Exception as exc:
        raise FileError(f"Error while writing Parquet file: {target}") from exc
    return target


def read_parquet(path: str | Path) -> list[dict[str, Any]]:
    """Read a Parquet file into a list of dictionaries using PyArrow without pandas."""
    try:
        pq = importlib.import_module("pyarrow.parquet")
    except ImportError as exc:
        raise ImportError(
            'pyarrow is required for Parquet import. Install it with: pip install "pybrinf[parquet]"'
        ) from exc

    target = Path(path)
    if not target.is_file():
        raise FileError(f"Parquet file not found: {target}")
    try:
        table = pq.read_table(str(target))
        return list(table.to_pylist())
    except Exception as exc:
        raise FileError(f"Error while reading Parquet file: {target}") from exc

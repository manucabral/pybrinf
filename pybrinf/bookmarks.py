"""Bookmark extraction for Chromium JSON files and Firefox places.sqlite databases."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pybrinf.database import Database
from pybrinf.models import BookmarkItem
from pybrinf.utilities import Utilities


def _walk_chromium_node(
    node: dict[str, Any],
    browser: str,
    profile: str,
    folder_trail: str,
    out: list[BookmarkItem],
) -> None:
    node_type = str(node.get("type") or "")
    node_name = str(node.get("name") or "")

    if node_type == "url":
        url = str(node.get("url") or "")
        if not url:
            return
        raw_date = node.get("date_added")
        date_added = None
        if raw_date is not None:
            try:
                date_added = Utilities.webkit_to_date(int(raw_date))
            except (ValueError, TypeError):
                date_added = None
        out.append(
            BookmarkItem(
                browser=browser,
                title=node_name,
                url=url,
                folder=folder_trail,
                date_added=date_added,
                profile=profile,
            )
        )
        return

    children = node.get("children")
    if isinstance(children, list):
        next_folder = (
            f"{folder_trail}/{node_name}"
            if folder_trail and node_name
            else (node_name or folder_trail)
        )
        for child in children:
            if isinstance(child, dict):
                _walk_chromium_node(child, browser, profile, next_folder, out)


def read_chromium_bookmarks(
    profile_path: str | Path,
    browser: str,
    profile: str = "Default",
    limit: int | None = None,
    offset: int = 0,
) -> list[BookmarkItem]:
    """Parse the Chromium Bookmarks JSON file inside a profile directory."""
    bookmarks_file = Path(profile_path) / "Bookmarks"
    if not bookmarks_file.is_file():
        return []
    try:
        payload = json.loads(bookmarks_file.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return []
    if not isinstance(payload, dict):
        return []

    roots = payload.get("roots")
    if not isinstance(roots, dict):
        return []

    items: list[BookmarkItem] = []
    for root_key, root_node in roots.items():
        if isinstance(root_node, dict):
            folder_name = str(root_node.get("name") or root_key)
            children = root_node.get("children")
            if isinstance(children, list):
                for child in children:
                    if isinstance(child, dict):
                        _walk_chromium_node(child, browser, profile, folder_name, items)

    items.sort(key=lambda b: Utilities.date_to_int(b.date_added), reverse=True)
    start = max(0, int(offset))
    if limit is not None and int(limit) >= 0:
        return items[start : start + int(limit)]
    return items[start:]


def read_firefox_bookmarks(
    profile_path: str | Path,
    browser: str = "Mozilla Firefox",
    profile: str = "default",
    temp_dir: str | Path | None = None,
    **kwargs: Any,
) -> list[BookmarkItem]:
    """Query bookmarks from a Firefox places.sqlite database."""
    db_file = Path(profile_path) / "places.sqlite"
    if not db_file.is_file():
        return []

    query = Utilities.bookmark_query(**kwargs)
    with Database(path=db_file, bypass=True, to=temp_dir) as db:
        rows = db.execute(query)

    return [
        BookmarkItem(
            browser=browser,
            title=str(row[0] or ""),
            url=str(row[1] or ""),
            folder=str(row[2] or ""),
            date_added=Utilities.unix_to_date(row[3]) if row[3] else None,
            profile=profile,
        )
        for row in rows
    ]

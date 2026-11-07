"""Pure-Python reader and writer for Firefox mozLz4 session files."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

from pybrinf.exceptions import ParserError
from pybrinf.models import SessionTab

MOZLZ4_MAGIC = b"mozLz40\x00"


def decompress_lz4_block(src: bytes, uncompressed_size: int) -> bytes:
    """Decompress a raw LZ4 block into a buffer of uncompressed_size bytes."""
    if uncompressed_size < 0:
        raise ParserError("Invalid uncompressed size in LZ4 block")
    if uncompressed_size == 0:
        return b""

    out = bytearray()
    pos = 0
    src_len = len(src)

    while pos < src_len:
        token = src[pos]
        pos += 1

        literal_len = token >> 4
        if literal_len == 15:
            while True:
                if pos >= src_len:
                    raise ParserError("Truncated literal length in LZ4 block")
                extra = src[pos]
                pos += 1
                literal_len += extra
                if extra != 255:
                    break

        if pos + literal_len > src_len:
            raise ParserError("Truncated literal data in LZ4 block")
        out.extend(src[pos : pos + literal_len])
        pos += literal_len

        if pos >= src_len:
            break

        if pos + 2 > src_len:
            raise ParserError("Truncated match offset in LZ4 block")
        offset = src[pos] | (src[pos + 1] << 8)
        pos += 2
        if offset == 0 or offset > len(out):
            raise ParserError(f"Invalid match offset {offset} in LZ4 block")

        match_len = token & 0x0F
        if match_len == 15:
            while True:
                if pos >= src_len:
                    raise ParserError("Truncated match length in LZ4 block")
                extra = src[pos]
                pos += 1
                match_len += extra
                if extra != 255:
                    break
        match_len += 4

        start = len(out) - offset
        for i in range(match_len):
            out.append(out[start + i])

    if len(out) != uncompressed_size:
        raise ParserError(
            f"Decompressed size mismatch: expected {uncompressed_size}, got {len(out)}"
        )
    return bytes(out)


def decompress_mozlz4(data: bytes) -> bytes:
    """Validate the mozLz40 header and decompress the embedded LZ4 payload."""
    if len(data) < 12 or data[:8] != MOZLZ4_MAGIC:
        raise ParserError("Invalid mozLz4 file: magic header does not match")
    uncompressed_size = struct.unpack("<I", data[8:12])[0]
    return decompress_lz4_block(data[12:], uncompressed_size)


def compress_mozlz4(raw: bytes) -> bytes:
    """Encode raw bytes into a valid mozLz4 container using literal LZ4 sequences."""
    header = MOZLZ4_MAGIC + struct.pack("<I", len(raw))
    if not raw:
        return header

    length = len(raw)
    out = bytearray(header)
    if length < 15:
        out.append(length << 4)
    else:
        out.append(15 << 4)
        rem = length - 15
        while rem >= 255:
            out.append(255)
            rem -= 255
        out.append(rem)
    out.extend(raw)
    return bytes(out)


def read_mozlz4_json(path: str | Path) -> dict[str, Any]:
    """Read and decode a Firefox .jsonlz4 or .baklz4 file into a dictionary."""
    file_path = Path(path)
    try:
        raw_bytes = file_path.read_bytes()
    except FileNotFoundError as exc:
        raise ParserError(f"File {file_path} not found") from exc
    except OSError as exc:
        raise ParserError(f"Cannot read {file_path}") from exc

    if raw_bytes.startswith(MOZLZ4_MAGIC):
        json_bytes = decompress_mozlz4(raw_bytes)
    else:
        json_bytes = raw_bytes

    try:
        payload = json.loads(json_bytes.decode("utf-8"))
    except Exception as exc:
        raise ParserError(f"Invalid JSON payload in {file_path}") from exc
    if not isinstance(payload, dict):
        raise ParserError(f"Expected JSON object in {file_path}")
    return payload


def parse_firefox_session(
    path: str | Path,
    browser: str = "Mozilla Firefox",
    profile: str = "default",
    include_closed: bool = False,
) -> list[SessionTab]:
    """Extract SessionTab items from a Firefox sessionstore .jsonlz4 file."""
    payload = read_mozlz4_json(path)
    windows = payload.get("windows")
    if not isinstance(windows, list):
        return []

    selected_window_idx = int(payload.get("selectedWindow") or 1) - 1
    tabs: list[SessionTab] = []
    next_tab_id = 1

    for win_idx, window in enumerate(windows):
        if not isinstance(window, dict):
            continue
        win_id = int(window.get("busy") or (win_idx + 1))
        selected_tab_idx = int(window.get("selected") or 1) - 1
        raw_tabs = window.get("tabs")
        if isinstance(raw_tabs, list):
            for tab_pos, tab_data in enumerate(raw_tabs):
                if not isinstance(tab_data, dict):
                    continue
                entries = tab_data.get("entries")
                if not isinstance(entries, list) or not entries:
                    continue
                entry_idx = int(tab_data.get("index") or len(entries)) - 1
                entry_idx = max(0, min(entry_idx, len(entries) - 1))
                active_entry = entries[entry_idx]
                if not isinstance(active_entry, dict):
                    continue
                url = str(active_entry.get("url") or "")
                title = str(active_entry.get("title") or "")
                is_active = win_idx == selected_window_idx and tab_pos == selected_tab_idx
                tabs.append(
                    SessionTab(
                        browser=browser,
                        id=next_tab_id,
                        index=tab_pos,
                        url=url,
                        title=title,
                        window_id=win_id,
                        pinned=bool(tab_data.get("pinned", False)),
                        closed=False,
                        active=is_active,
                        profile=profile,
                    )
                )
                next_tab_id += 1

        if include_closed:
            closed_tabs = window.get("_closedTabs")
            if isinstance(closed_tabs, list):
                for closed_pos, closed_item in enumerate(closed_tabs):
                    if not isinstance(closed_item, dict):
                        continue
                    state = closed_item.get("state")
                    if not isinstance(state, dict):
                        continue
                    entries = state.get("entries")
                    if not isinstance(entries, list) or not entries:
                        continue
                    active_entry = entries[-1]
                    if not isinstance(active_entry, dict):
                        continue
                    tabs.append(
                        SessionTab(
                            browser=browser,
                            id=next_tab_id,
                            index=closed_pos,
                            url=str(active_entry.get("url") or ""),
                            title=str(
                                closed_item.get("title") or active_entry.get("title") or ""
                            ),
                            window_id=win_id,
                            pinned=bool(state.get("pinned", False)),
                            closed=True,
                            active=False,
                            profile=profile,
                        )
                    )
                    next_tab_id += 1

    if tabs and not any(t.active for t in tabs):
        for tab in tabs:
            if not tab.closed:
                tab.active = True
                break
    return tabs

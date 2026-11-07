"""SQL queries for Chromium and Firefox SQLite databases."""

from __future__ import annotations

WEBSITE_QUERY = """
SELECT
    COALESCE(url, ''),
    COALESCE(title, ''),
    COALESCE(visit_count, 0),
    COALESCE(last_visit_time, 0)
FROM urls
ORDER BY last_visit_time DESC
"""

MOZ_WEBSITE_QUERY = """
SELECT
    COALESCE(url, ''),
    COALESCE(title, ''),
    COALESCE(visit_count, 0),
    COALESCE(last_visit_date, 0)
FROM moz_places
WHERE url IS NOT NULL AND url NOT LIKE 'place:%'
ORDER BY last_visit_date DESC
"""

DOWNLOAD_QUERY = """
SELECT
    COALESCE(downloads.total_bytes, 0),
    COALESCE(downloads.current_path, ''),
    COALESCE(downloads.start_time, 0),
    COALESCE(downloads.end_time, 0),
    COALESCE(downloads.tab_url, ''),
    COALESCE(downloads_url_chains.url, downloads.tab_url, '')
FROM downloads
LEFT JOIN downloads_url_chains
    ON downloads.id = downloads_url_chains.id
GROUP BY downloads.id
ORDER BY downloads.start_time DESC
"""

MOZ_DOWNLOAD_QUERY = """
SELECT
    0 AS total_bytes,
    COALESCE(moz_annos.content, '') AS current_path,
    COALESCE(moz_annos.dateAdded, 0) AS start_time,
    COALESCE(moz_annos.lastModified, 0) AS end_time,
    COALESCE(moz_places.url, '') AS tab_url,
    COALESCE(moz_places.url, '') AS url
FROM moz_annos
INNER JOIN moz_places
    ON moz_annos.place_id = moz_places.id
ORDER BY start_time DESC
"""

MOZ_BOOKMARKS_QUERY = """
SELECT
    COALESCE(b.title, p.title, ''),
    COALESCE(p.url, ''),
    COALESCE(parent.title, ''),
    COALESCE(b.dateAdded, 0)
FROM moz_bookmarks AS b
INNER JOIN moz_places AS p
    ON b.fk = p.id
LEFT JOIN moz_bookmarks AS parent
    ON b.parent = parent.id
WHERE b.type = 1 AND p.url IS NOT NULL AND p.url NOT LIKE 'place:%'
ORDER BY b.dateAdded DESC
"""

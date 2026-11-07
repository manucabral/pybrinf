"""Example: query history, downloads and bookmarks across installed browsers."""

from __future__ import annotations

from pybrinf import Brinf, export_csv, export_json


def main() -> None:
    brinf = Brinf()
    try:
        browsers = brinf.installed_browsers()
    except Exception as exc:
        print(f"No supported browsers detected: {exc}")
        return

    for browser in browsers:
        profiles = [p.name for p in browser.profiles()]
        print(f"{browser.fullname} ({browser.name}) - profiles: {', '.join(profiles)}")

    history = brinf.history(limit=10)
    for item in history[:5]:
        print(f"[{item.browser}] {item.last_visit} - {item.title} ({item.url})")

    downloads = brinf.downloads(limit=5)
    for download in downloads:
        print(f"[{download.browser}] {download.path} ({download.total_bytes} bytes)")

    if history:
        export_json(history, "history_sample.json")
        export_csv(history, "history_sample.csv")


if __name__ == "__main__":
    main()

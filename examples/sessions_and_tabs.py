"""Example: inspect saved browser session tabs (SNSS / mozLz4)."""

from __future__ import annotations

from pybrinf import Brinf, BrowserError, SessionError


def main() -> None:
    brinf = Brinf()
    try:
        browser = brinf.default_browser
    except BrowserError as exc:
        print(f"Could not detect default browser: {exc}")
        return

    try:
        session = browser.session()
        active = session.current_tab
        print(f"Active tab in {browser.fullname}: {active.title} ({active.url})")
        for tab in session.tabs():
            state = "pinned" if tab.pinned else "open"
            print(f"  [{tab.id}] ({state}) {tab.title} -> {tab.url}")
    except SessionError as exc:
        print(f"No readable session found for {browser.fullname}: {exc}")


if __name__ == "__main__":
    main()

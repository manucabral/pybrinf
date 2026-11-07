"""Browser catalog and platform path definitions."""

from __future__ import annotations

from typing import Any

from pybrinf.models import BrowserSpec

BROWSER_SPECS: tuple[BrowserSpec, ...] = (
    BrowserSpec(
        key="chrome",
        name="Chrome",
        fullname="Google Chrome",
        engine="chromium",
        progid_patterns=("ChromeHTML", "ChromeBHTML"),
        desktop_patterns=("google-chrome", "chrome"),
        processes={
            "win32": ("chrome.exe",),
            "linux": ("google-chrome-stable", "google-chrome", "chrome"),
            "darwin": ("Google Chrome",),
        },
        app_paths={
            "win32": (
                "ProgramFiles/Google/Chrome/Application/chrome.exe",
                "ProgramFiles(x86)/Google/Chrome/Application/chrome.exe",
                "LOCALAPPDATA/Google/Chrome/Application/chrome.exe",
            ),
            "linux": (
                "/usr/bin/google-chrome-stable",
                "/usr/bin/google-chrome",
                "/opt/google/chrome/google-chrome",
            ),
            "darwin": (
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "HOME/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            ),
        },
        data_dirs={
            "win32": ("LOCALAPPDATA/Google/Chrome/User Data",),
            "linux": ("HOME/.config/google-chrome",),
            "darwin": ("HOME/Library/Application Support/Google/Chrome",),
        },
    ),
    BrowserSpec(
        key="firefox",
        name="Firefox",
        fullname="Mozilla Firefox",
        engine="firefox",
        progid_patterns=("FirefoxURL", "FirefoxHTML"),
        desktop_patterns=("firefox", "org.mozilla.firefox"),
        processes={
            "win32": ("firefox.exe",),
            "linux": ("firefox", "firefox-esr"),
            "darwin": ("firefox", "Firefox"),
        },
        app_paths={
            "win32": (
                "ProgramFiles/Mozilla Firefox/firefox.exe",
                "ProgramFiles(x86)/Mozilla Firefox/firefox.exe",
                "LOCALAPPDATA/Mozilla Firefox/firefox.exe",
            ),
            "linux": (
                "/usr/bin/firefox",
                "/snap/bin/firefox",
                "/usr/lib/firefox/firefox",
            ),
            "darwin": (
                "/Applications/Firefox.app/Contents/MacOS/firefox",
                "HOME/Applications/Firefox.app/Contents/MacOS/firefox",
            ),
        },
        data_dirs={
            "win32": ("APPDATA/Mozilla/Firefox",),
            "linux": (
                "HOME/.mozilla/firefox",
                "HOME/snap/firefox/common/.mozilla/firefox",
            ),
            "darwin": ("HOME/Library/Application Support/Firefox",),
        },
    ),
    BrowserSpec(
        key="edge",
        name="Edge",
        fullname="Microsoft Edge",
        engine="chromium",
        progid_patterns=("MSEdgeHTM", "MSEdgeBHTML", "EdgeHTML"),
        desktop_patterns=("microsoft-edge", "msedge"),
        processes={
            "win32": ("msedge.exe",),
            "linux": ("microsoft-edge-stable", "microsoft-edge", "msedge"),
            "darwin": ("Microsoft Edge",),
        },
        app_paths={
            "win32": (
                "ProgramFiles(x86)/Microsoft/Edge/Application/msedge.exe",
                "ProgramFiles/Microsoft/Edge/Application/msedge.exe",
                "LOCALAPPDATA/Microsoft/Edge/Application/msedge.exe",
            ),
            "linux": (
                "/usr/bin/microsoft-edge-stable",
                "/usr/bin/microsoft-edge",
                "/opt/microsoft/msedge/msedge",
            ),
            "darwin": (
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "HOME/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            ),
        },
        data_dirs={
            "win32": ("LOCALAPPDATA/Microsoft/Edge/User Data",),
            "linux": ("HOME/.config/microsoft-edge",),
            "darwin": ("HOME/Library/Application Support/Microsoft Edge",),
        },
    ),
    BrowserSpec(
        key="brave",
        name="Brave",
        fullname="Brave Browser",
        engine="chromium",
        progid_patterns=("BraveHTML", "BraveBHTML"),
        desktop_patterns=("brave-browser", "brave"),
        processes={
            "win32": ("brave.exe",),
            "linux": ("brave-browser", "brave"),
            "darwin": ("Brave Browser",),
        },
        app_paths={
            "win32": (
                "ProgramFiles/BraveSoftware/Brave-Browser/Application/brave.exe",
                "ProgramFiles(x86)/BraveSoftware/Brave-Browser/Application/brave.exe",
                "LOCALAPPDATA/BraveSoftware/Brave-Browser/Application/brave.exe",
            ),
            "linux": (
                "/usr/bin/brave-browser",
                "/usr/bin/brave",
                "/snap/bin/brave",
            ),
            "darwin": (
                "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
                "HOME/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            ),
        },
        data_dirs={
            "win32": ("LOCALAPPDATA/BraveSoftware/Brave-Browser/User Data",),
            "linux": ("HOME/.config/BraveSoftware/Brave-Browser",),
            "darwin": ("HOME/Library/Application Support/BraveSoftware/Brave-Browser",),
        },
    ),
    BrowserSpec(
        key="opera",
        name="Opera",
        fullname="Opera",
        engine="chromium",
        progid_patterns=("OperaStable", "OperaHTML", "OperaGXStable"),
        desktop_patterns=("opera",),
        processes={
            "win32": ("opera.exe", "launcher.exe"),
            "linux": ("opera",),
            "darwin": ("Opera",),
        },
        app_paths={
            "win32": (
                "LOCALAPPDATA/Programs/Opera/opera.exe",
                "LOCALAPPDATA/Programs/Opera/launcher.exe",
                "ProgramFiles/Opera/opera.exe",
                "ProgramFiles/Opera/launcher.exe",
            ),
            "linux": (
                "/usr/bin/opera",
                "/snap/bin/opera",
            ),
            "darwin": (
                "/Applications/Opera.app/Contents/MacOS/Opera",
                "HOME/Applications/Opera.app/Contents/MacOS/Opera",
            ),
        },
        data_dirs={
            "win32": (
                "APPDATA/Opera Software/Opera Stable",
                "APPDATA/Opera Software/Opera GX Stable",
            ),
            "linux": ("HOME/.config/opera",),
            "darwin": ("HOME/Library/Application Support/com.operasoftware.Opera",),
        },
        flat_profile=True,
    ),
    BrowserSpec(
        key="vivaldi",
        name="Vivaldi",
        fullname="Vivaldi",
        engine="chromium",
        progid_patterns=("VivaldiHTML", "Vivaldi"),
        desktop_patterns=("vivaldi", "vivaldi-stable"),
        processes={
            "win32": ("vivaldi.exe",),
            "linux": ("vivaldi-stable", "vivaldi"),
            "darwin": ("Vivaldi",),
        },
        app_paths={
            "win32": (
                "LOCALAPPDATA/Vivaldi/Application/vivaldi.exe",
                "ProgramFiles/Vivaldi/Application/vivaldi.exe",
            ),
            "linux": (
                "/usr/bin/vivaldi-stable",
                "/usr/bin/vivaldi",
            ),
            "darwin": (
                "/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
                "HOME/Applications/Vivaldi.app/Contents/MacOS/Vivaldi",
            ),
        },
        data_dirs={
            "win32": ("LOCALAPPDATA/Vivaldi/User Data",),
            "linux": ("HOME/.config/vivaldi",),
            "darwin": ("HOME/Library/Application Support/Vivaldi",),
        },
    ),
    BrowserSpec(
        key="yandex",
        name="Yandex",
        fullname="Yandex Browser",
        engine="chromium",
        progid_patterns=("YandexHTML", "Yandex"),
        desktop_patterns=("yandex-browser",),
        processes={
            "win32": ("browser.exe",),
            "linux": ("yandex-browser", "yandex-browser-beta"),
            "darwin": ("Yandex",),
        },
        app_paths={
            "win32": (
                "LOCALAPPDATA/Yandex/YandexBrowser/Application/browser.exe",
                "ProgramFiles (x86)/Yandex/YandexBrowser/Application/browser.exe",
            ),
            "linux": (
                "/usr/bin/yandex-browser",
                "/usr/bin/yandex-browser-beta",
            ),
            "darwin": (
                "/Applications/Yandex.app/Contents/MacOS/Yandex",
            ),
        },
        data_dirs={
            "win32": ("LOCALAPPDATA/Yandex/YandexBrowser/User Data",),
            "linux": (
                "HOME/.config/yandex-browser",
                "HOME/.config/yandex-browser-beta",
            ),
            "darwin": ("HOME/Library/Application Support/Yandex/YandexBrowser",),
        },
    ),
    BrowserSpec(
        key="chromium",
        name="Chromium",
        fullname="Chromium",
        engine="chromium",
        progid_patterns=("ChromiumHTM", "ChromiumHTML"),
        desktop_patterns=("chromium", "chromium-browser"),
        processes={
            "win32": ("chrome.exe", "chromium.exe"),
            "linux": ("chromium", "chromium-browser"),
            "darwin": ("Chromium",),
        },
        app_paths={
            "win32": (
                "LOCALAPPDATA/Chromium/Application/chrome.exe",
                "ProgramFiles/Chromium/Application/chrome.exe",
            ),
            "linux": (
                "/usr/bin/chromium",
                "/usr/bin/chromium-browser",
                "/snap/bin/chromium",
            ),
            "darwin": (
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "HOME/Applications/Chromium.app/Contents/MacOS/Chromium",
            ),
        },
        data_dirs={
            "win32": ("LOCALAPPDATA/Chromium/User Data",),
            "linux": (
                "HOME/.config/chromium",
                "HOME/snap/chromium/common/chromium",
            ),
            "darwin": ("HOME/Library/Application Support/Chromium",),
        },
    ),
    BrowserSpec(
        key="arc",
        name="Arc",
        fullname="Arc",
        engine="chromium",
        progid_patterns=("ArcHTML", "Arc"),
        desktop_patterns=("arc",),
        processes={
            "win32": ("Arc.exe",),
            "linux": (),
            "darwin": ("Arc",),
        },
        app_paths={
            "win32": (
                "LOCALAPPDATA/Microsoft/WindowsApps/Arc.exe",
                "LOCALAPPDATA/Programs/Arc/Arc.exe",
            ),
            "linux": (),
            "darwin": (
                "/Applications/Arc.app/Contents/MacOS/Arc",
                "HOME/Applications/Arc.app/Contents/MacOS/Arc",
            ),
        },
        data_dirs={
            "win32": (
                "LOCALAPPDATA/Packages/TheBrowserCompany.Arc_ttt1ap7aakyb4/LocalCache/Local/Arc/User Data",
                "LOCALAPPDATA/Arc/User Data",
            ),
            "linux": (),
            "darwin": ("HOME/Library/Application Support/Arc/User Data",),
        },
    ),
)

BROWSER_SPEC_MAP: dict[str, BrowserSpec] = {spec.key: spec for spec in BROWSER_SPECS}
SUPPORTED_BROWSERS: list[str] = [spec.key for spec in BROWSER_SPECS]
BROWSERS: list[dict[str, Any]] = [spec.to_legacy_dict() for spec in BROWSER_SPECS]


def get_browser_spec(name: str) -> BrowserSpec | None:
    """Look up a BrowserSpec by key, name or fullname (case-insensitive)."""
    needle = name.strip().lower()
    if not needle:
        return None
    if needle in BROWSER_SPEC_MAP:
        return BROWSER_SPEC_MAP[needle]
    for spec in BROWSER_SPECS:
        if needle in (spec.name.lower(), spec.fullname.lower()):
            return spec
    return None

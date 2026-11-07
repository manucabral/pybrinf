"""Cross-platform browser, executable, process and profile discovery."""

from __future__ import annotations

import configparser
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from pybrinf.browsers import BROWSER_SPECS, get_browser_spec
from pybrinf.exceptions import BrowserError, ProfileNotFoundError, SystemBrinfError
from pybrinf.models import BrowserSpec, ProfileInfo
from pybrinf.register import Register, winreg

SUPPORTED_SYSTEMS: tuple[str, ...] = ("win32", "linux", "darwin")

WINDOWS_USER_CHOICE_KEYS: tuple[str, ...] = (
    r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice",
    r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice",
)

WINDOWS_APP_PATHS_KEY = r"Software\Microsoft\Windows\CurrentVersion\App Paths"


def normalize_platform(platform: str | None = None) -> str:
    """Normalize a sys.platform string into win32, linux or darwin."""
    raw = (platform or sys.platform).lower()
    if raw.startswith("linux"):
        return "linux"
    if raw in ("win32", "cygwin", "msys"):
        return "win32"
    if raw == "darwin":
        return "darwin"
    return raw


def expand_os_path(
    template: str | Path,
    os_name: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path | None:
    """Expand an environment-prefixed template or filesystem path."""
    if isinstance(template, Path):
        return template
    raw = template.strip()
    if not raw or raw == "sure?":
        return None
    env = os.environ if environ is None else environ
    platform = normalize_platform(os_name)

    path_obj = Path(raw)
    if path_obj.is_absolute() or (platform == "win32" and len(raw) >= 2 and raw[1] == ":"):
        return Path(os.path.normpath(raw))

    if "/" in raw:
        prefix, remainder = raw.split("/", 1)
        if prefix in env:
            return Path(env[prefix]) / Path(os.path.normpath(remainder))
        if prefix == "HOME":
            home = env.get("HOME") or os.path.expanduser("~")
            if remainder.startswith("usr/"):
                return Path("/") / Path(remainder)
            return Path(home) / Path(os.path.normpath(remainder))
        if platform == "linux":
            return Path("/") / Path(raw.lstrip("/"))

    return Path(os.path.expanduser(raw))


def _query_windows_app_path(exe_name: str) -> Path | None:
    """Look up an executable in the Windows App Paths registry key."""
    if winreg is None:
        return None
    register = Register()
    subkey = f"{WINDOWS_APP_PATHS_KEY}\\{exe_name}"
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            value = register.read_value(root, subkey, "")
            if value:
                cleaned = value.strip().strip('"')
                candidate = Path(cleaned)
                if candidate.exists():
                    return candidate
        except OSError:
            continue
    return None


def resolve_app_path(
    spec: BrowserSpec,
    os_name: str | None = None,
    override_path: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    """Resolve the executable path for a browser on the target operating system."""
    platform = normalize_platform(os_name)
    if override_path:
        expanded = expand_os_path(override_path, platform, environ=environ)
        if expanded is not None:
            return expanded

    candidates = spec.app_paths.get(platform, ())
    first_expanded: Path | None = None
    for template in candidates:
        expanded = expand_os_path(template, platform, environ=environ)
        if expanded is None:
            continue
        if first_expanded is None:
            first_expanded = expanded
        if expanded.exists():
            return expanded

    for process_name in spec.processes.get(platform, ()):
        if platform == "win32":
            reg_path = _query_windows_app_path(process_name)
            if reg_path is not None:
                return reg_path
        found = shutil.which(process_name)
        if found:
            return Path(found)

    if first_expanded is not None:
        return first_expanded
    raise BrowserError(f"{spec.fullname} is not supported on {platform}.")


def _is_direct_profile_dir(directory: Path, engine: str) -> bool:
    """Return True when directory already points to a single browser profile."""
    if not directory.is_dir():
        return False
    if engine == "firefox":
        return (directory / "places.sqlite").exists() or (
            directory / "sessionstore-backups"
        ).is_dir()
    markers = ("History", "Bookmarks", "Preferences", "Sessions", "Current Session")
    return any((directory / marker).exists() for marker in markers)


def _discover_chromium_profiles(base_dir: Path, flat_profile: bool = False) -> list[ProfileInfo]:
    """Discover Chromium profiles inside a User Data directory or direct profile directory."""
    if _is_direct_profile_dir(base_dir, "chromium"):
        return [
            ProfileInfo(
                name=base_dir.name,
                path=base_dir,
                display_name=base_dir.name,
                is_default=True,
            )
        ]

    if not base_dir.is_dir():
        default_dir = base_dir if flat_profile else base_dir / "Default"
        return [
            ProfileInfo(
                name=default_dir.name,
                path=default_dir,
                display_name=default_dir.name,
                is_default=True,
            )
        ]

    info_cache: dict[str, dict[str, object]] = {}
    last_used = "Default"
    local_state_file = base_dir / "Local State"
    if local_state_file.is_file():
        try:
            state_data = json.loads(local_state_file.read_text(encoding="utf-8", errors="replace"))
            profile_section = state_data.get("profile") or {}
            if isinstance(profile_section, dict):
                raw_cache = profile_section.get("info_cache")
                if isinstance(raw_cache, dict):
                    info_cache = raw_cache
                raw_last = profile_section.get("last_used")
                if isinstance(raw_last, str) and raw_last:
                    last_used = raw_last
        except (OSError, ValueError, TypeError):
            pass

    discovered: list[ProfileInfo] = []
    seen_names: set[str] = set()

    candidate_names = ["Default"] + sorted(
        entry.name
        for entry in base_dir.iterdir()
        if entry.is_dir()
        and (entry.name.startswith("Profile ") or entry.name in info_cache)
        and entry.name != "Default"
    )

    for folder_name in candidate_names:
        if folder_name in seen_names:
            continue
        folder_path = base_dir / folder_name
        if not folder_path.is_dir():
            continue
        seen_names.add(folder_name)
        meta = info_cache.get(folder_name)
        display_name = (
            str(meta.get("name"))
            if isinstance(meta, dict) and meta.get("name")
            else folder_name
        )
        discovered.append(
            ProfileInfo(
                name=folder_name,
                path=folder_path,
                display_name=display_name,
                is_default=(folder_name == "Default" or folder_name == last_used),
            )
        )

    if not discovered:
        default_dir = base_dir if flat_profile else base_dir / "Default"
        return [
            ProfileInfo(
                name=default_dir.name,
                path=default_dir,
                display_name=default_dir.name,
                is_default=True,
            )
        ]

    # Ensure exactly one profile is marked as default, preferring Default then last_used.
    default_selected = False
    normalized: list[ProfileInfo] = []
    for item in discovered:
        is_def = False
        if not default_selected and item.name == "Default":
            is_def = True
            default_selected = True
        normalized.append(
            ProfileInfo(
                name=item.name,
                path=item.path,
                display_name=item.display_name,
                is_default=is_def,
            )
        )
    if not default_selected and normalized:
        first = normalized[0]
        normalized[0] = ProfileInfo(
            name=first.name,
            path=first.path,
            display_name=first.display_name,
            is_default=True,
        )
    return normalized


def _discover_firefox_profiles(base_dir: Path) -> list[ProfileInfo]:
    """Discover Firefox profiles from profiles.ini or direct profile directories."""
    if _is_direct_profile_dir(base_dir, "firefox"):
        return [
            ProfileInfo(
                name=base_dir.name,
                path=base_dir,
                display_name=base_dir.name,
                is_default=True,
            )
        ]

    ini_path = base_dir / "profiles.ini"
    profiles: list[ProfileInfo] = []
    install_defaults: set[str] = set()

    if ini_path.is_file():
        parser = configparser.RawConfigParser()
        try:
            parser.read(ini_path, encoding="utf-8")
        except Exception as exc:
            raise BrowserError("Error while getting the profile path.") from exc

        for section in parser.sections():
            if section.startswith("Install") and parser.has_option(section, "Default"):
                install_defaults.add(parser.get(section, "Default").strip())

        for section in parser.sections():
            if not section.startswith("Profile"):
                continue
            if not parser.has_option(section, "Path"):
                continue
            raw_path = parser.get(section, "Path").strip()
            if not raw_path:
                continue
            is_relative = parser.get(section, "IsRelative", fallback="1").strip() == "1"
            resolved = (base_dir / Path(raw_path)) if is_relative else Path(raw_path)
            resolved = Path(os.path.normpath(str(resolved)))
            name = parser.get(section, "Name", fallback=resolved.name).strip()
            is_default = (
                raw_path in install_defaults
                or parser.get(section, "Default", fallback="0").strip() == "1"
            )
            profiles.append(
                ProfileInfo(
                    name=resolved.name,
                    path=resolved,
                    display_name=name or resolved.name,
                    is_default=is_default,
                )
            )

    if not profiles:
        profiles_subdir = base_dir / "Profiles"
        search_root = profiles_subdir if profiles_subdir.is_dir() else base_dir
        if search_root.is_dir():
            for child in sorted(search_root.iterdir()):
                if _is_direct_profile_dir(child, "firefox"):
                    profiles.append(
                        ProfileInfo(
                            name=child.name,
                            path=child,
                            display_name=child.name,
                            is_default=child.name.endswith(".default-release")
                            or child.name.endswith(".default"),
                        )
                    )

    if not profiles:
        raise BrowserError("Error while getting the profile path.")

    if not any(p.is_default for p in profiles):
        first = profiles[0]
        profiles[0] = ProfileInfo(
            name=first.name,
            path=first.path,
            display_name=first.display_name,
            is_default=True,
        )
    return profiles


def discover_profiles(
    spec: BrowserSpec,
    os_name: str | None = None,
    override_local_path: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> list[ProfileInfo]:
    """Return all available profiles for a browser on the target OS."""
    platform = normalize_platform(os_name)
    base_candidates: list[Path] = []

    if override_local_path:
        expanded = expand_os_path(override_local_path, platform, environ=environ)
        if expanded is not None:
            base_candidates.append(expanded)
    else:
        for template in spec.data_dirs.get(platform, ()):
            expanded = expand_os_path(template, platform, environ=environ)
            if expanded is not None:
                base_candidates.append(expanded)

    if not base_candidates:
        raise BrowserError(f"{spec.fullname} is not supported on {platform}.")

    selected_base = next((p for p in base_candidates if p.exists()), base_candidates[0])
    if spec.engine == "firefox":
        return _discover_firefox_profiles(selected_base)
    return _discover_chromium_profiles(selected_base, flat_profile=spec.flat_profile)


def resolve_profile_path(
    spec: BrowserSpec,
    os_name: str | None = None,
    profile: str | None = None,
    override_local_path: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> ProfileInfo:
    """Resolve a specific or default profile for a browser."""
    profiles = discover_profiles(
        spec,
        os_name=os_name,
        override_local_path=override_local_path,
        environ=environ,
    )
    if profile is None:
        for item in profiles:
            if item.is_default:
                return item
        return profiles[0]

    needle = profile.strip().lower()
    for item in profiles:
        if needle in (item.name.lower(), item.display_name.lower(), str(item.path).lower()):
            return item

    raise ProfileNotFoundError(f"Profile '{profile}' not found for {spec.fullname}.")


def match_browser_spec_from_identifier(identifier: str) -> BrowserSpec | None:
    """Match a Windows ProgId, Linux .desktop name or macOS bundle ID to a BrowserSpec."""
    cleaned = identifier.strip()
    if not cleaned:
        return None
    for spec in BROWSER_SPECS:
        for pattern in (*spec.progid_patterns, *spec.desktop_patterns, spec.name, spec.key):
            if re.search(re.escape(pattern), cleaned, re.IGNORECASE):
                return spec
    return get_browser_spec(cleaned)


def detect_default_browser_spec(os_name: str | None = None) -> BrowserSpec:
    """Detect the operating system's default web browser."""
    platform = normalize_platform(os_name)
    if platform not in SUPPORTED_SYSTEMS:
        raise SystemBrinfError(f"System {platform} is not supported.")

    if platform == "win32":
        register = Register()
        progid = ""
        last_exc: Exception | None = None
        for subkey in WINDOWS_USER_CHOICE_KEYS:
            try:
                progid = register.read_value(winreg.HKEY_CURRENT_USER, subkey, "ProgId")
                if progid:
                    break
            except OSError as exc:
                last_exc = exc
        if not progid:
            if isinstance(last_exc, FileNotFoundError):
                raise last_exc
            raise BrowserError("The default browser could not be found.")
        spec = match_browser_spec_from_identifier(progid)
        if spec is None:
            raise BrowserError("The default browser could not be found.")
        return spec

    if platform == "linux":
        try:
            proc = subprocess.run(
                ["xdg-settings", "get", "default-web-browser"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except OSError as exc:
            raise SystemBrinfError(str(exc)) from exc
        if proc.stderr and not proc.stdout.strip():
            raise SystemBrinfError(proc.stderr.strip())
        desktop_id = proc.stdout.strip()
        spec = match_browser_spec_from_identifier(desktop_id)
        if spec is None:
            raise BrowserError("The default browser could not be found.")
        if platform not in spec.os_support:
            raise BrowserError(f"{spec.fullname} is not supported in {platform}. Sorry!")
        return spec

    # darwin (macOS)
    plist_path = Path(
        os.path.expanduser(
            "~/Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure.plist"
        )
    )
    if plist_path.is_file():
        try:
            with plist_path.open("rb") as stream:
                plist_data = plistlib.load(stream)
            handlers = plist_data.get("LSHandlers", [])
            for handler in handlers:
                scheme = handler.get("LSHandlerURLScheme")
                if scheme in ("http", "https"):
                    role = str(handler.get("LSHandlerRoleAll") or "")
                    spec = match_browser_spec_from_identifier(role)
                    if spec is not None:
                        return spec
        except Exception:
            pass
    raise BrowserError("The default browser could not be found.")


def is_process_running(
    process_names: tuple[str, ...] | str,
    browser_name: str = "",
    os_name: str | None = None,
) -> bool:
    """Return True when any of the given browser process names is currently active."""
    platform = normalize_platform(os_name)
    names = (process_names,) if isinstance(process_names, str) else process_names
    names = tuple(n for n in names if n)
    if not names:
        return False

    if platform == "win32":
        for exe_name in names:
            try:
                proc = subprocess.run(
                    ["tasklist", "/FI", f"IMAGENAME eq {exe_name}", "/FO", "CSV", "/NH"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                output = proc.stdout or ""
                if exe_name.lower() in output.lower() or (
                    browser_name and browser_name.lower() in output.lower()
                ):
                    return True
            except OSError:
                continue
        return False

    for exe_name in names:
        try:
            proc = subprocess.run(
                ["pgrep", "-f", exe_name],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return True
        except OSError:
            continue
    return False


def detect_browser_version(
    spec: BrowserSpec,
    app_path: Path,
    os_name: str | None = None,
) -> str:
    """Detect the installed version string of a browser."""
    platform = normalize_platform(os_name)
    version_pattern = re.compile(r"\d+\.\d+(?:\.\d+)+")

    if platform == "win32" and spec.chromium:
        parent = app_path.parent
        if parent.is_dir():
            for entry in sorted(parent.iterdir(), reverse=True):
                if version_pattern.fullmatch(entry.name):
                    return entry.name
            manifest = parent / f"{app_path.stem}.VisualElementsManifest.xml"
            if manifest.is_file():
                try:
                    match = version_pattern.search(
                        manifest.read_text(encoding="utf-8", errors="ignore")
                    )
                    if match:
                        return match.group(0)
                except OSError:
                    pass

    cmd_target = str(app_path) if app_path.exists() else (spec.processes.get(platform, ("",))[0])
    if not cmd_target:
        raise BrowserError("Error while getting the browser version.")
    try:
        proc = subprocess.run(
            [cmd_target, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except Exception as exc:
        raise BrowserError("Unknown error while getting the browser version.") from exc

    output = (proc.stdout or "").strip()
    if proc.returncode != 0 or not output:
        raise BrowserError("Error while getting the browser version.")

    match = version_pattern.search(output)
    if match:
        return match.group(0)
    return output.split()[-1].strip()

"""Windows registry helpers for browser discovery."""

from __future__ import annotations

from typing import Any

from pybrinf.exceptions import BrinfError

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows platforms
    winreg = None  # type: ignore[assignment]

DEFAULT_READ_ACCESS: int = getattr(winreg, "KEY_READ", 0x20019)


class Register:
    """Read values from the Windows registry using read-only handles by default."""

    def __init__(self) -> None:
        if winreg is None:
            raise BrinfError("This module is only compatible with Windows.")

    def openkey(
        self,
        key: Any,
        sub: str,
        access: int = DEFAULT_READ_ACCESS,
    ) -> Any:
        """Open a registry subkey with read-only permissions by default."""
        if winreg is None:
            raise BrinfError("This module is only compatible with Windows.")
        try:
            return winreg.OpenKey(key, sub, 0, access)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Key {sub} not found") from exc
        except PermissionError as exc:
            raise PermissionError("Access denied") from exc

    def extract(self, key: Any, value: str) -> str:
        """Extract a string value from an open registry key handle."""
        if winreg is None:
            raise BrinfError("This module is only compatible with Windows.")
        try:
            raw_value, _ = winreg.QueryValueEx(key, value)
            return str(raw_value)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Value {value} not found") from exc

    def read_value(self, key: Any, sub: str, value: str = "") -> str:
        """Open a registry key, read a value and close the handle."""
        with self.openkey(key, sub, access=DEFAULT_READ_ACCESS) as handle:
            return self.extract(handle, value)

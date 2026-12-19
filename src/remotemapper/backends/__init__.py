"""Platform backend selection."""
from __future__ import annotations

import sys

from .base import Backend


def platform_id() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def get_backend(on_button, on_log=None, device_cfg=None) -> Backend:
    platform = platform_id()
    if platform == "windows":
        from .windows import WindowsBackend

        return WindowsBackend(on_button, on_log, device_cfg)
    if platform == "macos":
        from .macos import MacOSBackend

        return MacOSBackend(on_button, on_log, device_cfg)
    from .linux import LinuxBackend

    return LinuxBackend(on_button, on_log, device_cfg)
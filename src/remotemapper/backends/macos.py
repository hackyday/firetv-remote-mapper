"""macOS backend: IOKit HID manager with device seize, Quartz key events."""
from __future__ import annotations

import ctypes
import subprocess
import sys
import threading
import time
from ctypes import c_void_p, c_int32, c_uint32, c_uint64, c_long, c_uint8, c_uint16, POINTER

from .. import keycodes
from ..buttons import DEVICE_PRODUCT_ID, DEVICE_VENDOR_ID, ReportParser
from .base import Backend

try:
    from .macos_platform import (  # type: ignore
        IOKitHID,
        post_key,
        type_unicode,
        media_key,
    )
except ImportError:  # pragma: no cover - only used on macOS
    IOKitHID = None
    post_key = None
    type_unicode = None
    media_key = None

MEDIA_KEYS = {"volume_up", "volume_down", "mute", "play_pause", "next_track", "prev_track", "stop"}

NATIVE_MEDIA = {
    "voice": ("key", "browser_search"),
    "mute": ("media", "mute"),
    "volup": ("media", "volume_up"),
    "voldown": ("media", "volume_down"),
    "playpause": ("media", "play_pause"),
    "rewind": ("media", "prev_track"),
    "fastforward": ("media", "next_track"),
}
NATIVE_KEY = {
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "select": "enter",
    "back": "esc",
    "home": "super+h",
    "menu": "f13",
}


class MacOSBackend(Backend):
    name = "macos"

    def __init__(self, on_button, on_log=None, device_cfg=None):
        super().__init__(on_button, on_log, device_cfg)
        self._vendor = int(self.device_cfg.get("vendor_id", DEVICE_VENDOR_ID))
        self._product = int(self.device_cfg.get("product_id", DEVICE_PRODUCT_ID))
        self._parser = ReportParser()
        self._parser_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._hid = None
        self._devices: list[str] = []
        self._note = ""
        self._grabbed = False

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        if sys.platform != "darwin":
            self._note = "macOS backend only runs on macOS"
            return
        if IOKitHID is None:
            self._note = "macOS platform helpers unavailable"
            return
        self._running = True
        self._hid = IOKitHID(self._vendor, self._product, self._on_report, self._on_match, self._on_log)
        self._thread = threading.Thread(target=self._run, name="macos-hid", daemon=True)
        self._thread.start()

    def run_loop_stop(self):
        if self._hid is not None:
            self._hid.stop()

    def stop(self) -> None:
        self._running = False
        if self._hid is not None:
            self._hid.stop()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def _run(self) -> None:
        try:
            self._hid.run()
        except Exception as exc:  # noqa: BLE001
            self._note = f"HID manager failed: {exc}"
            self.on_log("error", self._note)

    def _on_match(self, seized: bool, label: str) -> None:
        if label not in self._devices:
            self._devices.append(label)
        if seized:
            self._grabbed = True
        else:
            self.on_log(
                "warn",
                "Could not seize the remote. Grant Input Monitoring and Accessibility to this app in System Settings.",
            )

    def _on_report(self, report: bytes) -> None:
        with self._parser_lock:
            events = self._parser.feed(report)
        for button, pressed in events:
            self.on_button(button, pressed)

    def set_capture(self, enabled: bool) -> None:
        super().set_capture(enabled)
        if self._hid is not None:
            self._hid.set_seize(bool(enabled))

    # ----------------------------------------------------------------- output
    def send_key(self, combo: str) -> None:
        if post_key is None:
            raise RuntimeError("macOS Quartz helpers unavailable")
        mods, key = keycodes.parse_combo(combo)
        if not mods and key in MEDIA_KEYS:
            media_key(key)
            return
        flags, keycode = keycodes.macos_key(combo)
        post_key(keycode, flags)

    def send_native(self, button: str) -> None:
        if post_key is None:
            return
        media = NATIVE_MEDIA.get(button)
        if media is not None:
            kind, name = media
            if kind == "media":
                media_key(name)
            else:
                flags, keycode = keycodes.macos_key(name)
                post_key(keycode, flags)
            return
        combo = NATIVE_KEY.get(button)
        if combo:
            flags, keycode = keycodes.macos_key(combo)
            post_key(keycode, flags)

    def type_text(self, text: str) -> None:
        if type_unicode is None:
            raise RuntimeError("macOS Quartz helpers unavailable")
        type_unicode(text)

    # ----------------------------------------------------------------- status
    def status(self) -> dict:
        return {
            "backend": self.name,
            "connected": bool(self._devices),
            "capture": self._capture and self._grabbed,
            "devices": list(self._devices),
            "note": self._note,
        }

"""Base class for platform input backends."""
from __future__ import annotations


class Backend:
    name = "base"

    def __init__(self, on_button, on_log=None, device_cfg=None):
        self.on_button = on_button
        self.on_log = on_log or (lambda level, msg: None)
        self.device_cfg = device_cfg or {}
        self._capture = True
        self._running = False

    # lifecycle
    def start(self) -> None:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    # capture / suppression
    def set_capture(self, enabled: bool) -> None:
        self._capture = bool(enabled)

    @property
    def capture(self) -> bool:
        return self._capture

    def status(self) -> dict:
        return {
            "backend": self.name,
            "connected": False,
            "capture": self._capture,
            "devices": [],
            "note": "",
        }

    # output
    def send_key(self, combo: str) -> None:
        raise NotImplementedError

    def send_native(self, button: str) -> None:
        raise NotImplementedError

    def type_text(self, text: str) -> None:
        raise NotImplementedError

"""Application controller: config, input backend and action dispatch (UI-free)."""
from __future__ import annotations

import queue
import threading
import time

from . import __version__
from .actions import Executor
from .backends import get_backend, platform_id
from .config import (
    PLATFORMS,
    config_path as default_config_path,
    load_config,
    normalize_config,
    preset_mappings,
    resolve_action,
    save_config,
)


class Controller:
    def __init__(self, config_path=None, on_key=None, on_log=None, on_action=None):
        self.platform = platform_id()
        self.config_path = config_path or default_config_path()
        self.config = load_config(self.config_path)
        self.capture = bool(self.config.get("settings", {}).get("capture_on_start", True))

        self._on_key = on_key or (lambda button, pressed: None)
        self._on_log = on_log or (lambda level, message: None)
        self._on_action = on_action or (lambda button, result: None)

        self.backend = get_backend(self._button_event, self.log, self.config.get("device"))
        self.executor = Executor(self.platform, self.backend, self.log)

        self._queue: queue.Queue = queue.Queue()
        self._worker: threading.Thread | None = None
        self._running = False
        self._last_press: dict[str, float] = {}

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        self._running = True
        self._worker = threading.Thread(target=self._action_worker, name="action-worker", daemon=True)
        self._worker.start()
        self.backend.start()
        self.backend.set_capture(self.capture)
        self.log("info", f"backend ready on {self.platform} (capture {'on' if self.capture else 'off'})")

    def stop(self) -> None:
        self._running = False
        try:
            self.backend.stop()
        finally:
            self._queue.put(None)
            if self._worker is not None:
                self._worker.join(timeout=2)

    # -------------------------------------------------------------- callbacks
    def log(self, level: str, message: str) -> None:
        self._on_log(level, message)

    def _button_event(self, button: str, pressed: bool) -> None:
        self._on_key(button, pressed)
        if not pressed or not self.capture:
            return
        now = time.time()
        if now - self._last_press.get(button, 0.0) < 0.05:
            return
        self._last_press[button] = now
        action = resolve_action(self.config, button, self.platform)
        if action.get("type") == "none":
            return
        self._queue.put((button, action))

    def _action_worker(self) -> None:
        while self._running:
            try:
                item = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break
            button, action = item
            self._on_action(button, self.executor.execute(action, button))

    # ----------------------------------------------------------------- state
    def status(self) -> dict:
        st = self.backend.status()
        st.update(
            {
                "platform": self.platform,
                "capture": self.capture,
                "config_path": self.config_path,
                "version": __version__,
            }
        )
        return st

    def set_capture(self, enabled: bool) -> dict:
        self.capture = bool(enabled)
        self.backend.set_capture(self.capture)
        self.config.setdefault("settings", {})["capture_on_start"] = self.capture
        self.save()
        self.log("info", "capture on — mappings active" if self.capture else "capture off — system gets the remote keys")
        return self.status()

    def save(self) -> None:
        save_config(self.config, self.config_path)

    def set_config(self, raw: dict) -> None:
        self.config = normalize_config(raw)
        self.save()
        self.log("info", "configuration imported")

    def apply_preset(self, preset_id: str) -> dict:
        mappings = preset_mappings(preset_id)
        self.config["mappings"] = {key: {"default": value["default"]} for key, value in mappings.items()}
        self.config = normalize_config(self.config)
        self.save()
        self.log("info", f"preset applied: {preset_id}")
        return self.config

    def preview(self, action: dict, button: str | None = None, platform: str | None = None) -> dict:
        return self.executor.preview(action, platform or self.platform, button)

    def run_action(self, action: dict, button: str | None = None) -> None:
        def run():
            self._on_action(button, self.executor.execute(action, button))

        threading.Thread(target=run, name="run-now", daemon=True).start()

    def platforms(self):
        return list(PLATFORMS)
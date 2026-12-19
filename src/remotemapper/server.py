"""Local HTTP + SSE server and application state."""
from __future__ import annotations

import json
import os
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .actions import Executor
from .backends import get_backend, platform_id
from .buttons import BUTTONS
from .config import (
    ACTION_TYPES,
    PLATFORMS,
    PRESETS,
    config_path as default_config_path,
    load_config,
    normalize_config,
    preset_mappings,
    resolve_action,
    save_config,
)
from .platform_actions import DESTRUCTIVE_SYSTEM_ACTIONS, SYSTEM_ACTIONS

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
STATIC_FILES = {
    "/": "index.html",
    "/index.html": "index.html",
    "/style.css": "style.css",
    "/app.js": "app.js",
}
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
}


class AppState:
    def __init__(self, config_path: str | None = None):
        self.platform = platform_id()
        self.config_path = config_path or default_config_path()
        self.config = load_config(self.config_path)
        self.capture = bool(self.config.get("settings", {}).get("capture_on_start", True))

        self._clients: set[queue.Queue] = set()
        self._clients_lock = threading.Lock()
        self._logs: list[dict] = []
        self._last_press: dict[str, float] = {}

        self.backend = get_backend(self._on_button, self._log, self.config.get("device"))
        self.executor = Executor(self.platform, self.backend, self._log)

        self._actions: queue.Queue = queue.Queue()
        self._worker: threading.Thread | None = None
        self._running = False

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        self._running = True
        self._worker = threading.Thread(target=self._action_worker, name="action-worker", daemon=True)
        self._worker.start()
        self.backend.start()
        self.backend.set_capture(self.capture)
        self._log("info", f"backend ready on {self.platform} (capture {'on' if self.capture else 'off'})")

    def stop(self) -> None:
        self._running = False
        try:
            self.backend.stop()
        finally:
            self._actions.put(None)
            if self._worker is not None:
                self._worker.join(timeout=2)

    # -------------------------------------------------------------- plumbing
    def _log(self, level: str, message: str) -> None:
        entry = {"level": level, "message": message, "time": time.time()}
        self._logs.append(entry)
        del self._logs[:-200]
        self._broadcast({"kind": "log", **entry})

    def _broadcast(self, payload: dict) -> None:
        data = json.dumps(payload)
        with self._clients_lock:
            clients = list(self._clients)
        for client in clients:
            try:
                client.put_nowait(data)
            except queue.Full:
                pass

    def register(self, q: queue.Queue) -> None:
        with self._clients_lock:
            self._clients.add(q)

    def unregister(self, q: queue.Queue) -> None:
        with self._clients_lock:
            self._clients.discard(q)

    # ------------------------------------------------------------ input flow
    def _on_button(self, button: str, pressed: bool) -> None:
        self._broadcast({"kind": "key", "button": button, "pressed": pressed})
        if not pressed or not self.capture:
            return
        now = time.time()
        if now - self._last_press.get(button, 0.0) < 0.05:
            return
        self._last_press[button] = now
        action = resolve_action(self.config, button, self.platform)
        if action.get("type") == "none":
            return
        self._actions.put((button, action))

    def _action_worker(self) -> None:
        while self._running:
            try:
                item = self._actions.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break
            button, action = item
            result = self.executor.execute(action, button)
            self._broadcast(
                {
                    "kind": "action",
                    "button": button,
                    "ok": bool(result.get("ok")),
                    "lines": result.get("lines", []),
                    "error": result.get("error"),
                }
            )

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

    def state(self) -> dict:
        return {
            "platform": self.platform,
            "platforms": list(PLATFORMS),
            "version": __version__,
            "buttons": BUTTONS,
            "actions": ACTION_TYPES,
            "presets": PRESETS,
            "system_actions": SYSTEM_ACTIONS,
            "destructive_system_actions": sorted(DESTRUCTIVE_SYSTEM_ACTIONS),
            "config": self.config,
            "status": self.status(),
            "config_path": self.config_path,
        }

    def set_config(self, raw: dict) -> dict:
        self.config = normalize_config(raw)
        save_config(self.config, self.config_path)
        self._log("info", "configuration saved")
        self._broadcast({"kind": "config", "config": self.config})
        return self.config

    def set_capture(self, enabled: bool) -> dict:
        self.capture = bool(enabled)
        self.backend.set_capture(self.capture)
        self.config.setdefault("settings", {})["capture_on_start"] = self.capture
        save_config(self.config, self.config_path)
        status = self.status()
        self._broadcast({"kind": "status", "status": status})
        return status

    def apply_preset(self, preset_id: str) -> dict:
        self.config["mappings"] = {k: {"default": v["default"]} for k, v in preset_mappings(preset_id).items()}
        self.config = normalize_config(self.config)
        save_config(self.config, self.config_path)
        self._broadcast({"kind": "config", "config": self.config})
        self._log("info", f"preset applied: {preset_id}")
        return self.config

    def preview(self, action: dict, button: str | None, platform: str | None, execute: bool) -> dict:
        if execute:
            return self.executor.execute(action, button)
        return self.executor.preview(action, platform or self.platform, button)

    def recent_logs(self) -> list[dict]:
        return list(self._logs)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    app: AppState = None  # type: ignore[assignment]

    def log_message(self, *args):
        pass

    # ---------------------------------------------------------------- helpers
    def _send(self, status: int, content_type: str, body: bytes, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict):
        self._send(status, "application/json", json.dumps(payload).encode())

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return {}
        if length <= 0 or length > 5_000_000:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}

    # ------------------------------------------------------------------- GET
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in STATIC_FILES:
            filename = STATIC_FILES[path]
            try:
                with open(os.path.join(WEB_DIR, filename), "rb") as f:
                    body = f.read()
            except OSError:
                self._send(404, "text/plain", b"missing static file")
                return
            ext = os.path.splitext(filename)[1]
            self._send(200, CONTENT_TYPES.get(ext, "application/octet-stream"), body)
            return
        if path == "/api/state":
            self._json(200, self.app.state())
            return
        if path == "/api/status":
            self._json(200, self.app.status())
            return
        if path == "/api/logs":
            self._json(200, {"logs": self.app.recent_logs()})
            return
        if path == "/events":
            self._events()
            return
        self._json(404, {"error": "not found"})

    def _events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        q: queue.Queue = queue.Queue(maxsize=512)
        self.app.register(q)
        try:
            self.wfile.write(b"retry: 1000\n\n")
            self.wfile.flush()
            self.wfile.write(b"data: " + json.dumps({"kind": "status", "status": self.app.status()}).encode() + b"\n\n")
            self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=1)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                self.wfile.write(b"data: " + msg.encode() + b"\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.app.unregister(q)

    # ------------------------------------------------------------------ POST
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        payload = self._read_json()
        if path == "/api/config":
            config = payload.get("config")
            if not isinstance(config, dict):
                self._json(400, {"error": "config object required"})
                return
            self._json(200, {"ok": True, "config": self.app.set_config(config)})
            return
        if path == "/api/capture":
            enabled = bool(payload.get("enabled"))
            self._json(200, {"ok": True, "status": self.app.set_capture(enabled)})
            return
        if path == "/api/preset":
            preset_id = str(payload.get("id", ""))
            if preset_id not in {p["id"] for p in PRESETS}:
                self._json(400, {"error": "unknown preset"})
                return
            self._json(200, {"ok": True, "config": self.app.apply_preset(preset_id)})
            return
        if path == "/api/preview":
            action = payload.get("action")
            if not isinstance(action, dict):
                self._json(400, {"error": "action object required"})
                return
            platform = payload.get("platform")
            if platform not in PLATFORMS:
                platform = None
            button = payload.get("button")
            self._json(200, self.app.preview(action, button, platform, execute=False))
            return
        if path == "/api/test":
            action = payload.get("action")
            if not isinstance(action, dict):
                self._json(400, {"error": "action object required"})
                return
            result = self.app.preview(action, payload.get("button"), None, execute=True)
            self._json(200, result)
            return
        if path == "/api/quit":
            self._json(200, {"ok": True})
            threading.Thread(target=self._quit, daemon=True).start()
            return
        self._json(404, {"error": "not found"})

    def _quit(self):
        time.sleep(0.2)
        self.app.stop()
        time.sleep(0.2)
        os._exit(0)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def serve(app: AppState, host: str, port: int) -> Server:
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = Server((host, port), handler)
    thread = threading.Thread(target=server.serve_forever, name="http", daemon=True)
    thread.start()
    return server
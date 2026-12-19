"""Action resolution, preview and execution."""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import time
import webbrowser

from .config import normalize_action
from .platform_actions import describe_spec, resolve_system

DETACH_KWARGS = {}
if sys.platform == "win32":
    DETACH_KWARGS = {"creationflags": 0x00000008 | 0x00000200}  # DETACHED_PROCESS | NEW_PROCESS_GROUP
else:
    DETACH_KWARGS = {"start_new_session": True}


class Executor:
    def __init__(self, platform: str, backend, log=None):
        self.platform = platform
        self.backend = backend
        self.log = log or (lambda level, msg: None)

    # ---------------------------------------------------------------- planning
    def plan(self, action: dict, platform: str | None = None, button: str | None = None) -> list[dict]:
        platform = platform or self.platform
        action = normalize_action(action)
        kind = action["type"]

        if kind == "none":
            return [{"op": "none"}]
        if kind == "passthrough":
            return [{"op": "native", "button": button}]
        if kind == "key":
            return [{"op": "keys", "combo": action.get("keys", "")}]
        if kind == "text":
            return [{"op": "text", "text": action.get("text", "")}]
        if kind == "app":
            return [{"op": "app", "target": action.get("target", "")}]
        if kind == "url":
            return [{"op": "url", "url": action.get("url", "")}]
        if kind == "command":
            return [{"op": "command", "command": action.get("command", "")}]
        if kind == "clipboard":
            return [{"op": "clipboard", "text": action.get("text", "")}]
        if kind == "system":
            spec = resolve_system(action.get("action", ""), platform)
            if spec["kind"] == "keys":
                return [{"op": "keys", "combo": spec["combo"]}]
            if spec["kind"] == "exec":
                return [{"op": "exec", "argv": spec["argv"]}]
            if spec["kind"] == "shell":
                return [{"op": "command", "command": spec["command"]}]
            return [{"op": "none"}]
        if kind == "macro":
            ops = []
            for step in action.get("steps", []):
                if step.get("type") == "delay":
                    ops.append({"op": "delay", "ms": int(step.get("ms", 0))})
                else:
                    ops.extend(self.plan(step, platform, button))
            return ops
        return [{"op": "none"}]

    @staticmethod
    def describe_op(op: dict) -> str:
        kind = op["op"]
        if kind == "none":
            return "Do nothing"
        if kind == "native":
            return f"Native button: {op.get('button')}"
        if kind == "keys":
            return f"Send keys: {op.get('combo')}"
        if kind == "text":
            return f"Type text: {op.get('text', '')!r}"
        if kind == "app":
            return f"Launch application: {op.get('target')}"
        if kind == "url":
            return f"Open URL: {op.get('url')}"
        if kind == "command":
            cmd = op.get("command", "")
            return "Run shell: " + (cmd if len(cmd) <= 110 else cmd[:107] + "...")
        if kind == "exec":
            return "Run: " + " ".join(op.get("argv", []))
        if kind == "clipboard":
            text = op.get("text", "")
            return "Copy to clipboard: " + (text if len(text) <= 50 else text[:47] + "...")
        if kind == "delay":
            return f"Wait {op.get('ms')} ms"
        return kind

    def preview(self, action: dict, platform: str | None = None, button: str | None = None) -> dict:
        ops = self.plan(action, platform, button)
        return {
            "ok": True,
            "platform": platform or self.platform,
            "lines": [self.describe_op(op) for op in ops],
            "ops": ops,
        }

    # --------------------------------------------------------------- execution
    def execute(self, action: dict, button: str | None = None) -> dict:
        action = normalize_action(action)
        ops = self.plan(action, self.platform, button)
        try:
            for op in ops:
                self._run_op(op)
        except Exception as exc:  # noqa: BLE001 - report failure to the UI
            self.log("error", f"Action failed: {exc}")
            return {"ok": False, "error": str(exc), "lines": [self.describe_op(o) for o in ops]}
        return {"ok": True, "lines": [self.describe_op(o) for o in ops]}

    def _run_op(self, op: dict) -> None:
        kind = op["op"]
        if kind == "none":
            return
        if kind == "native":
            self.backend.send_native(op.get("button"))
            return
        if kind == "keys":
            combo = op.get("combo", "")
            if not combo:
                raise ValueError("no keys configured")
            self.backend.send_key(combo)
            return
        if kind == "text":
            if op.get("text"):
                self.backend.type_text(op["text"])
            return
        if kind == "app":
            target = op.get("target", "")
            if not target:
                raise ValueError("no application configured")
            self._launch_app(target)
            return
        if kind == "url":
            url = op.get("url", "")
            if not url:
                raise ValueError("no URL configured")
            if "://" not in url and not url.startswith(("mailto:", "about:")):
                url = "https://" + url
            webbrowser.open(url)
            return
        if kind == "command":
            command = op.get("command", "")
            if not command:
                raise ValueError("no command configured")
            self._spawn_shell(command)
            return
        if kind == "exec":
            argv = op.get("argv", [])
            if argv:
                self._spawn_exec(argv)
            return
        if kind == "clipboard":
            self._set_clipboard(op.get("text", ""))
            return
        if kind == "delay":
            time.sleep(max(0, int(op.get("ms", 0))) / 1000.0)
            return
        raise ValueError(f"unsupported action: {kind}")

    # ------------------------------------------------------------ OS specifics
    def _spawn_exec(self, argv: list[str]) -> None:
        self.log("info", "run: " + " ".join(argv))
        subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **DETACH_KWARGS,
        )

    def _spawn_shell(self, command: str) -> None:
        self.log("info", "shell: " + command)
        subprocess.Popen(
            command,
            shell=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **DETACH_KWARGS,
        )

    def _launch_app(self, target: str) -> None:
        if self.platform == "windows":
            if os.path.exists(target) or (len(target.split()) == 1 and shutil.which(target)):
                os.startfile(target)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(
                    shlex.split(target, posix=False),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    **DETACH_KWARGS,
                )
            return
        if self.platform == "macos":
            if os.path.exists(target):
                argv = ["open", target]
            else:
                parts = shlex.split(target)
                if len(parts) == 1:
                    argv = ["open", "-a", parts[0]]
                else:
                    argv = ["open", "-a", parts[0], "--args", *parts[1:]]
            self._spawn_exec(argv)
            return
        argv = shlex.split(target)
        if not argv:
            raise ValueError("no application configured")
        self._spawn_exec(argv)

    def _set_clipboard(self, text: str) -> None:
        if self.platform == "windows":
            self._windows_clipboard(text)
            return
        if self.platform == "macos":
            candidates = [["pbcopy"]]
        elif os.environ.get("WAYLAND_DISPLAY"):
            candidates = [["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]
        else:
            candidates = [["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"], ["wl-copy"]]
        for argv in candidates:
            if shutil.which(argv[0]):
                proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                proc.communicate(text.encode("utf-8"), timeout=5)
                return
        raise RuntimeError("no clipboard tool found (install wl-clipboard or xclip)")

    @staticmethod
    def _windows_clipboard(text: str) -> None:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = wintypes.LPVOID
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE
        data = (text + "\0").encode("utf-16-le")
        if not user32.OpenClipboard(None):
            raise OSError("OpenClipboard failed")
        try:
            user32.EmptyClipboard()
            handle = kernel32.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
            if not handle:
                raise MemoryError("GlobalAlloc failed")
            ptr = kernel32.GlobalLock(handle)
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(handle)
            if not user32.SetClipboardData(13, handle):  # CF_UNICODETEXT
                raise OSError("SetClipboardData failed")
        finally:
            user32.CloseClipboard()


def describe_system_action(action_id: str, platform: str) -> str:
    return describe_spec(resolve_system(action_id, platform))

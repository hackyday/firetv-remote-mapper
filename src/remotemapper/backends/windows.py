"""Windows backend: raw HID reports via hidapi, LL keyboard hook, SendInput."""
from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes

from .. import keycodes
from ..buttons import DEVICE_PRODUCT_ID, DEVICE_VENDOR_ID, ReportParser
from .base import Backend

# hidapi's Python bindings look for hidapi.dll on the DLL search path. The
# official hidapi DLL is vendored so a plain "pip install hid" works and the
# frozen build is self-contained.
if sys.platform == "win32":
    _HIDAPI_DIR = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor", "hidapi", "x64"
    )
    if os.path.isdir(_HIDAPI_DIR):
        try:
            os.add_dll_directory(_HIDAPI_DIR)
        except (AttributeError, OSError):
            pass

try:
    import hid  # type: ignore
except (ImportError, OSError):  # pragma: no cover
    hid = None

# Virtual keys the remote can generate that the hook should swallow.
REMOTE_VKS = {
    0x26, 0x28, 0x25, 0x27,  # arrows
    0x0D, 0x5D, 0xA6, 0xAC, 0xAA,  # enter, apps/menu, browser back/home/search
    0xAD, 0xAE, 0xAF,  # mute, volume down/up
    0xB0, 0xB1, 0xB2, 0xB3,  # media next/prev/stop/play-pause
}

# Passthrough table: button -> (vk, extended)
NATIVE_VK = {
    "up": (0x26, True),
    "down": (0x28, True),
    "left": (0x25, True),
    "right": (0x27, True),
    "select": (0x0D, False),
    "back": (0xA6, True),
    "home": (0xAC, True),
    "menu": (0x5D, True),
    "voice": (0xAA, True),
    "mute": (0xAD, True),
    "volup": (0xAF, True),
    "voldown": (0xAE, True),
    "playpause": (0xB3, True),
    "rewind": (0xB1, True),
    "fastforward": (0xB0, True),
}

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_int32),
        ("dy", ctypes.c_int32),
        ("mouseData", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", ctypes.c_uint32), ("u", INPUTUNION)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", ctypes.c_uint32),
        ("scanCode", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
        ("lPrivate", wintypes.DWORD),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)


class WindowsBackend(Backend):
    name = "windows"

    def __init__(self, on_button, on_log=None, device_cfg=None):
        super().__init__(on_button, on_log, device_cfg)
        self._vendor = int(self.device_cfg.get("vendor_id", DEVICE_VENDOR_ID))
        self._product = int(self.device_cfg.get("product_id", DEVICE_PRODUCT_ID))
        self._last_remote_event = 0.0
        self._hook = None
        self._hook_proc = None
        self._hook_thread = None
        self._hook_tid = 0
        self._hid_threads: list[threading.Thread] = []
        self._hid_handles: list = []
        self._devices_found: list[str] = []
        self._note = ""
        self._user32 = None
        self._parser_lock = threading.Lock()
        self._parser = ReportParser()

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        if sys.platform != "win32":
            self._note = "Windows backend only runs on Windows"
            return
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._running = True
        if hid is None:
            self._note = "python 'hid' package missing (pip install hid)"
            self.on_log("error", self._note)
        else:
            self._start_hid()
        self._start_hook()

    def stop(self) -> None:
        self._running = False
        for dev in list(self._hid_handles):
            try:
                dev.close()
            except Exception:
                pass
        self._hid_handles.clear()
        if self._hook_thread is not None and self._hook_tid:
            try:
                self._user32.PostThreadMessageW(self._hook_tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        for thread in self._hid_threads:
            thread.join(timeout=1)

    # ------------------------------------------------------------------- HID
    def _start_hid(self) -> None:
        try:
            infos = hid.enumerate(self._vendor, self._product)
        except Exception as exc:  # noqa: BLE001
            self.on_log("warn", f"hid enumerate failed: {exc}")
            return
        if not infos:
            self._note = "remote not found"
        seen_paths = set()
        for info in infos:
            path = info.get("path")
            if not path or path in seen_paths:
                continue
            seen_paths.add(path)
            label = f"usage {info.get('usage_page', 0):#06x}:{info.get('usage', 0):#04x}"
            try:
                dev = hid.device()
                dev.open_path(path)
                dev.set_nonblocking(1)
            except Exception as exc:  # noqa: BLE001
                self.on_log("warn", f"cannot open {label}: {exc}")
                continue
            self._hid_handles.append(dev)
            self._devices_found.append(label)
            thread = threading.Thread(target=self._hid_loop, args=(dev, label), daemon=True)
            thread.start()
            self._hid_threads.append(thread)

    def _hid_loop(self, dev, label: str) -> None:
        while self._running:
            try:
                data = dev.read(64, timeout_ms=100)
            except Exception:
                time.sleep(0.2)
                continue
            if not data:
                continue
            with self._parser_lock:
                events = self._parser.feed(data)
            if events:
                self._last_remote_event = time.time()
                for button, pressed in events:
                    self.on_button(button, pressed)

    # ------------------------------------------------------------------ hook
    def _start_hook(self) -> None:
        self._hook_proc = HOOKPROC(self._hook_callback)
        self._hook_thread = threading.Thread(target=self._hook_loop, name="win-key-hook", daemon=True)
        self._hook_thread.start()

    def _hook_loop(self) -> None:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._hook_tid = kernel32.GetCurrentThreadId()
        self._hook = self._user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc, None, 0)
        if not self._hook:
            self.on_log("warn", "could not install keyboard hook")
            return
        msg = MSG()
        while self._running:
            ret = self._user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret <= 0:
                break
            self._user32.TranslateMessage(ctypes.byref(msg))
            self._user32.DispatchMessageW(ctypes.byref(msg))
        try:
            self._user32.UnhookWindowsHookEx(self._hook)
        except Exception:
            pass

    def _hook_callback(self, n_code, w_param, l_param):
        try:
            if n_code >= 0 and self._capture and (time.time() - self._last_remote_event) < 0.35:
                kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if kb.vkCode in REMOTE_VKS:
                    return 1
        except Exception:
            pass
        return self._user32.CallNextHookEx(None, n_code, w_param, l_param)

    # ----------------------------------------------------------------- output
    def _send_input(self, vk: int, extended: bool, keyup: bool) -> None:
        flags = 0
        if extended:
            flags |= KEYEVENTF_EXTENDEDKEY
        if keyup:
            flags |= KEYEVENTF_KEYUP
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.ki = KEYBDINPUT(vk, 0, flags, 0, None)
        self._user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def send_key(self, combo: str) -> None:
        codes = keycodes.windows_vk_codes(combo)
        for vk, ext in codes:
            self._send_input(vk, ext, False)
        time.sleep(0.03)
        for vk, ext in reversed(codes):
            self._send_input(vk, ext, True)

    def send_native(self, button: str) -> None:
        entry = NATIVE_VK.get(button)
        if entry is None:
            return
        vk, ext = entry
        self._send_input(vk, ext, False)
        time.sleep(0.02)
        self._send_input(vk, ext, True)

    def type_text(self, text: str) -> None:
        data = text.encode("utf-16-le")
        for index in range(0, len(data), 2):
            unit = data[index] | (data[index + 1] << 8)
            for keyup in (False, True):
                flags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if keyup else 0)
                inp = INPUT(type=INPUT_KEYBOARD)
                inp.ki = KEYBDINPUT(0, unit, flags, 0, None)
                self._user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
            time.sleep(0.002)

    # ----------------------------------------------------------------- status
    def status(self) -> dict:
        return {
            "backend": self.name,
            "connected": bool(self._devices_found),
            "capture": self._capture,
            "devices": list(self._devices_found),
            "note": self._note,
        }

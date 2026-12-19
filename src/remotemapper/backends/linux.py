"""Linux backend: evdev for keys, hidraw for app buttons, uinput for output."""
from __future__ import annotations

import os
import select
import threading
import time

from .. import keycodes
from ..buttons import (
    HID_APP_CODES,
    LINUX_CODE_TO_BUTTON,
    LINUX_KEYCODES,
)
from .base import Backend

try:
    from evdev import InputDevice, UInput, ecodes, list_devices
except ImportError:  # pragma: no cover - only importable on Linux with python-evdev
    InputDevice = None
    UInput = None
    ecodes = None
    list_devices = None

EV_KEY = 1
SYN_REPORT = 0


class LinuxBackend(Backend):
    name = "linux"

    def __init__(self, on_button, on_log=None, device_cfg=None):
        super().__init__(on_button, on_log, device_cfg)
        self._uniq = str(self.device_cfg.get("uniq", "f8:fc:e1:b6:45:f5"))
        self._names = set(self.device_cfg.get("names", ["AR Keyboard", "AR"]))
        self._vendor = int(self.device_cfg.get("vendor_id", 0x0171))
        self._product = int(self.device_cfg.get("product_id", 0x0421))
        self._devices: dict[str, dict] = {}
        self._hid_fd: int | None = None
        self._hid_held: str | None = None
        self._hid_warned = False
        self._thread: threading.Thread | None = None
        self._ui = None
        self._ui_lock = threading.Lock()
        self._last_scan = 0.0
        self._note = ""

    # ------------------------------------------------------------- lifecycle
    def start(self) -> None:
        if InputDevice is None:
            self._note = "python-evdev is not installed (pip install evdev)"
            self.on_log("error", self._note)
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="linux-backend", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2)
        for path in list(self._devices):
            self._drop(path)
        self._close_hid()
        with self._ui_lock:
            if self._ui is not None:
                try:
                    self._ui.close()
                except OSError:
                    pass
                self._ui = None

    # ---------------------------------------------------------------- capture
    def _apply_capture(self) -> None:
        for path, rec in list(self._devices.items()):
            if rec["grabbed"] == self._capture:
                continue
            try:
                if self._capture:
                    rec["dev"].grab()
                else:
                    rec["dev"].ungrab()
                rec["grabbed"] = self._capture
            except OSError as exc:
                self.on_log("warn", f"cannot grab {rec['name']}: {exc}")

    # ------------------------------------------------------------- discovery
    def _scan(self) -> None:
        self._last_scan = time.time()
        try:
            paths = list_devices()
        except OSError:
            paths = []
        seen = set()
        for path in paths:
            try:
                dev = InputDevice(path)
            except OSError:
                continue
            id_ok = ((dev.uniq or "") == self._uniq) or (
                dev.info.vendor == self._vendor and dev.info.product == self._product
            )
            if dev.name in self._names and id_ok:
                if path in self._devices:
                    dev.close()
                    seen.add(path)
                    continue
                self._devices[path] = {"dev": dev, "name": dev.name, "grabbed": False}
                seen.add(path)
            else:
                dev.close()
        for path in list(self._devices):
            if path not in seen:
                self._drop(path)
        self._open_hid()

    def _drop(self, path: str) -> None:
        rec = self._devices.pop(path, None)
        if rec is None:
            return
        try:
            if rec["grabbed"]:
                rec["dev"].ungrab()
        except OSError:
            pass
        try:
            rec["dev"].close()
        except OSError:
            pass

    def _find_hidraw(self) -> str | None:
        if os.path.exists("/dev/firetv-remote"):
            return "/dev/firetv-remote"
        try:
            entries = os.listdir("/sys/class/hidraw")
        except OSError:
            return None
        modalias = f"hid:b0005g0001v{self._vendor:08x}p{self._product:08x}"
        for entry in entries:
            try:
                with open(f"/sys/class/hidraw/{entry}/device/uevent", encoding="utf-8") as f:
                    data = f.read()
            except OSError:
                continue
            if f"HID_UNIQ={self._uniq}" in data or modalias in data:
                return f"/dev/{entry}"
        return None

    def _open_hid(self) -> None:
        if self._hid_fd is not None:
            return
        path = self._find_hidraw()
        if not path:
            return
        try:
            self._hid_fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except OSError as exc:
            if not self._hid_warned:
                self._hid_warned = True
                self.on_log("warn", f"cannot read {path}: {exc} (app buttons need hidraw access)")
            self._hid_fd = None

    def _close_hid(self) -> None:
        if self._hid_fd is not None:
            try:
                os.close(self._hid_fd)
            except OSError:
                pass
            self._hid_fd = None
        self._hid_held = None

    # ---------------------------------------------------------------- reading
    def _run(self) -> None:
        while self._running:
            if time.time() - self._last_scan >= 2.0:
                self._scan()
            self._apply_capture()
            fds = [rec["dev"].fd for rec in self._devices.values()]
            if self._hid_fd is not None:
                fds.append(self._hid_fd)
            if not fds:
                time.sleep(0.1)
                continue
            try:
                ready, _, _ = select.select(fds, [], [], 0.1)
            except (OSError, ValueError):
                time.sleep(0.05)
                continue
            if not ready:
                continue
            if self._hid_fd is not None and self._hid_fd in ready:
                self._read_hid()
            by_fd = {rec["dev"].fd: path for path, rec in self._devices.items()}
            for fd in ready:
                path = by_fd.get(fd)
                if path is None or path not in self._devices:
                    continue
                try:
                    events = list(self._devices[path]["dev"].read())
                except OSError:
                    self._drop(path)
                    continue
                for ev in events:
                    if ev.type != EV_KEY or ev.value not in (0, 1):
                        continue
                    button = LINUX_CODE_TO_BUTTON.get(ev.code)
                    if button:
                        self.on_button(button, ev.value == 1)

    def _read_hid(self) -> None:
        try:
            data = os.read(self._hid_fd, 256)
        except BlockingIOError:
            return
        except OSError:
            self._close_hid()
            return
        if len(data) < 2 or data[0] != 0xEF:
            return
        code = data[1]
        if code == 0:
            if self._hid_held is not None:
                button, self._hid_held = self._hid_held, None
                self.on_button(button, False)
            return
        button = HID_APP_CODES.get(code)
        if button is None:
            return
        if self._hid_held == button:
            return
        if self._hid_held is not None:
            self.on_button(self._hid_held, False)
        self._hid_held = button
        self.on_button(button, True)

    # ----------------------------------------------------------------- output
    def _ensure_ui(self):
        with self._ui_lock:
            if self._ui is None:
                if UInput is None:
                    raise RuntimeError("python-evdev is not installed")
                keys = set(LINUX_KEYCODES.values()) | set(keycodes.LINUX_KEYCODES.values())
                keys |= set(keycodes.LINUX_MODIFIERS.values())
                self._ui = UInput(
                    {ecodes.EV_KEY: sorted(keys)},
                    name="FireTV Remote Mapper",
                    bustype=0x03,
                    vendor=0x0171,
                    product=0x0421,
                )
            return self._ui

    def send_key(self, combo: str) -> None:
        codes = keycodes.linux_evdev_codes(combo)
        ui = self._ensure_ui()
        with self._ui_lock:
            for code in codes:
                ui.write(ecodes.EV_KEY, code, 1)
                ui.syn()
            time.sleep(0.03)
            for code in reversed(codes):
                ui.write(ecodes.EV_KEY, code, 0)
                ui.syn()

    def send_native(self, button: str) -> None:
        code = LINUX_KEYCODES.get(button)
        if code is None:
            return
        ui = self._ensure_ui()
        with self._ui_lock:
            ui.write(ecodes.EV_KEY, code, 1)
            ui.syn()
            time.sleep(0.02)
            ui.write(ecodes.EV_KEY, code, 0)
            ui.syn()

    def type_text(self, text: str) -> None:
        keys = keycodes.linux_text_keys(text)
        if not keys:
            return
        shift = keycodes.LINUX_MODIFIERS["shift"]
        ui = self._ensure_ui()
        with self._ui_lock:
            for code, needs_shift in keys:
                if needs_shift:
                    ui.write(ecodes.EV_KEY, shift, 1)
                ui.write(ecodes.EV_KEY, code, 1)
                ui.syn()
                ui.write(ecodes.EV_KEY, code, 0)
                if needs_shift:
                    ui.write(ecodes.EV_KEY, shift, 0)
                ui.syn()
                time.sleep(0.004)

    # ----------------------------------------------------------------- status
    def status(self) -> dict:
        return {
            "backend": self.name,
            "connected": bool(self._devices),
            "capture": self._capture,
            "devices": sorted(rec["name"] for rec in self._devices.values()),
            "note": self._note,
        }

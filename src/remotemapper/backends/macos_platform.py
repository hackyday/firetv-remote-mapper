"""ctypes bindings for the macOS IOKit HID manager and Quartz event APIs."""
from __future__ import annotations

import ctypes
import subprocess
import time
from ctypes import (
    POINTER,
    c_char_p,
    c_int32,
    c_long,
    c_uint8,
    c_uint16,
    c_uint32,
    c_uint64,
    c_void_p,
)

_kCFStringEncodingUTF8 = 0x08000100
_kCFNumberSInt32Type = 3
_kIOHIDOptionsTypeNone = 0
_kIOHIDOptionsTypeSeizeDevice = 1
_kCGHIDEventTap = 0

_MATCH_CB = ctypes.CFUNCTYPE(None, c_void_p, c_int32, c_void_p, c_void_p)
_REPORT_CB = ctypes.CFUNCTYPE(
    None, c_void_p, c_int32, c_void_p, c_uint32, c_uint32, POINTER(c_uint8), c_long
)


class _CallbacksOpaque(ctypes.Structure):
    _fields_ = [("data", ctypes.c_byte * 128)]


class IOKitHID:
    """Owns an IOHIDManager on a dedicated run loop thread."""

    def __init__(self, vendor_id: int, product_id: int, on_report, on_match, on_log):
        self._vendor_id = vendor_id
        self._product_id = product_id
        self._on_report_cb = on_report
        self._on_match_cb = on_match
        self._on_log = on_log
        self._seize = True
        self._manager = None
        self._runloop = None
        self._mode = None
        self._buffers: list = []
        self._devices: list = []

        self._cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self._io = ctypes.CDLL("/System/Library/Frameworks/IOKit.framework/IOKit")
        self._cfg = self._cf
        self._configure()

        self._match_keep = _MATCH_CB(self._matching_callback)
        self._report_keep = _REPORT_CB(self._report_callback)

    def _configure(self) -> None:
        cf, io = self._cf, self._io
        cf.CFRunLoopGetCurrent.restype = c_void_p
        cf.CFRunLoopRun.restype = None
        cf.CFRunLoopStop.argtypes = [c_void_p]
        cf.CFStringCreateWithCString.restype = c_void_p
        cf.CFStringCreateWithCString.argtypes = [c_void_p, c_char_p, c_uint32]
        cf.CFNumberCreate.restype = c_void_p
        cf.CFNumberCreate.argtypes = [c_void_p, ctypes.c_int, c_void_p]
        cf.CFDictionaryCreate.restype = c_void_p
        cf.CFDictionaryCreate.argtypes = [
            c_void_p, POINTER(c_void_p), POINTER(c_void_p), c_long, c_void_p, c_void_p,
        ]
        cf.CFRelease.argtypes = [c_void_p]

        io.IOHIDManagerCreate.restype = c_void_p
        io.IOHIDManagerCreate.argtypes = [c_void_p, c_uint32]
        io.IOHIDManagerSetDeviceMatching.argtypes = [c_void_p, c_void_p]
        io.IOHIDManagerRegisterDeviceMatchingCallback.argtypes = [c_void_p, _MATCH_CB, c_void_p]
        io.IOHIDManagerRegisterDeviceRemovalCallback.argtypes = [c_void_p, _MATCH_CB, c_void_p]
        io.IOHIDManagerScheduleWithRunLoop.argtypes = [c_void_p, c_void_p, c_void_p]
        io.IOHIDManagerOpen.restype = c_int32
        io.IOHIDManagerOpen.argtypes = [c_void_p, c_uint32]
        io.IOHIDManagerClose.restype = c_int32
        io.IOHIDManagerClose.argtypes = [c_void_p, c_uint32]
        io.IOHIDDeviceOpen.restype = c_int32
        io.IOHIDDeviceOpen.argtypes = [c_void_p, c_uint32]
        io.IOHIDDeviceClose.restype = c_int32
        io.IOHIDDeviceClose.argtypes = [c_void_p, c_uint32]
        io.IOHIDDeviceRegisterInputReportCallback.argtypes = [
            c_void_p, POINTER(c_uint8), c_long, _REPORT_CB, c_void_p,
        ]
        io.IOHIDDeviceScheduleWithRunLoop.argtypes = [c_void_p, c_void_p, c_void_p]

    def _cfstring(self, text: str) -> int:
        return self._cf.CFStringCreateWithCString(None, text.encode("utf-8"), _kCFStringEncodingUTF8)

    def _matching_dictionary(self) -> int:
        cf = self._cf
        keys = (c_void_p * 2)(self._cfstring("VendorID"), self._cfstring("ProductID"))
        vendor = ctypes.c_int32(self._vendor_id)
        product = ctypes.c_int32(self._product_id)
        values = (c_void_p * 2)(
            cf.CFNumberCreate(None, _kCFNumberSInt32Type, ctypes.byref(vendor)),
            cf.CFNumberCreate(None, _kCFNumberSInt32Type, ctypes.byref(product)),
        )
        key_cb = ctypes.addressof(_CallbacksOpaque.in_dll(cf, "kCFTypeDictionaryKeyCallBacks"))
        val_cb = ctypes.addressof(_CallbacksOpaque.in_dll(cf, "kCFTypeDictionaryValueCallBacks"))
        return cf.CFDictionaryCreate(None, keys, values, 2, key_cb, val_cb)

    def run(self) -> None:
        cf, io = self._cf, self._io
        self._runloop = cf.CFRunLoopGetCurrent()
        self._mode = c_void_p.in_dll(cf, "kCFRunLoopDefaultMode").value
        self._manager = io.IOHIDManagerCreate(None, 0)
        matching = self._matching_dictionary()
        io.IOHIDManagerSetDeviceMatching(self._manager, matching)
        io.IOHIDManagerRegisterDeviceMatchingCallback(self._manager, self._match_keep, None)
        io.IOHIDManagerRegisterDeviceRemovalCallback(self._manager, self._match_keep, None)
        io.IOHIDManagerScheduleWithRunLoop(self._manager, self._runloop, self._mode)
        result = io.IOHIDManagerOpen(self._manager, _kIOHIDOptionsTypeNone)
        if result != 0:
            raise RuntimeError(f"IOHIDManagerOpen failed ({result})")
        cf.CFRunLoopRun()

    def stop(self) -> None:
        if self._manager is not None:
            try:
                self._io.IOHIDManagerClose(self._manager, _kIOHIDOptionsTypeNone)
            except Exception:
                pass
        if self._runloop is not None:
            try:
                self._cf.CFRunLoopStop(self._runloop)
            except Exception:
                pass

    def set_seize(self, enabled: bool) -> None:
        self._seize = bool(enabled)
        option = _kIOHIDOptionsTypeSeizeDevice if enabled else None
        for device in list(self._devices):
            try:
                self._io.IOHIDDeviceClose(device, _kIOHIDOptionsTypeNone)
                self._io.IOHIDDeviceOpen(device, option if option is not None else _kIOHIDOptionsTypeNone)
                if self._runloop is not None:
                    self._io.IOHIDDeviceScheduleWithRunLoop(device, self._runloop, self._mode)
            except Exception:
                pass

    # callbacks -------------------------------------------------------------
    def _matching_callback(self, context, result, sender, device) -> None:
        if device is None or not device:
            return
        seize = self._seize
        ret = self._io.IOHIDDeviceOpen(
            device, _kIOHIDOptionsTypeSeizeDevice if seize else _kIOHIDOptionsTypeNone
        )
        seized = seize and ret == 0
        if ret != 0 and seize:
            ret = self._io.IOHIDDeviceOpen(device, _kIOHIDOptionsTypeNone)
        if ret != 0:
            self._on_log("warn", f"IOHIDDeviceOpen failed ({ret})")
            return
        buf = (c_uint8 * 64)()
        self._buffers.append(buf)
        self._devices.append(device)
        self._io.IOHIDDeviceRegisterInputReportCallback(device, buf, 64, self._report_keep, None)
        if self._runloop is not None:
            self._io.IOHIDDeviceScheduleWithRunLoop(device, self._runloop, self._mode)
        self._on_match(seized, "remote HID collection")

    def _report_callback(self, context, result, sender, rtype, report_id, report, length) -> None:
        if length <= 0 or not report:
            return
        body = ctypes.string_at(report, length)
        data = (bytes([report_id & 0xFF]) + body) if report_id else body
        self._on_report_cb(data)


# ---------------------------------------------------------------------------
# Quartz key posting
# ---------------------------------------------------------------------------
_quartz = None
_corefoundation = None


def _load_quartz():
    global _quartz, _corefoundation
    if _quartz is None:
        _quartz = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        _corefoundation = ctypes.CDLL(
            "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )
        _quartz.CGEventCreateKeyboardEvent.restype = c_void_p
        _quartz.CGEventCreateKeyboardEvent.argtypes = [c_void_p, c_uint16, ctypes.c_bool]
        _quartz.CGEventSetFlags.argtypes = [c_void_p, c_uint64]
        _quartz.CGEventPost.argtypes = [c_uint32, c_void_p]
        _quartz.CGEventKeyboardSetUnicodeString.argtypes = [c_void_p, ctypes.c_ulong, POINTER(c_uint16)]
        _corefoundation.CFRelease.argtypes = [c_void_p]
    return _quartz


def post_key(keycode: int, flags: int = 0) -> None:
    quartz = _load_quartz()
    for down in (True, False):
        event = quartz.CGEventCreateKeyboardEvent(None, int(keycode), down)
        if not event:
            continue
        if flags:
            quartz.CGEventSetFlags(event, int(flags))
        quartz.CGEventPost(_kCGHIDEventTap, event)
        _corefoundation.CFRelease(event)
        time.sleep(0.01)


def type_unicode(text: str) -> None:
    quartz = _load_quartz()
    data = text.encode("utf-16-le")
    units = [data[i] | (data[i + 1] << 8) for i in range(0, len(data), 2)]
    for start in range(0, len(units), 20):
        chunk = units[start:start + 20]
        buf = (c_uint16 * len(chunk))(*chunk)
        event = quartz.CGEventCreateKeyboardEvent(None, 0, True)
        if not event:
            continue
        quartz.CGEventKeyboardSetUnicodeString(event, len(chunk), buf)
        quartz.CGEventPost(_kCGHIDEventTap, event)
        _corefoundation.CFRelease(event)
        time.sleep(0.005)


def media_key(name: str) -> None:
    """Control system/media volume and playback via AppleScript."""
    if name == "volume_up":
        script = "set volume output volume ((output volume of (get volume settings)) + 10)"
    elif name == "volume_down":
        script = "set volume output volume ((output volume of (get volume settings)) - 10)"
    elif name == "mute":
        script = "set volume output muted not (output muted of (get volume settings))"
    elif name == "play_pause":
        script = (
            'if application "Music" is running then\n'
            'tell application "Music" to playpause\n'
            'else if application "Spotify" is running then\n'
            'tell application "Spotify" to playpause\nend if'
        )
    elif name == "next_track":
        script = (
            'if application "Music" is running then\n'
            'tell application "Music" to next track\n'
            'else if application "Spotify" is running then\n'
            'tell application "Spotify" to next track\nend if'
        )
    elif name == "prev_track":
        script = (
            'if application "Music" is running then\n'
            'tell application "Music" to previous track\n'
            'else if application "Spotify" is running then\n'
            'tell application "Spotify" to previous track\nend if'
        )
    elif name == "stop":
        script = (
            'if application "Music" is running then\n'
            'tell application "Music" to stop\n'
            'else if application "Spotify" is running then\n'
            'tell application "Spotify" to pause\nend if'
        )
    else:
        return
    try:
        subprocess.run(["osascript", "-e", script], timeout=3, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass

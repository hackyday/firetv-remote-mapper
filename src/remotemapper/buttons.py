"""Remote button definitions and raw HID report parsing."""
from __future__ import annotations

# Physical buttons, in remote order (top to bottom).
BUTTONS = [
    {"id": "power", "label": "Power", "group": "top"},
    {"id": "voice", "label": "Voice", "group": "top"},
    {"id": "up", "label": "D-pad Up", "group": "dpad"},
    {"id": "down", "label": "D-pad Down", "group": "dpad"},
    {"id": "left", "label": "D-pad Left", "group": "dpad"},
    {"id": "right", "label": "D-pad Right", "group": "dpad"},
    {"id": "select", "label": "Select", "group": "dpad"},
    {"id": "back", "label": "Back", "group": "nav"},
    {"id": "home", "label": "Home", "group": "nav"},
    {"id": "menu", "label": "Menu", "group": "nav"},
    {"id": "rewind", "label": "Rewind", "group": "media"},
    {"id": "playpause", "label": "Play/Pause", "group": "media"},
    {"id": "fastforward", "label": "Fast-forward", "group": "media"},
    {"id": "mute", "label": "Mute", "group": "volume"},
    {"id": "volup", "label": "Volume +", "group": "volume"},
    {"id": "voldown", "label": "Volume −", "group": "volume"},
    {"id": "guide", "label": "Guide", "group": "volume"},
    {"id": "prime", "label": "Prime Video", "group": "apps"},
    {"id": "netflix", "label": "Netflix", "group": "apps"},
    {"id": "disney", "label": "Disney+", "group": "apps"},
    {"id": "amazonmusic", "label": "Amazon Music", "group": "apps"},
]

BUTTON_IDS = [b["id"] for b in BUTTONS]
BUTTON_BY_ID = {b["id"]: b for b in BUTTONS}
APP_BUTTONS = {"prime", "netflix", "disney", "amazonmusic"}

# Human-readable hardware identity, shown in the UI.
KEY_INFO = {
    "power": "KEY_POWER (116) · HID 0x07/0x66 · report 0x01",
    "voice": "KEY_SEARCH (217) · HID 0x0C/0x221 · report 0x02",
    "up": "KEY_UP (103) · HID 0x07/0x52 · report 0x01",
    "down": "KEY_DOWN (108) · HID 0x07/0x51 · report 0x01",
    "left": "KEY_LEFT (105) · HID 0x07/0x50 · report 0x01",
    "right": "KEY_RIGHT (106) · HID 0x07/0x4F · report 0x01",
    "select": "KEY_KPENTER (96) · HID 0x07/0x58 · report 0x01",
    "back": "KEY_BACK (158) · HID 0x07/0xF1 · report 0x01",
    "home": "KEY_HOMEPAGE (172) · HID 0x0C/0x223 · report 0x02",
    "menu": "KEY_MENU (139) · HID 0x0C/0x040 · report 0x02",
    "rewind": "KEY_REWIND (168) · HID 0x0C/0x0B4 · report 0x02",
    "playpause": "KEY_PLAYPAUSE (164) · HID 0x0C/0x0CD · report 0x02",
    "fastforward": "KEY_FASTFORWARD (208) · HID 0x0C/0x0B3 · report 0x02",
    "mute": "KEY_MUTE (113) · HID 0x0C/0x0E2 · report 0x02",
    "volup": "KEY_VOLUMEUP (115) · HID 0x0C/0x0E9 · report 0x02",
    "voldown": "KEY_VOLUMEDOWN (114) · HID 0x0C/0x0EA · report 0x02",
    "guide": "KEY_PROGRAM (362) · HID 0x0C/0x08D · report 0x02",
    "prime": "vendor report 0xEF / 0xA1 (no evdev key)",
    "netflix": "vendor report 0xEF / 0xA2 (no evdev key)",
    "disney": "vendor report 0xEF / 0xA3 (no evdev key)",
    "amazonmusic": "vendor report 0xEF / 0xA4 (no evdev key)",
}

# Device identity reported by the Fire TV Alexa Voice Remote (1st gen, 2021).
DEVICE_VENDOR_ID = 0x0171
DEVICE_PRODUCT_ID = 0x0421
DEVICE_UNIQ = "f8:fc:e1:b6:45:f5"
DEVICE_NAMES = ("AR Keyboard", "AR")

# Linux evdev keycodes (linux/input-event-codes.h) for the standard buttons.
LINUX_KEYCODES = {
    "power": 116,
    "voice": 217,
    "up": 103,
    "down": 108,
    "left": 105,
    "right": 106,
    "select": 96,
    "back": 158,
    "home": 172,
    "menu": 139,
    "rewind": 168,
    "playpause": 164,
    "fastforward": 208,
    "mute": 113,
    "volup": 115,
    "voldown": 114,
    "guide": 362,
}
LINUX_CODE_TO_BUTTON = {v: k for k, v in LINUX_KEYCODES.items()}

# HID usages (raw reports, used by the Windows and macOS backends).
# Report ID 1 (keyboard): [modifiers, usage1, usage2]
HID_KEYBOARD_USAGES = {
    0x66: "power",
    0x52: "up",
    0x51: "down",
    0x50: "left",
    0x4F: "right",
    0x58: "select",
    0xF1: "back",
}
# Report ID 2 (consumer control): two 16-bit little-endian usages.
HID_CONSUMER_USAGES = {
    0x221: "voice",
    0x223: "home",
    0x040: "menu",
    0x0B4: "rewind",
    0x0CD: "playpause",
    0x0B3: "fastforward",
    0x0E2: "mute",
    0x0E9: "volup",
    0x0EA: "voldown",
    0x08D: "guide",
}
# Report ID 0xEF (vendor): byte 1 is 0xA1..0xA4 while pressed, 0 when released.
HID_APP_CODES = {
    0xA1: "prime",
    0xA2: "netflix",
    0xA3: "disney",
    0xA4: "amazonmusic",
}


class ReportParser:
    """Turn raw HID input reports into (button, pressed) events.

    A single physical remote exposes several top-level collections, so the
    reports are stateful: each report carries the full set of keys held on
    that collection and the parser emits the difference.
    """

    def __init__(self) -> None:
        self._keyboard = set()
        self._consumer = set()
        self._app = None

    def feed(self, report: bytes | bytearray | list[int]) -> list[tuple[str, bool]]:
        data = bytes(report)
        if not data:
            return []
        report_id = data[0]

        if report_id == 0x01 and len(data) >= 4:
            # Byte 1 is the modifier bitmask; bytes 2-3 are keypad usages.
            current = {u for u in data[2:4] if u != 0}
            events = self._diff(self._keyboard, current, HID_KEYBOARD_USAGES)
            self._keyboard = current
            return events

        if report_id == 0x02 and len(data) >= 5:
            u1 = data[1] | (data[2] << 8)
            u2 = data[3] | (data[4] << 8)
            current = {u for u in (u1, u2) if u != 0}
            events = self._diff(self._consumer, current, HID_CONSUMER_USAGES)
            self._consumer = current
            return events

        if report_id == 0xEF and len(data) >= 2:
            code = data[1]
            if code == 0:
                if self._app is not None:
                    button, self._app = self._app, None
                    return [(button, False)]
                return []
            button = HID_APP_CODES.get(code)
            if button is None:
                return []
            if self._app == button:
                return []
            events = []
            if self._app is not None:
                events.append((self._app, False))
            self._app = button
            events.append((button, True))
            return events

        return []

    @staticmethod
    def _diff(previous, current, mapping):
        events = []
        for usage in previous - current:
            button = mapping.get(usage)
            if button:
                events.append((button, False))
        for usage in current - previous:
            button = mapping.get(usage)
            if button:
                events.append((button, True))
        return events

    def reset(self) -> None:
        self._keyboard.clear()
        self._consumer.clear()
        self._app = None

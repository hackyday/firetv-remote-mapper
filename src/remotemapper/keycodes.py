"""Key / shortcut names and per-platform keycode tables."""
from __future__ import annotations

MODIFIER_ALIASES = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "alt": "alt",
    "option": "alt",
    "opt": "alt",
    "shift": "shift",
    "super": "super",
    "meta": "super",
    "win": "super",
    "windows": "super",
    "cmd": "super",
    "command": "super",
}

KEY_ALIASES = {
    "return": "enter",
    "escape": "esc",
    "del": "delete",
    "ins": "insert",
    "pgup": "pageup",
    "pgdn": "pagedown",
    "prtsc": "printscreen",
    "print": "printscreen",
    "plus": "plus",
    "playpause": "play_pause",
    "play": "play_pause",
    "next": "next_track",
    "nextsong": "next_track",
    "prev": "prev_track",
    "previous": "prev_track",
    "previoussong": "prev_track",
    "volup": "volume_up",
    "voldown": "volume_down",
    "vol_up": "volume_up",
    "vol_down": "volume_down",
    "brightnessup": "brightness_up",
    "brightnessdown": "brightness_down",
    "search": "browser_search",
    "browser_back": "back",
}

MODIFIERS = ("ctrl", "alt", "shift", "super")

# --------------------------------------------------------------------------
# Linux evdev keycodes (linux/input-event-codes.h)
# --------------------------------------------------------------------------
LINUX_KEYCODES = {
    "esc": 1, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9,
    "9": 10, "0": 11, "minus": 12, "equal": 13, "backspace": 14, "tab": 15,
    "q": 16, "w": 17, "e": 18, "r": 19, "t": 20, "y": 21, "u": 22, "i": 23,
    "o": 24, "p": 25, "bracketleft": 26, "bracketright": 27, "enter": 28,
    "a": 30, "s": 31, "d": 32, "f": 33, "g": 34, "h": 35, "j": 36, "k": 37,
    "l": 38, "semicolon": 39, "apostrophe": 40, "grave": 41, "backslash": 43,
    "z": 44, "x": 45, "c": 46, "v": 47, "b": 48, "n": 49, "m": 50,
    "comma": 51, "period": 52, "slash": 53, "plus": 78, "space": 57,
    "capslock": 58, "f1": 59, "f2": 60, "f3": 61, "f4": 62, "f5": 63,
    "f6": 64, "f7": 65, "f8": 66, "f9": 67, "f10": 68, "numlock": 69,
    "scrolllock": 70, "f11": 87, "f12": 88, "kpenter": 96, "printscreen": 99,
    "home": 102, "up": 103, "pageup": 104, "left": 105, "right": 106,
    "end": 107, "down": 108, "pagedown": 109, "insert": 110, "delete": 111,
    "pause": 119, "menu": 139, "play_pause": 164, "next_track": 163,
    "prev_track": 165, "stop": 166, "mute": 113, "volume_down": 114,
    "volume_up": 115, "f13": 183, "f14": 184, "f15": 185, "f16": 186,
    "f17": 187, "f18": 188, "f19": 189, "f20": 190, "f21": 191, "f22": 192,
    "f23": 193, "f24": 194, "browser_search": 217, "brightness_down": 224,
    "brightness_up": 225, "back": 158, "homepage": 172, "sleep": 142,
    "power": 116, "program": 362, "rewind": 168, "fastforward": 208,
}
LINUX_MODIFIERS = {"ctrl": 29, "alt": 56, "shift": 42, "super": 125}

# --------------------------------------------------------------------------
# Windows virtual-key codes: canonical -> (vk, extended)
# --------------------------------------------------------------------------
WINDOWS_KEYCODES = {
    "esc": (0x1B, False), "1": (0x31, False), "2": (0x32, False),
    "3": (0x33, False), "4": (0x34, False), "5": (0x35, False),
    "6": (0x36, False), "7": (0x37, False), "8": (0x38, False),
    "9": (0x39, False), "0": (0x30, False), "minus": (0xBD, False),
    "equal": (0xBB, False), "backspace": (0x08, False), "tab": (0x09, False),
    "q": (0x51, False), "w": (0x57, False), "e": (0x45, False),
    "r": (0x52, False), "t": (0x54, False), "y": (0x59, False),
    "u": (0x55, False), "i": (0x49, False), "o": (0x4F, False),
    "p": (0x50, False), "bracketleft": (0xDB, False),
    "bracketright": (0xDD, False), "enter": (0x0D, False),
    "a": (0x41, False), "s": (0x53, False), "d": (0x44, False),
    "f": (0x46, False), "g": (0x47, False), "h": (0x48, False),
    "j": (0x4A, False), "k": (0x4B, False), "l": (0x4C, False),
    "semicolon": (0xBA, False), "apostrophe": (0xDE, False),
    "grave": (0xC0, False), "backslash": (0xDC, False),
    "z": (0x5A, False), "x": (0x58, False), "c": (0x43, False),
    "v": (0x56, False), "b": (0x42, False), "n": (0x4E, False),
    "m": (0x4D, False), "comma": (0xBC, False), "period": (0xBE, False),
    "slash": (0xBF, False), "plus": (0xBB, False), "space": (0x20, False),
    "capslock": (0x14, False), "numlock": (0x90, True), "scrolllock": (0x91, False),
    "printscreen": (0x2C, True), "home": (0x24, True), "up": (0x26, True),
    "pageup": (0x21, True), "left": (0x25, True), "right": (0x27, True),
    "end": (0x23, True), "down": (0x28, True), "pagedown": (0x22, True),
    "insert": (0x2D, True), "delete": (0x2E, True), "pause": (0x13, False),
    "menu": (0x5D, True), "kpenter": (0x0D, True),
    "f1": (0x70, False), "f2": (0x71, False), "f3": (0x72, False),
    "f4": (0x73, False), "f5": (0x74, False), "f6": (0x75, False),
    "f7": (0x76, False), "f8": (0x77, False), "f9": (0x78, False),
    "f10": (0x79, False), "f11": (0x7A, False), "f12": (0x7B, False),
    "f13": (0x7C, False), "f14": (0x7D, False), "f15": (0x7E, False),
    "f16": (0x7F, False), "f17": (0x80, False), "f18": (0x81, False),
    "f19": (0x82, False), "f20": (0x83, False), "f21": (0x84, False),
    "f22": (0x85, False), "f23": (0x86, False), "f24": (0x87, False),
    "play_pause": (0xB3, True), "next_track": (0xB0, True),
    "prev_track": (0xB1, True), "stop": (0xB2, True),
    "volume_up": (0xAF, True), "volume_down": (0xAE, True),
    "mute": (0xAD, True), "browser_search": (0xAA, True),
    "browser_home": (0xAC, True), "back": (0xA6, True),
}
WINDOWS_MODIFIERS = {
    "ctrl": (0x11, False), "alt": (0x12, False), "shift": (0x10, False),
    "super": (0x5B, True),
}

# --------------------------------------------------------------------------
# macOS virtual key codes (HIToolbox Events.h / Carbon)
# --------------------------------------------------------------------------
MACOS_KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8,
    "v": 9, "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17,
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "equal": 24,
    "9": 25, "7": 26, "minus": 27, "8": 28, "0": 29, "bracketright": 30,
    "o": 31, "u": 32, "bracketleft": 33, "i": 34, "p": 35, "enter": 36,
    "l": 37, "j": 38, "apostrophe": 39, "k": 40, "semicolon": 41,
    "backslash": 42, "comma": 43, "slash": 44, "n": 45, "m": 46,
    "period": 47, "tab": 48, "space": 49, "grave": 50, "backspace": 51,
    "esc": 53, "capslock": 57, "kpenter": 76, "f17": 64, "f18": 79, "f19": 80,
    "f20": 90, "f5": 96, "f6": 97, "f7": 98, "f3": 99, "f8": 100,
    "f9": 101, "f11": 103, "f13": 105, "f16": 106, "f14": 107, "f10": 109,
    "f12": 111, "f15": 113, "home": 115, "pageup": 116, "delete": 117,
    "f4": 118, "end": 119, "f2": 120, "pagedown": 121, "f1": 122,
    "left": 123, "right": 124, "down": 125, "up": 126,
}
MACOS_MODIFIERS = {
    "ctrl": 0x40000, "alt": 0x80000, "shift": 0x20000, "super": 0x100000,
}


def parse_combo(combo: str) -> tuple[list[str], str]:
    """Split 'ctrl+alt+t' into (['ctrl', 'alt'], 't')."""
    if not isinstance(combo, str):
        raise ValueError("shortcut must be text")
    raw = combo.strip().lower()
    if not raw:
        raise ValueError("empty shortcut")
    if raw.endswith("++"):
        parts = [p for p in raw[:-2].split("+") if p] + ["plus"]
    else:
        parts = [p.strip() for p in raw.split("+") if p.strip()]
    if not parts:
        raise ValueError("empty shortcut")
    mods: list[str] = []
    key: str | None = None
    for part in parts:
        if part in MODIFIER_ALIASES:
            mod = MODIFIER_ALIASES[part]
            if mod not in mods:
                mods.append(mod)
            continue
        if key is not None:
            raise ValueError(f"more than one key in shortcut: {combo!r}")
        key = KEY_ALIASES.get(part, part)
    if key is None:
        raise ValueError(f"shortcut has modifiers but no key: {combo!r}")
    return mods, key


def normalize_combo(combo: str) -> str:
    mods, key = parse_combo(combo)
    order = [m for m in MODIFIERS if m in mods]
    return "+".join(order + [key])


def linux_evdev_codes(combo: str) -> list[int]:
    """Return evdev codes to press (modifiers first) for a shortcut."""
    mods, key = parse_combo(combo)
    codes = [LINUX_MODIFIERS[m] for m in mods]
    if key not in LINUX_KEYCODES:
        raise KeyError(f"unknown key on Linux: {key}")
    codes.append(LINUX_KEYCODES[key])
    return codes


def windows_vk_codes(combo: str) -> list[tuple[int, bool]]:
    mods, key = parse_combo(combo)
    codes = [WINDOWS_MODIFIERS[m] for m in mods]
    if key not in WINDOWS_KEYCODES:
        raise KeyError(f"unknown key on Windows: {key}")
    codes.append(WINDOWS_KEYCODES[key])
    return codes


def macos_key(combo: str) -> tuple[int, int]:
    """Return (modifier_flags, virtual_keycode) for a shortcut."""
    mods, key = parse_combo(combo)
    flags = 0
    for m in mods:
        flags |= MACOS_MODIFIERS[m]
    if key not in MACOS_KEYCODES:
        raise KeyError(f"unknown key on macOS: {key}")
    return flags, MACOS_KEYCODES[key]


# US-layout character -> (linux evdev code, needs_shift)
_LINUX_CHAR_MAP: dict[str, tuple[int, bool]] = {}
for _ch in "abcdefghijklmnopqrstuvwxyz":
    _LINUX_CHAR_MAP[_ch] = (LINUX_KEYCODES[_ch], False)
    _LINUX_CHAR_MAP[_ch.upper()] = (LINUX_KEYCODES[_ch], True)
for _ch in "1234567890":
    _LINUX_CHAR_MAP[_ch] = (LINUX_KEYCODES[_ch], False)
for _ch, _plain in zip(
    "!@#$%^&*()", "1234567890"
):
    _LINUX_CHAR_MAP[_ch] = (LINUX_KEYCODES[_plain], True)
for _ch, _name, _shift in [
    (" ", "space", False), ("\n", "enter", False), ("\t", "tab", False),
    ("-", "minus", False), ("_", "minus", True), ("=", "equal", False),
    ("+", "equal", True), ("[", "bracketleft", False),
    ("{", "bracketleft", True), ("]", "bracketright", False),
    ("}", "bracketright", True), ("\\", "backslash", False),
    ("|", "backslash", True), (";", "semicolon", False),
    (":", "semicolon", True), ("'", "apostrophe", False),
    ('"', "apostrophe", True), ("`", "grave", False), ("~", "grave", True),
    (",", "comma", False), ("<", "comma", True), (".", "period", False),
    (">", "period", True), ("/", "slash", False), ("?", "slash", True),
]:
    _LINUX_CHAR_MAP[_ch] = (LINUX_KEYCODES[_name], _shift)


def linux_text_keys(text: str) -> list[tuple[int, bool]]:
    """Translate text to (evdev_code, shift) using a US keymap."""
    out = []
    for ch in text:
        entry = _LINUX_CHAR_MAP.get(ch)
        if entry is None:
            continue
        out.append(entry)
    return out

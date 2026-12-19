"""Configuration schema, defaults, presets and persistence."""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile

from .buttons import BUTTON_IDS, DEVICE_NAMES, DEVICE_PRODUCT_ID, DEVICE_UNIQ, DEVICE_VENDOR_ID
from .platform_actions import SYSTEM_ACTION_LABELS, SYSTEM_ACTIONS

PLATFORMS = ("linux", "windows", "macos")
CONFIG_VERSION = 1

ACTION_TYPES = [
    {
        "type": "none",
        "label": "Do nothing",
        "fields": [],
    },
    {
        "type": "passthrough",
        "label": "Native button (pass through)",
        "fields": [],
    },
    {
        "type": "key",
        "label": "Send key / shortcut",
        "fields": [
            {
                "name": "keys",
                "label": "Keys",
                "type": "text",
                "placeholder": "ctrl+alt+t",
                "hint": "Join with +: ctrl+shift+s, super+d, alt+tab, f13, play_pause, volume_up …",
            }
        ],
    },
    {
        "type": "text",
        "label": "Type text",
        "fields": [
            {"name": "text", "label": "Text", "type": "textarea", "placeholder": "Hello from the remote"}
        ],
    },
    {
        "type": "app",
        "label": "Launch application",
        "fields": [
            {
                "name": "target",
                "label": "Application or path",
                "type": "text",
                "placeholder": "firefox  ·  /usr/bin/code  ·  TextEdit",
            }
        ],
    },
    {
        "type": "url",
        "label": "Open URL",
        "fields": [
            {"name": "url", "label": "URL", "type": "text", "placeholder": "https://www.netflix.com"}
        ],
    },
    {
        "type": "command",
        "label": "Run command",
        "fields": [
            {
                "name": "command",
                "label": "Shell command",
                "type": "text",
                "placeholder": "notify-send 'Hello from the remote'",
                "hint": "Runs in the system shell. Use the OS tabs above to give each platform its own command.",
            }
        ],
    },
    {
        "type": "system",
        "label": "System action",
        "fields": [
            {
                "name": "action",
                "label": "Action",
                "type": "select",
                "options": [[aid, label] for aid, label in SYSTEM_ACTIONS],
            }
        ],
    },
    {
        "type": "clipboard",
        "label": "Copy to clipboard",
        "fields": [{"name": "text", "label": "Text", "type": "textarea"}],
    },
    {
        "type": "macro",
        "label": "Macro (sequence of steps)",
        "fields": [
            {
                "name": "steps",
                "label": "Steps — one per line",
                "type": "lines",
                "placeholder": (
                    "key ctrl+alt+t\n"
                    "delay 400\n"
                    "text hello world\n"
                    "url https://example.com\n"
                    "app firefox\n"
                    "system screenshot\n"
                    "command echo done"
                ),
                "hint": "Verbs: key, text, delay <ms>, app, url, command, system, clipboard. Lines starting with # are ignored.",
            }
        ],
    },
]

ACTION_TYPE_BY_ID = {a["type"]: a for a in ACTION_TYPES}
MACRO_VERBS = {"key", "text", "delay", "app", "url", "command", "system", "clipboard"}


def parse_macro_line(line: str) -> dict | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    verb, _, rest = stripped.partition(" ")
    verb = verb.lower()
    rest = rest.strip()
    if verb == "delay":
        try:
            ms = int(rest)
        except ValueError as exc:
            raise ValueError(f"delay needs milliseconds: {line!r}") from exc
        return {"type": "delay", "ms": max(0, min(ms, 600000))}
    if verb == "key":
        return {"type": "key", "keys": rest}
    if verb == "text":
        return {"type": "text", "text": rest}
    if verb == "app":
        return {"type": "app", "target": rest}
    if verb == "url":
        return {"type": "url", "url": rest}
    if verb == "command":
        return {"type": "command", "command": rest}
    if verb == "system":
        if rest not in SYSTEM_ACTION_LABELS:
            raise ValueError(f"unknown system action: {rest!r}")
        return {"type": "system", "action": rest}
    if verb == "clipboard":
        return {"type": "clipboard", "text": rest}
    raise ValueError(f"unknown macro verb {verb!r} in line {line!r}")


def parse_macro_lines(lines) -> list[dict]:
    if isinstance(lines, str):
        lines = lines.splitlines()
    steps = []
    for line in lines:
        step = parse_macro_line(line)
        if step is not None:
            steps.append(step)
    return steps


def macro_lines(steps: list[dict]) -> str:
    out = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        kind = step.get("type")
        if kind == "delay":
            out.append(f"delay {step.get('ms', 0)}")
        elif kind == "key":
            out.append(f"key {step.get('keys', '')}")
        elif kind == "text":
            out.append(f"text {step.get('text', '')}")
        elif kind == "app":
            out.append(f"app {step.get('target', '')}")
        elif kind == "url":
            out.append(f"url {step.get('url', '')}")
        elif kind == "command":
            out.append(f"command {step.get('command', '')}")
        elif kind == "system":
            out.append(f"system {step.get('action', '')}")
        elif kind == "clipboard":
            out.append(f"clipboard {step.get('text', '')}")
    return "\n".join(out)


def normalize_action(action, allow_macro: bool = True) -> dict:
    if not isinstance(action, dict):
        return {"type": "none"}
    kind = action.get("type")
    if kind not in ACTION_TYPE_BY_ID:
        return {"type": "none"}
    if kind == "none" or kind == "passthrough":
        return {"type": kind}
    if kind == "key":
        return {"type": "key", "keys": str(action.get("keys", "") or "").strip()}
    if kind == "text":
        return {"type": "text", "text": str(action.get("text", "") or "")}
    if kind == "app":
        return {"type": "app", "target": str(action.get("target", "") or "").strip()}
    if kind == "url":
        return {"type": "url", "url": str(action.get("url", "") or "").strip()}
    if kind == "command":
        return {"type": "command", "command": str(action.get("command", "") or "").strip()}
    if kind == "system":
        aid = action.get("action")
        if aid not in SYSTEM_ACTION_LABELS:
            aid = "lock"
        return {"type": "system", "action": aid}
    if kind == "clipboard":
        return {"type": "clipboard", "text": str(action.get("text", "") or "")}
    if kind == "macro":
        steps_in = action.get("steps", [])
        if isinstance(steps_in, str):
            steps = []
            for line in steps_in.splitlines():
                try:
                    step = parse_macro_line(line)
                except ValueError:
                    continue
                if step is not None:
                    steps.append(step)
        elif isinstance(steps_in, list):
            steps = []
            for item in steps_in:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "delay":
                    try:
                        ms = int(item.get("ms", 0))
                    except (TypeError, ValueError):
                        ms = 0
                    steps.append({"type": "delay", "ms": max(0, min(ms, 600000))})
                else:
                    step = normalize_action(item, allow_macro=False)
                    if step["type"] not in ("none", "macro"):
                        steps.append(step)
        else:
            steps = []
        if not allow_macro:
            return {"type": "none"}
        return {"type": "macro", "steps": steps}
    return {"type": "none"}


def normalize_mapping_entry(entry) -> dict:
    if isinstance(entry, dict) and "type" in entry:
        entry = {"default": entry}
    if not isinstance(entry, dict):
        entry = {}
    out = {"default": normalize_action(entry.get("default"))}
    for platform in PLATFORMS:
        if entry.get(platform) is not None:
            out[platform] = normalize_action(entry.get(platform))
    return out


def _native_preset() -> dict:
    mappings = {}
    for button in BUTTON_IDS:
        mappings[button] = {"default": {"type": "passthrough"}}
    app_urls = {
        "prime": "https://www.primevideo.com/",
        "netflix": "https://www.netflix.com/",
        "disney": "https://www.disneyplus.com/",
        "amazonmusic": "https://music.amazon.com/",
    }
    for button, url in app_urls.items():
        mappings[button] = {"default": {"type": "url", "url": url}}
    return mappings


def _media_preset() -> dict:
    mappings = _native_preset()
    mappings["power"] = {"default": {"type": "system", "action": "lock"}}
    mappings["voice"] = {"default": {"type": "url", "url": "https://www.google.com/"}}
    mappings["home"] = {"default": {"type": "system", "action": "show_desktop"}}
    mappings["menu"] = {"default": {"type": "system", "action": "task_view"}}
    mappings["rewind"] = {"default": {"type": "system", "action": "prev_track"}}
    mappings["playpause"] = {"default": {"type": "system", "action": "play_pause"}}
    mappings["fastforward"] = {"default": {"type": "system", "action": "next_track"}}
    mappings["guide"] = {"default": {"type": "system", "action": "settings"}}
    return mappings


PRESETS = [
    {"id": "native", "label": "Native buttons + app launchers"},
    {"id": "media", "label": "Media center"},
]


def preset_mappings(preset_id: str) -> dict:
    if preset_id == "media":
        return _media_preset()
    return _native_preset()


def default_config() -> dict:
    return {
        "version": CONFIG_VERSION,
        "device": {
            "uniq": DEVICE_UNIQ,
            "names": list(DEVICE_NAMES),
            "vendor_id": DEVICE_VENDOR_ID,
            "product_id": DEVICE_PRODUCT_ID,
        },
        "settings": {
            "capture_on_start": True,
        },
        "mappings": _native_preset(),
    }


def normalize_config(raw) -> dict:
    base = default_config()
    if not isinstance(raw, dict):
        return base
    device = raw.get("device")
    if isinstance(device, dict):
        for key in ("uniq", "names", "vendor_id", "product_id"):
            if key in device:
                base["device"][key] = device[key]
    settings = raw.get("settings")
    if isinstance(settings, dict) and isinstance(settings.get("capture_on_start"), bool):
        base["settings"]["capture_on_start"] = settings["capture_on_start"]
    mappings = raw.get("mappings")
    if isinstance(mappings, dict):
        for button in BUTTON_IDS:
            if button in mappings:
                base["mappings"][button] = normalize_mapping_entry(mappings[button])
    return base


def resolve_action(config: dict, button: str, platform: str) -> dict:
    entry = config.get("mappings", {}).get(button)
    if not isinstance(entry, dict):
        return {"type": "none"}
    action = entry.get(platform)
    if action is None:
        action = entry.get("default")
    return normalize_action(action)


def config_path() -> str:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~\\AppData\\Roaming")
        return os.path.join(base, "FireTVRemoteMapper", "config.json")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/FireTVRemoteMapper/config.json")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "firetv-remote-mapper", "config.json")


def load_config(path: str | None = None) -> dict:
    path = path or config_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            return normalize_config(json.load(f))
    except (OSError, ValueError):
        return default_config()


def save_config(config: dict, path: str | None = None) -> str:
    path = path or config_path()
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    normalized = normalize_config(config)
    fd, tmp = tempfile.mkstemp(prefix=".config-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(normalized, f, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return path


def export_config(config: dict) -> str:
    return json.dumps(normalize_config(config), indent=2)


def import_config(text: str) -> dict:
    return normalize_config(json.loads(text))

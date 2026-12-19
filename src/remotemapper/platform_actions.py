"""Built-in system actions resolved per operating system."""
from __future__ import annotations

SYSTEM_ACTIONS = [
    ("lock", "Lock screen"),
    ("sleep", "Suspend / sleep"),
    ("shutdown", "Shut down"),
    ("restart", "Restart"),
    ("logout", "Log out"),
    ("screenshot", "Take screenshot"),
    ("volume_up", "Volume up"),
    ("volume_down", "Volume down"),
    ("mute", "Mute / unmute"),
    ("play_pause", "Play / pause media"),
    ("next_track", "Next track"),
    ("prev_track", "Previous track"),
    ("task_manager", "Task manager"),
    ("terminal", "Open terminal"),
    ("file_manager", "Open file manager"),
    ("settings", "Open system settings"),
    ("show_desktop", "Show desktop"),
    ("task_view", "Task view / overview"),
    ("switch_windows", "Switch windows"),
]

SYSTEM_ACTION_LABELS = dict(SYSTEM_ACTIONS)
DESTRUCTIVE_SYSTEM_ACTIONS = {"shutdown", "restart", "logout", "sleep"}

_LINUX = {
    "lock": {"kind": "exec", "argv": ["loginctl", "lock-session"]},
    "sleep": {"kind": "exec", "argv": ["systemctl", "suspend"]},
    "shutdown": {"kind": "exec", "argv": ["systemctl", "poweroff"]},
    "restart": {"kind": "exec", "argv": ["systemctl", "reboot"]},
    "logout": {
        "kind": "shell",
        "command": (
            'session="${XDG_SESSION_ID:-$(loginctl list-sessions --no-legend '
            '| awk -v u="$USER" \'$3==u {print $1; exit}\')}"; '
            '[ -n "$session" ] && loginctl terminate-session "$session"'
        ),
    },
    "screenshot": {
        "kind": "shell",
        "command": (
            'if command -v spectacle >/dev/null 2>&1; then spectacle -b -n -f; '
            'elif command -v gnome-screenshot >/dev/null 2>&1; then gnome-screenshot -f; '
            'elif command -v grim >/dev/null 2>&1; then grim "$HOME/Pictures/Screenshot-$(date +%Y-%m-%d-%H%M%S).png"; '
            'elif command -v scrot >/dev/null 2>&1; then scrot; fi'
        ),
    },
    "volume_up": {"kind": "keys", "combo": "volume_up"},
    "volume_down": {"kind": "keys", "combo": "volume_down"},
    "mute": {"kind": "keys", "combo": "mute"},
    "play_pause": {"kind": "keys", "combo": "play_pause"},
    "next_track": {"kind": "keys", "combo": "next_track"},
    "prev_track": {"kind": "keys", "combo": "prev_track"},
    "task_manager": {
        "kind": "shell",
        "command": (
            'if command -v plasma-systemmonitor >/dev/null 2>&1; then plasma-systemmonitor; '
            'elif command -v gnome-system-monitor >/dev/null 2>&1; then gnome-system-monitor; '
            'elif command -v xfce4-taskmanager >/dev/null 2>&1; then xfce4-taskmanager; '
            'elif command -v xterm >/dev/null 2>&1; then xterm -e htop; fi'
        ),
    },
    "terminal": {
        "kind": "shell",
        "command": (
            't="$TERMINAL"; if [ -z "$t" ] || ! command -v "$t" >/dev/null 2>&1; then '
            'for c in konsole gnome-terminal kitty alacritty xfce4-terminal x-terminal-emulator; do '
            'if command -v "$c" >/dev/null 2>&1; then t="$c"; break; fi; done; fi; '
            'if [ -n "$t" ]; then nohup "$t" >/dev/null 2>&1 & fi'
        ),
    },
    "file_manager": {"kind": "shell", "command": "xdg-open ~"},
    "settings": {
        "kind": "shell",
        "command": (
            'if command -v systemsettings >/dev/null 2>&1; then systemsettings; '
            'elif command -v gnome-control-center >/dev/null 2>&1; then gnome-control-center; '
            'elif command -v xfce4-settings-manager >/dev/null 2>&1; then xfce4-settings-manager; fi'
        ),
    },
    "show_desktop": {"kind": "keys", "combo": "super+d"},
    "task_view": {"kind": "keys", "combo": "super+w"},
    "switch_windows": {"kind": "keys", "combo": "alt+tab"},
}

_WINDOWS = {
    "lock": {"kind": "exec", "argv": ["rundll32.exe", "user32.dll,LockWorkStation"]},
    "sleep": {"kind": "exec", "argv": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]},
    "shutdown": {"kind": "exec", "argv": ["shutdown", "/s", "/t", "0"]},
    "restart": {"kind": "exec", "argv": ["shutdown", "/r", "/t", "0"]},
    "logout": {"kind": "exec", "argv": ["shutdown", "/l"]},
    "screenshot": {"kind": "keys", "combo": "super+printscreen"},
    "volume_up": {"kind": "keys", "combo": "volume_up"},
    "volume_down": {"kind": "keys", "combo": "volume_down"},
    "mute": {"kind": "keys", "combo": "mute"},
    "play_pause": {"kind": "keys", "combo": "play_pause"},
    "next_track": {"kind": "keys", "combo": "next_track"},
    "prev_track": {"kind": "keys", "combo": "prev_track"},
    "task_manager": {"kind": "exec", "argv": ["taskmgr.exe"]},
    "terminal": {"kind": "exec", "argv": ["wt.exe"]},
    "file_manager": {"kind": "exec", "argv": ["explorer.exe"]},
    "settings": {"kind": "exec", "argv": ["cmd", "/c", "start", "", "ms-settings:"]},
    "show_desktop": {"kind": "keys", "combo": "super+d"},
    "task_view": {"kind": "keys", "combo": "super+tab"},
    "switch_windows": {"kind": "keys", "combo": "alt+tab"},
}

_MACOS = {
    "lock": {
        "kind": "exec",
        "argv": [
            "osascript", "-e",
            'tell application "System Events" to keystroke "q" using {command down, control down}',
        ],
    },
    "sleep": {"kind": "exec", "argv": ["pmset", "sleepnow"]},
    "shutdown": {
        "kind": "exec",
        "argv": ["osascript", "-e", 'tell application "System Events" to shut down'],
    },
    "restart": {
        "kind": "exec",
        "argv": ["osascript", "-e", 'tell application "System Events" to restart'],
    },
    "logout": {
        "kind": "exec",
        "argv": ["osascript", "-e", 'tell application "System Events" to log out'],
    },
    "screenshot": {
        "kind": "shell",
        "command": 'screencapture -x "$HOME/Desktop/Screenshot-$(date +%Y-%m-%d-%H%M%S).png"',
    },
    "volume_up": {"kind": "keys", "combo": "volume_up"},
    "volume_down": {"kind": "keys", "combo": "volume_down"},
    "mute": {"kind": "keys", "combo": "mute"},
    "play_pause": {"kind": "keys", "combo": "play_pause"},
    "next_track": {"kind": "keys", "combo": "next_track"},
    "prev_track": {"kind": "keys", "combo": "prev_track"},
    "task_manager": {"kind": "exec", "argv": ["open", "-a", "Activity Monitor"]},
    "terminal": {"kind": "exec", "argv": ["open", "-a", "Terminal"]},
    "file_manager": {"kind": "shell", "command": "open ~"},
    "settings": {"kind": "exec", "argv": ["open", "-a", "System Settings"]},
    "show_desktop": {"kind": "keys", "combo": "f11"},
    "task_view": {"kind": "keys", "combo": "ctrl+up"},
    "switch_windows": {"kind": "keys", "combo": "super+tab"},
}

_BY_PLATFORM = {"linux": _LINUX, "windows": _WINDOWS, "macos": _MACOS}


def resolve_system(action: str, platform: str) -> dict:
    """Resolve a named system action into a concrete spec for *platform*."""
    table = _BY_PLATFORM.get(platform, {})
    spec = table.get(action)
    if spec is None:
        return {"kind": "none"}
    return dict(spec)


def describe_spec(spec: dict) -> str:
    kind = spec.get("kind")
    if kind == "keys":
        return f"send keys: {spec.get('combo')}"
    if kind == "exec":
        return "run: " + " ".join(spec.get("argv", []))
    if kind == "shell":
        command = spec.get("command", "")
        return "shell: " + (command if len(command) <= 90 else command[:87] + "...")
    return "do nothing"

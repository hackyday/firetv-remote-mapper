# Fire TV Remote Mapper

[![test-and-build](https://github.com/hackyday/firetv-remote-mapper/actions/workflows/build.yml/badge.svg)](https://github.com/hackyday/firetv-remote-mapper/actions/workflows/build.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20Windows%20%7C%20macOS-2b6cb0)](#platform-support)

Turn the **Amazon Fire TV Alexa Voice Remote** into a programmable 21-button macro pad.
Map every button to a keyboard shortcut, an application, a URL, a shell command, a clipboard snippet,
a system action, or a multi-step macro — with **separate mappings for Linux, Windows and macOS** stored
in one config file.

![Fire TV Remote Mapper](docs/screenshot.png)

Fire TV Remote Mapper is a **native desktop application** built with Qt (PySide6). No browser, no
Electron, no background web server — just a real window with a clickable picture of the remote, a
per-button action editor, per-OS override tabs, a live resolved-action preview, and a real-time
activity log. Everything is saved automatically.

---

## Supported hardware

- **Amazon Fire TV Alexa Voice Remote** with the four app buttons (Prime Video, Netflix, Disney+, Amazon Music)
- HID vendor `0x0171`, product `0x0421`
- Matching combines the HID names `AR Keyboard` / `AR` with the remote's Bluetooth vendor/product
  IDs (`0x0171` / `0x0421`) or its address (`f8:fc:e1:b6:45:f5`), so other units of the same model
  are picked up too. You can still pin a specific unit via the `device` block in `config.json`
  (see [Configuration](#configuration)) — the buttons and HID reports are identical across units of this model.

The remote must be paired and connected to the computer over Bluetooth LE first.
Fire TV remotes usually bond with one host at a time; re-pair with the Fire TV if you want to switch back.

### Button inventory (21 buttons)

| Button | Linux key event | HID usage | HID report |
|---|---|---|---|
| Power | `KEY_POWER` (116) | 0x07 / 0x66 | 0x01 keyboard |
| Voice | `KEY_SEARCH` (217) | 0x0C / 0x221 | 0x02 consumer |
| D-pad Up / Down / Left / Right | `KEY_UP` 103 · `KEY_DOWN` 108 · `KEY_LEFT` 105 · `KEY_RIGHT` 106 | 0x07 / 0x52, 0x51, 0x50, 0x4F | 0x01 keyboard |
| Select | `KEY_KPENTER` (96) | 0x07 / 0x58 | 0x01 keyboard |
| Back | `KEY_BACK` (158) | 0x07 / 0xF1 | 0x01 keyboard |
| Home | `KEY_HOMEPAGE` (172) | 0x0C / 0x223 | 0x02 consumer |
| Menu | `KEY_MENU` (139) | 0x0C / 0x040 | 0x02 consumer |
| Rewind | `KEY_REWIND` (168) | 0x0C / 0x0B4 | 0x02 consumer |
| Play/Pause | `KEY_PLAYPAUSE` (164) | 0x0C / 0x0CD | 0x02 consumer |
| Fast-forward | `KEY_FASTFORWARD` (208) | 0x0C / 0x0B3 | 0x02 consumer |
| Mute | `KEY_MUTE` (113) | 0x0C / 0x0E2 | 0x02 consumer |
| Volume + / − | `KEY_VOLUMEUP` 115 · `KEY_VOLUMEDOWN` 114 | 0x0C / 0x0E9, 0x0EA | 0x02 consumer |
| Guide | `KEY_PROGRAM` (362) | 0x0C / 0x08D | 0x02 consumer |
| Prime Video | *(no evdev key)* | vendor `0xEF / 0xA1` | 0xEF vendor |
| Netflix | *(no evdev key)* | vendor `0xEF / 0xA2` | 0xEF vendor |
| Disney+ | *(no evdev key)* | vendor `0xEF / 0xA3` | 0xEF vendor |
| Amazon Music | *(no evdev key)* | vendor `0xEF / 0xA4` | 0xEF vendor |

The four app buttons do not appear as keyboard keys at all — the remote sends vendor-specific HID
reports that the OS keyboard driver ignores. The app reads those raw reports directly, which is
why they can be mapped like any other button.

---

## Features

- **Native Qt window** — painted clickable remote, action editor, preview and log. No browser or Electron.
- **All 21 buttons remappable** — including the four hardware app buttons.
- **10 action types**:
  - Do nothing / Native passthrough
  - Send key / shortcut (`ctrl+alt+t`, `super+d`, `alt+tab`, `f13`, `play_pause`, `volume_up`, …)
  - Type text
  - Launch application / executable
  - Open URL (auto-adds `https://`)
  - Run shell command
  - System action (19 built-ins, see below)
  - Copy text to clipboard
  - Macro: a sequence of steps with delays (`key`, `text`, `delay`, `app`, `url`, `command`, `system`, `clipboard`)
- **Per-OS overrides** — give any button a different action on Linux, Windows and macOS, with a
  resolved preview for each platform.
- **Capture switch** — while Capture is on, the remote's buttons are intercepted so the OS never
  reacts (no accidental volume changes, no Power/suspend, no typing). Turn it off or quit the app to
  return the remote to normal.
- **Presets** — *Native buttons + app launchers* (default) and *Media center*.
- **Live feedback** — pressed-button highlighting on the painted remote and an activity log with
  action results.
- **Import / Export** — JSON config, easy to share or version.
- **Offline and local** — no telemetry, no network calls.

### System actions (resolved per OS)

| Action | Linux | Windows | macOS |
|---|---|---|---|
| Lock screen | `loginctl lock-session` | `LockWorkStation` | AppleScript lock keystroke |
| Suspend / sleep | `systemctl suspend` | `SetSuspendState` | `pmset sleepnow` |
| Shut down / restart / log out | `systemctl` / `loginctl` | `shutdown` | AppleScript `System Events` |
| Take screenshot | `spectacle` → `gnome-screenshot` → `grim` → `scrot` | `Win+PrintScreen` | `screencapture` to Desktop |
| Volume up / down / mute | media keys | media keys | AppleScript volume control |
| Play/pause, next/prev track | media keys | media keys | AppleScript for Music/Spotify |
| Task manager | `plasma-systemmonitor` → `gnome-system-monitor` → `xfce4-taskmanager` → `xterm -e htop` | `taskmgr.exe` | Activity Monitor |
| Terminal | `$TERMINAL` → `konsole` → `gnome-terminal` → `kitty` → `alacritty` → `xfce4-terminal` → `x-terminal-emulator` | `wt.exe` | Terminal.app |
| File manager | `xdg-open ~` | `explorer.exe` | `open ~` |
| System settings | `systemsettings` → `gnome-control-center` → `xfce4-settings-manager` | `ms-settings:` | System Settings |
| Show desktop | `super+d` | `super+d` | `f11` |
| Task view / overview | `super+w` | `super+tab` | `ctrl+up` |
| Switch windows | `alt+tab` | `alt+tab` | `cmd+tab` |

---

## Platform support

| Platform | GUI | Input backend | Suppression | Output |
|---|---|---|---|---|
| **Linux** (tested) | Qt 6 native window | `evdev` for keyboard/consumer keys + `hidraw` for app buttons | `EVIOCGRAB` on the remote's input devices | `uinput` virtual keyboard + OS commands |
| **Windows** | Qt 6 native window | Raw HID reports via `hid` (hidapi) | Low-level keyboard hook (`WH_KEYBOARD_LL`) while Capture is on | `SendInput` + OS commands |
| **macOS** | Qt 6 native window | IOKit HID Manager (ctypes) | `kIOHIDOptionsTypeSeizeDevice` on the remote collections | Quartz `CGEvent` + AppleScript + OS commands |

Linux is the reference implementation and is fully verified on KDE Plasma.
The Windows and macOS backends are implemented with native APIs and build in CI, but are marked
**experimental** until they get wider real-hardware testing — see [Platform setup](#platform-setup)
for the permissions each one needs. Contributions/issue reports welcome.

---

## Install & run

### Prebuilt binaries

GitHub Actions builds a native package on each operating system:

| Platform | File | Format |
|---|---|---|
| Linux | `FireTVRemoteMapper-linux-x86_64` | single executable (ELF) |
| Windows | `FireTVRemoteMapper-windows-x86_64.exe` | windowed executable (PE), hidapi included |
| macOS | `FireTVRemoteMapper-macos-arm64.zip` | contains `FireTVRemoteMapper.app` |

Download the latest artifacts from the [Actions](https://github.com/hackyday/firetv-remote-mapper/actions)
tab, or grab a tagged build from [Releases](https://github.com/hackyday/firetv-remote-mapper/releases).
The Linux build is produced on Ubuntu 22.04 (glibc 2.35) so it runs on older distributions too.
The macOS build is produced on a macOS runner (PyInstaller cannot cross-build `.app` bundles);
it is ad-hoc signed, not notarized, so on first launch use right-click → Open or
`xattr -dr com.apple.quarantine FireTVRemoteMapper.app`.

### From source

Requires **Python 3.10+** with a graphical desktop session.

```bash
git clone https://github.com/hackyday/firetv-remote-mapper.git
cd firetv-remote-mapper

python3 -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run.py
```

A native window opens. CLI options:

```text
python run.py [--config PATH] [--version]
```

1. Pair and connect the remote over Bluetooth.
2. Start the app — the header should show **remote connected**.
3. Click a button on the remote picture and pick what it should do.
4. Press the physical button: the mapping runs and appears in Live activity.

On Linux, Qt needs the usual desktop runtime libraries (already present on KDE/GNOME/XFCE systems:
`libEGL`, `libxkbcommon`, `libxcb-cursor0`, Wayland or XCB platform plugins).

---

## Platform setup

### Linux

The app needs read access to `/dev/input/event*` and the remote's hidraw node. Most desktops grant
seat access via ACL; if your user is not in the `input` group, add it:

```bash
sudo usermod -aG input "$USER"   # then log out and back in
```

A udev rule gives the remote's hidraw node a stable name and group access (recommended, especially
if you are not relying on seat ACLs):

```bash
echo 'SUBSYSTEM=="hidraw", ATTRS{modalias}=="hid:b0005g0001v00000171p00000421", SYMLINK+="firetv-remote", MODE="0660", GROUP="input"' \
  | sudo tee /etc/udev/rules.d/99-firetv-remote.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw
```

Capture uses `EVIOCGRAB`, so the remote's normal keystrokes never reach the compositor — no extra
permissions or hooks are required, and it works on Wayland and X11. Output uses a dedicated uinput
device named `FireTV Remote Mapper`.

### Windows

- Install the Python dependencies from `requirements.txt`. The `hid` package is a ctypes wrapper;
  the official hidapi `hidapi.dll` is vendored in `src/remotemapper/vendor/hidapi/x64/` and loaded
  automatically at import time, so nothing else needs to be installed or put on `PATH`. The frozen
  `.exe` embeds the DLL as well.
- Pair the remote in **Settings → Bluetooth & devices**.
- Run the app as a normal user. When Capture is on, the app installs a low-level keyboard hook to
  swallow the remote's key events (arrows, Enter, Back/Home/Search, volume and media keys) while
  raw HID reports arrive through hidapi.
- Notes: the hook uses a short timing window to associate OS key events with the remote's raw
  reports, so a laptop key pressed within ~0.3 s of a remote press could occasionally be swallowed.
  Passthrough for Power/Rewind/Fast-forward has no standard Windows virtual key and is a no-op.
  Antivirus/EDR software may prompt about keyboard-hook behaviour.

### macOS

- The app uses the IOKit HID Manager to seize the remote's HID collections and Quartz to post
  events. Grant the app (or your terminal, when running from source) **Input Monitoring** and
  **Accessibility** in **System Settings → Privacy & Security**. Without Input Monitoring the
  remote cannot be seized; without Accessibility, synthesized keys and clicks are dropped.
- The status pill shows a permissions warning if seizure failed.
- Volume and media playback are driven through AppleScript (`Music`/`Spotify`); other apps may not
  respond to Play/Pause unless they support those media keys.

---

## Configuration

Config is saved automatically on every edit to:

| Platform | Path |
|---|---|
| Linux | `~/.config/firetv-remote-mapper/config.json` (or `$XDG_CONFIG_HOME/...`) |
| Windows | `%APPDATA%\FireTVRemoteMapper\config.json` |
| macOS | `~/Library/Application Support/FireTVRemoteMapper/config.json` |

Override the path with `--config /path/to/config.json`.

Structure:

```json
{
  "version": 1,
  "device": {
    "uniq": "f8:fc:e1:b6:45:f5",
    "names": ["AR Keyboard", "AR"],
    "vendor_id": 369,
    "product_id": 1057
  },
  "settings": { "capture_on_start": true },
  "mappings": {
    "power": {
      "default": { "type": "system", "action": "lock" },
      "windows": { "type": "key", "keys": "win+l" }
    },
    "netflix": { "default": { "type": "url", "url": "https://www.netflix.com/" } },
    "menu": {
      "default": {
        "type": "macro",
        "steps": [
          { "type": "key", "keys": "ctrl+alt+t" },
          { "type": "delay", "ms": 400 },
          { "type": "text", "text": "htop" },
          { "type": "key", "keys": "enter" }
        ]
      }
    }
  }
}
```

Each mapping has a `default` action and optional `linux`, `windows`, `macos` overrides. The tree is
also editable by hand — the app normalizes and rewrites it on the next save.

### Key names

Join modifiers and one key with `+`:

- Modifiers: `ctrl`, `alt`, `shift`, `super` (aliases: `win`, `cmd`, `command`, `meta`, `option`)
- Letters, digits, `f1`–`f24`, `enter`, `esc`, `tab`, `space`, `backspace`, `delete`, `insert`,
  `home`, `end`, `pageup`, `pagedown`, `up`, `down`, `left`, `right`, `printscreen`, `menu`,
  `capslock`, `numlock`, punctuation names (`minus`, `equal`, `comma`, `period`, `slash`,
  `backslash`, `semicolon`, `apostrophe`, `grave`, `bracketleft`, `bracketright`, `plus`)
- Media keys: `volume_up`, `volume_down`, `mute`, `play_pause`, `next_track`, `prev_track`, `stop`,
  `brightness_up`, `brightness_down`, `browser_search`, `back`, `kpenter`

### Macro step syntax (editor textarea)

```text
# one step per line
key ctrl+alt+t
delay 400
text hello world
app firefox
url https://example.com
system screenshot
command echo done
clipboard copied text
```

---

## Repository layout

```text
firetv-remote-mapper/
├── run.py                     # source entry point
├── src/remotemapper/
│   ├── app.py                 # CLI + QApplication bootstrap
│   ├── controller.py          # config, backend, action dispatch (UI-free)
│   ├── buttons.py             # button list, HID usage tables, report parser
│   ├── keycodes.py            # shortcut parsing + per-OS keycode tables
│   ├── config.py              # schema, normalization, presets, persistence
│   ├── actions.py             # action planner/preview/executor
│   ├── platform_actions.py    # built-in system actions per OS
│   ├── backends/
│   │   ├── linux.py           # evdev + hidraw + uinput (EVIOCGRAB)
│   │   ├── windows.py         # hidapi + LL keyboard hook + SendInput
│   │   ├── macos.py           # IOKit HID manager + Quartz
│   │   └── macos_platform.py  # ctypes bindings
│   └── ui/
│       ├── main_window.py     # native Qt main window
│       └── remote_widget.py   # painted clickable remote
├── tests/                     # 50 unit tests (stdlib unittest)
├── scripts/build.py           # PyInstaller one-file build
└── .github/workflows/build.yml
```

## Development

```bash
# run all tests (no hardware or display needed)
python -m unittest discover -s tests -v

# build a standalone package for the current OS
pip install pyinstaller
python scripts/build.py
# Linux:   dist/FireTVRemoteMapper-linux-<arch>
# Windows: dist/FireTVRemoteMapper-windows-<arch>.exe
# macOS:   dist/FireTVRemoteMapper-macos-<arch>.zip  (contains the .app bundle)
```

Build on the target operating system: PyInstaller does not cross-compile, and `.app` bundles are
assembled by the macOS toolchain.

### macOS `.app` from a non-macOS host (experimental)

When no Mac is available, the bundle can be cross-assembled from python-build-standalone plus the
universal2 PySide6 wheels:

```bash
python scripts/build_macos_bundle.py --arch arm64      # or --arch x86_64
# -> dist/FireTVRemoteMapper-macos-arm64.zip
```

This produces the same bundle layout as `scripts/build.py` on macOS, but unsigned; it has to be
built with network access (it downloads the Python runtime and wheels) and has not been run through
Apple's Gatekeeper. For distribution, prefer the CI build on a macOS runner or build locally with
`scripts/build.py` and sign with your Developer ID.

CI (`.github/workflows/build.yml`) runs the unit tests on Ubuntu, then builds one-file executables on
Ubuntu, Windows and macOS, uploads them as artifacts, and — for `v*` tags — attaches them to a GitHub
Release.

## Limitations

- Voice audio is not captured; the Voice button is treated as a normal button (`key`/macro target).
- On Windows and macOS the suppression layer is best-effort (see notes above); Linux uses kernel-level
  exclusive grabs and suppresses perfectly.
- Actions run with your user's privileges. Only use config files you trust.

## License

[MIT](LICENSE) © hackyday

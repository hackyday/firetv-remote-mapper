#!/usr/bin/env python3
"""Build a standalone executable with PyInstaller for the current platform."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    web_dir = os.path.join(ROOT, "src", "remotemapper", "web")
    add_data = f"{web_dir}{os.pathsep}remotemapper/web"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        "FireTVRemoteMapper",
        "--paths",
        os.path.join(ROOT, "src"),
        "--add-data",
        add_data,
        "--collect-submodules",
        "remotemapper",
        "--hidden-import",
        "remotemapper.backends.linux",
        "--hidden-import",
        "remotemapper.backends.windows",
        "--hidden-import",
        "remotemapper.backends.macos",
    ]
    if sys.platform == "linux":
        cmd += ["--collect-all", "evdev"]
    elif sys.platform == "win32":
        cmd += ["--hidden-import", "hid", "--collect-all", "hid"]
    elif sys.platform == "darwin":
        cmd += ["--osx-bundle-identifier", "io.github.hackyday.firetv-remote-mapper"]
    cmd.append(os.path.join(ROOT, "run.py"))

    print("running:", " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
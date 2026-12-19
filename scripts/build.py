#!/usr/bin/env python3
"""Build the native executable for the current platform.

Produces, in dist/:
  Linux   FireTVRemoteMapper-linux-<arch>            (single executable)
  Windows FireTVRemoteMapper-windows-<arch>.exe      (windowed executable)
  macOS   FireTVRemoteMapper-macos-<arch>.zip        (contains FireTVRemoteMapper.app)
"""
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "FireTVRemoteMapper"


def app_version() -> str:
    namespace = {}
    with open(os.path.join(ROOT, "src", "remotemapper", "__init__.py"), "r", encoding="utf-8") as handle:
        exec(handle.read(), namespace)  # noqa: S102 - local, trusted package file
    return namespace.get("__version__", "0.0.0")


def patch_macos_info(app_path: str) -> None:
    """Set version/display name in Info.plist and refresh the ad-hoc signature."""
    plist_path = os.path.join(app_path, "Contents", "Info.plist")
    with open(plist_path, "rb") as handle:
        info = plistlib.load(handle)
    version = app_version()
    info["CFBundleShortVersionString"] = version
    info["CFBundleVersion"] = version
    info["CFBundleDisplayName"] = "Fire TV Remote Mapper"
    info["LSApplicationCategoryType"] = "public.app-category.utilities"
    with open(plist_path, "wb") as handle:
        plistlib.dump(info, handle)
    if shutil.which("codesign"):
        subprocess.call(["codesign", "--force", "--deep", "--sign", "-", app_path])


def arch() -> str:
    machine = platform.machine().lower()
    return {"x86_64": "x86_64", "amd64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}.get(
        machine, machine
    )


def build_command() -> list[str]:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name",
        NAME,
        "--paths",
        os.path.join(ROOT, "src"),
        "--collect-submodules",
        "remotemapper",
        "--hidden-import",
        "remotemapper.backends.linux",
        "--hidden-import",
        "remotemapper.backends.windows",
        "--hidden-import",
        "remotemapper.backends.macos",
    ]
    if sys.platform == "darwin":
        cmd += ["--windowed", "--onedir"]
    else:
        cmd += ["--windowed", "--onefile"]
    if sys.platform == "linux":
        cmd += ["--collect-all", "evdev"]
    elif sys.platform == "win32":
        hidapi = os.path.join(ROOT, "src", "remotemapper", "vendor", "hidapi", "x64", "hidapi.dll")
        cmd += [
            "--hidden-import", "hid",
            "--collect-all", "hid",
            "--add-binary", f"{hidapi}{os.pathsep}remotemapper/vendor/hidapi/x64",
        ]
    elif sys.platform == "darwin":
        cmd += ["--osx-bundle-identifier", "io.github.hackyday.firetv-remote-mapper"]
    cmd.append(os.path.join(ROOT, "run.py"))
    return cmd


def zip_directory(directory: str, output: str) -> None:
    if sys.platform == "darwin" and shutil.which("ditto"):
        subprocess.check_call(["ditto", "-c", "-k", "--keepParent", directory, output])
        return
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for base, _, files in os.walk(directory):
            for filename in files:
                path = os.path.join(base, filename)
                archive.write(path, os.path.relpath(path, os.path.dirname(directory)))


def main() -> int:
    print("running:", " ".join(build_command()), flush=True)
    result = subprocess.call(build_command(), cwd=ROOT)
    if result != 0:
        return result

    dist = os.path.join(ROOT, "dist")
    machine = arch()
    if sys.platform == "win32":
        source = os.path.join(dist, f"{NAME}.exe")
        target = os.path.join(dist, f"{NAME}-windows-{machine}.exe")
    elif sys.platform == "darwin":
        source = os.path.join(dist, f"{NAME}.app")
        target = os.path.join(dist, f"{NAME}-macos-{machine}.zip")
        if not os.path.isdir(source):
            print(f"expected app bundle not found: {source}", file=sys.stderr)
            return 1
        patch_macos_info(source)
        zip_directory(source, target)
        print(f"created {target}")
        return 0
    else:
        source = os.path.join(dist, NAME)
        target = os.path.join(dist, f"{NAME}-linux-{machine}")

    if not os.path.exists(source):
        print(f"expected executable not found: {source}", file=sys.stderr)
        return 1
    os.replace(source, target)
    os.chmod(target, 0o755)
    print(f"created {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
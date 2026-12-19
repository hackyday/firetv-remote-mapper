#!/usr/bin/env python3
"""Assemble an unsigned macOS .app bundle from a relocatable macOS Python.

This is a cross-assembly helper for Linux/Windows hosts, where PyInstaller
cannot produce a macOS bundle. It downloads python-build-standalone and the
universal2 PySide6 wheels, copies the application source, writes the bundle
metadata and zips the result into dist/.

Prefer scripts/build.py on a real macOS host (PyInstaller creates a proper,
locally linked .app bundle there). This script produces a working but
unsigned bundle; on first launch macOS needs right-click -> Open or
`xattr -dr com.apple.quarantine FireTVRemoteMapper.app`.
"""
from __future__ import annotations

import argparse
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "FireTVRemoteMapper"
APP_NAME = f"{NAME}.app"
PYTHON_SERIES = "3.12"
PYSIDE_VERSION = "6.8.3"
BUNDLE_ID = "io.github.hackyday.firetv-remote-mapper"
MACOS_DEPLOYMENT = "12.0"


def app_version() -> str:
    namespace = {}
    with open(os.path.join(ROOT, "src", "remotemapper", "__init__.py"), "r", encoding="utf-8") as handle:
        exec(handle.read(), namespace)  # noqa: S102 - local, trusted package file
    return namespace.get("__version__", "0.0.0")


def download(url: str, destination: str) -> None:
    print(f"downloading {url}")
    with urllib.request.urlopen(url) as response, open(destination, "wb") as out:
        shutil.copyfileobj(response, out)


def github_asset(pattern: str) -> str:
    with urllib.request.urlopen(
        "https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest"
    ) as response:
        release = json.load(response)
    for asset in release["assets"]:
        name = asset["name"]
        if pattern in name and name.endswith(".tar.gz"):
            return asset["browser_download_url"]
    raise SystemExit(f"no python-build-standalone asset matching {pattern!r}")


def wheel_url(package: str, version: str) -> str:
    url = f"https://pypi.org/pypi/{package}/{version}/json"
    with urllib.request.urlopen(url) as response:
        data = json.load(response)
    for release_file in data["urls"]:
        filename = release_file["filename"]
        if "macosx_12_0_universal2" in filename:
            return release_file["url"]
    raise SystemExit(f"no macOS universal2 wheel for {package} {version}")


def assemble(arch: str, output: str) -> str:
    machine = "aarch64" if arch == "arm64" else "x86_64"
    workdir = tempfile.mkdtemp(prefix="firetv-macos-")
    app_dir = os.path.join(workdir, APP_NAME)
    contents = os.path.join(app_dir, "Contents")
    resources = os.path.join(contents, "Resources")
    macos_dir = os.path.join(contents, "MacOS")
    for path in (resources, macos_dir):
        os.makedirs(path, exist_ok=True)

    # 1. relocatable Python
    python_tarball = os.path.join(workdir, "python.tar.gz")
    download(
        github_asset(f"cpython-{PYTHON_SERIES}.*-{machine}-apple-darwin-install_only.tar.gz"),
        python_tarball,
    )
    with tarfile.open(python_tarball, "r:gz") as archive:
        archive.extractall(resources)
    python_dir = os.path.join(resources, "python")
    if not os.path.exists(os.path.join(python_dir, "bin", "python3")):
        raise SystemExit("unexpected python-build-standalone layout")

    # 2. PySide6 (universal2 wheels)
    site_packages = os.path.join(resources, "site-packages")
    os.makedirs(site_packages, exist_ok=True)
    for package in ("PySide6-Essentials", "shiboken6"):
        wheel = os.path.join(workdir, f"{package}.whl")
        download(wheel_url(package, PYSIDE_VERSION), wheel)
        with zipfile.ZipFile(wheel) as archive:
            archive.extractall(site_packages)

    # 3. application source
    app_source = os.path.join(resources, "app")
    shutil.copytree(os.path.join(ROOT, "src"), os.path.join(app_source, "src"))
    shutil.copy2(os.path.join(ROOT, "run.py"), os.path.join(app_source, "run.py"))
    for base, dirs, _ in os.walk(app_source):
        for directory in list(dirs):
            if directory == "__pycache__":
                shutil.rmtree(os.path.join(base, directory), ignore_errors=True)
                dirs.remove(directory)

    # 4. launcher + metadata
    launcher = os.path.join(macos_dir, NAME)
    with open(launcher, "w", encoding="utf-8") as handle:
        handle.write(
            "#!/bin/bash\n"
            'HERE="$(cd "$(dirname "$0")" && pwd)"\n'
            'RES="$HERE/../Resources"\n'
            'export PYTHONPATH="$RES/site-packages"\n'
            f'exec "$RES/python/bin/python3" "$RES/app/run.py" "$@"\n'
        )
    os.chmod(launcher, 0o755)

    info = {
        "CFBundleName": "Fire TV Remote Mapper",
        "CFBundleDisplayName": "Fire TV Remote Mapper",
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleVersion": app_version(),
        "CFBundleShortVersionString": app_version(),
        "CFBundlePackageType": "APPL",
        "CFBundleExecutable": NAME,
        "CFBundleInfoDictionaryVersion": "6.0",
        "LSMinimumSystemVersion": MACOS_DEPLOYMENT,
        "NSHighResolutionCapable": True,
        "LSApplicationCategoryType": "public.app-category.utilities",
        "NSHumanReadableCopyright": "MIT License — hackyday",
    }
    with open(os.path.join(contents, "Info.plist"), "wb") as handle:
        plistlib.dump(info, handle)

    # 5. zip (preserve symlinks and permissions where possible)
    os.makedirs(os.path.dirname(output) or ".", exist_ok=True)
    if os.path.exists(output):
        os.unlink(output)
    if shutil.which("zip"):
        subprocess.check_call(["zip", "-qry", "-y", output, APP_NAME], cwd=workdir)
    else:
        shutil.make_archive(output[:-4], "zip", workdir, APP_NAME)
    shutil.rmtree(workdir, ignore_errors=True)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=["arm64", "x86_64"], default="arm64")
    parser.add_argument(
        "--output",
        default=None,
        help="output zip path (default: dist/FireTVRemoteMapper-macos-<arch>.zip)",
    )
    args = parser.parse_args()
    output = args.output or os.path.join(ROOT, "dist", f"{NAME}-macos-{args.arch}.zip")
    path = assemble(args.arch, output)
    size = os.path.getsize(path) / (1024 * 1024)
    print(f"created {path} ({size:.1f} MiB)")
    print("note: unsigned; on macOS use right-click → Open or remove the quarantine attribute")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
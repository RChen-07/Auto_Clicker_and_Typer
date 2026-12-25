"""Build and smoke-test the desktop package for the current computer."""

import os
from pathlib import Path
import platform
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"


def smoke_test(executable: Path) -> None:
    # Start outside the source tree so a missing packaged asset fails this test.
    with TemporaryDirectory() as directory:
        subprocess.run(
            [executable, "--smoke-test"],
            cwd=directory,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
            check=True,
            timeout=90,
        )


def build() -> Path:
    if sysconfig.get_platform() == "win-amd64":
        name = "AutoClicker-Windows-x64"
        options = ["--onefile", "--icon", ROOT / "assets/icon.ico"]
    elif sys.platform == "darwin" and platform.machine() in ("arm64", "x86_64"):
        name = "Auto Clicker"
        options = [
            "--onedir", "--icon", ROOT / "assets/icon.icns",
            "--osx-bundle-identifier", "io.github.rchen-07.autoclicker",
        ]
    else:
        raise SystemExit("Use 64-bit Python on Windows x64 or a Mac with Intel or Apple silicon.")

    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--windowed", "--noupx",
            "--name", name, "--specpath", "build",
            "--add-data", f"{ROOT / 'assets'}:assets",
            # pynput chooses both platform backends dynamically at runtime.
            "--hidden-import", f"pynput.keyboard._{sys.platform}",
            "--hidden-import", f"pynput.mouse._{sys.platform}",
            "--recursive-copy-metadata", "pynput",
            "--recursive-copy-metadata", "PySide6-Essentials",
            *options, "app.py",
        ],
        cwd=ROOT,
        check=True,
    )

    if sys.platform == "win32":
        package = DIST / f"{name}.exe"
        smoke_test(package)
        return package

    # PyInstaller signs the bundle ad hoc. Keep the framework symlinks and
    # executable permissions intact, then test a fresh extraction of the ZIP.
    arch = "arm64" if platform.machine() == "arm64" else "x64"
    package = DIST / f"AutoClicker-macOS-{arch}.zip"
    app = DIST / f"{name}.app"
    subprocess.run(["ditto", "-c", "-k", "--keepParent", app, package], check=True)
    with TemporaryDirectory() as directory:
        subprocess.run(["ditto", "-x", "-k", package, directory], check=True)
        unpacked = Path(directory) / app.name
        subprocess.run(["codesign", "--verify", "--deep", "--strict", unpacked], check=True)
        smoke_test(unpacked / "Contents" / "MacOS" / name)
    return package


if __name__ == "__main__":
    print(f"Built and tested {build()}")

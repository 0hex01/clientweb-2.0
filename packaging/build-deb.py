#!/usr/bin/env python3
"""Build a system-wide Debian package for ClientWeb."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
PACKAGING_DIR = PROJECT_DIR / "packaging"
DEBIAN_REVISION = 1
CEF_ROOT = Path(os.environ.get(
    "CEF_ROOT",
    Path.home() / ".cache/clientweb/cef/"
    "cef_binary_156.0.34+g69a489b+chromium-156.0.8078.129_linux64_minimal"))


def read_version():
    launcher = (PROJECT_DIR / "clientweb").read_text(encoding="utf-8")
    match = re.search(r'^VERSION\s*=\s*"([^"]+)"', launcher, re.MULTILINE)
    if not match:
        raise SystemExit("Could not find VERSION in the clientweb launcher.")
    return match.group(1)


def copy_file(source, destination, mode=None):
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    if mode is not None:
        destination.chmod(mode)


def main():
    if len(sys.argv) > 2:
        raise SystemExit(f"Usage: {Path(sys.argv[0]).name} [output.deb]")

    version = read_version()
    deb_version = f"{version}-{DEBIAN_REVISION}"
    architecture = subprocess.check_output(
        ["dpkg", "--print-architecture"], text=True
    ).strip()
    output = Path(sys.argv[1]).expanduser() if len(sys.argv) == 2 else (
        PROJECT_DIR / f"clientweb_{deb_version}_{architecture}.deb"
    )
    output = output.resolve()
    if not output.parent.is_dir():
        raise SystemExit(f"Output directory does not exist: {output.parent}")
    if output.exists():
        raise SystemExit(f"Refusing to overwrite existing package: {output}")

    subprocess.run(["make", "-B", "clientweb-app"], cwd=PROJECT_DIR, check=True)

    with tempfile.TemporaryDirectory(prefix="clientweb-deb-") as temporary:
        package_root = Path(temporary)
        install_dir = package_root / "opt/clientweb"
        install_dir.mkdir(parents=True)

        for name in ("clientweb", "clientweb-app", "clientweb-app.cpp",
                     "cef-browser-helper.bin", "Makefile", "url", "close"):
            mode = 0o755 if name in {
                "clientweb", "clientweb-app", "cef-browser-helper.bin",
                "url", "close",
            } else 0o644
            copy_file(PROJECT_DIR / name, install_dir / name, mode)

        if not (CEF_ROOT / "Release/libcef.so").is_file():
            raise SystemExit(f"CEF runtime not found under {CEF_ROOT}")
        shutil.copytree(CEF_ROOT / "Release", install_dir / "cef/Release",
                        symlinks=True)
        shutil.copytree(CEF_ROOT / "Resources", install_dir / "cef/Resources",
                        symlinks=True)

        copy_file(PROJECT_DIR / "README.md",
                  package_root / "usr/share/doc/clientweb/README.md", 0o644)
        copy_file(PACKAGING_DIR / "clientweb.png",
                  package_root / "usr/share/pixmaps/clientweb.png", 0o644)
        copy_file(PACKAGING_DIR / "clientweb.desktop",
                  package_root / "usr/share/applications/clientweb.desktop", 0o644)

        bindir = package_root / "usr/bin"
        bindir.mkdir(parents=True)
        (bindir / "clientweb").symlink_to("../../opt/clientweb/clientweb")

        control_dir = package_root / "DEBIAN"
        control_dir.mkdir()
        control = (
            "Package: clientweb\n"
            f"Version: {deb_version}\n"
            "Section: web\n"
            "Priority: optional\n"
            f"Architecture: {architecture}\n"
            "Depends: python3, libgtk-3-0t64 | libgtk-3-0, libvte-2.91-0, "
            "libstdc++6, libnss3, libx11-6, libgbm1\n"
            "Suggests: lynx\n"
            "Maintainer: OHEX01\n"
            "Description: terminal emulator with an embedded Chromium browser\n"
            " ClientWeb keeps a shell prompt above an interactive webpage.\n"
            " The package provides a system command and desktop application entry.\n"
        )
        (control_dir / "control").write_text(control, encoding="utf-8")
        (control_dir / "control").chmod(0o644)
        package_root.chmod(0o755)
        for path in package_root.rglob("*"):
            if path.is_dir() and not path.is_symlink():
                path.chmod(0o755)

        subprocess.run(
            ["dpkg-deb", "--build", "--root-owner-group",
             str(package_root), str(output)],
            check=True,
        )

    print(f"Built {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

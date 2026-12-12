"""Acquire one release from its publisher. Never cache an unverified package."""
import hashlib
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import eos_source

TEAMS = {"eos": "8AVSFD7ZED", "ma3": "G4WDL6P356"}


def source(product):
    if product == "eos":
        return eos_source
    if product == "ma3":
        import ma_source
        return ma_source
    raise ValueError("Use eos or ma3")


def digest(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def unpack(archive, package):
    with zipfile.ZipFile(archive) as z:
        candidates = [entry for entry in z.infolist() if entry.filename.endswith(".pkg")
                      and not entry.filename.startswith("__MACOSX/")]
        if len(candidates) != 1:
            raise ValueError("Expected exactly one flat Mac installer")
        with z.open(candidates[0]) as src, package.open("xb") as dst:
            shutil.copyfileobj(src, dst, length=1024 * 1024)


def verify(product, package):
    chain = subprocess.check_output(["pkgutil", "--check-signature", str(package)], text=True)
    if not re.search(r"^\s*1\. Developer ID Installer: .+ \(" + TEAMS[product] + r"\)\s*$", chain, re.M):
        raise ValueError("Unexpected Developer ID Installer certificate")
    subprocess.run(["spctl", "--assess", "--type", "install", str(package)], check=True)


def fetch(product, version, directory, expected=None):
    if not re.fullmatch(r"\d+(?:\.\d+){2,3}", version):
        raise ValueError("Supply a release or full build number")
    archive = directory / "release.zip"
    package = directory / "install.pkg"
    url = source(product).download(version, archive)
    sha = digest(archive)
    if expected and sha != expected:
        raise ValueError("Archive SHA-256 does not match the requested release")
    unpack(archive, package)
    verify(product, package)
    return package, dict(product=product, requested=version, source=url,
                         sha256=sha, installer_sha256=digest(package), team=TEAMS[product])

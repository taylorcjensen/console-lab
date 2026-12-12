"""Install only into a fresh, network-isolated guest."""
import plistlib
import re
import subprocess
from urllib.parse import urlsplit

from eos_source import CURL
from machine import output

ROSETTA = "https://swscan.apple.com/content/catalogs/others/index-rosettaupdateauto-1.sucatalog"


def rosetta(machine, build):
    data = plistlib.loads(subprocess.check_output(CURL + [ROSETTA]))
    products = [p for p in data["Products"].values()
                if p.get("ExtendedMetaInfo", {}).get("BuildVersion") == build]
    if not products:
        raise ValueError(f"No Apple Rosetta package for guest build {build}")
    pkg, = products[-1]["Packages"]
    url = pkg["URL"]
    parsed = urlsplit(url)
    if parsed.netloc != "swcdn.apple.com" or parsed.scheme != "https":
        raise ValueError("Unexpected Apple catalog URL")
    path = machine.scratch / "rosetta.pkg"
    subprocess.run(CURL + ["-o", str(path), url], check=True)
    if path.stat().st_size != pkg["Size"] or "Status: signed Apple Software" not in output(
            "pkgutil", "--check-signature", str(path)):
        raise ValueError("Apple package check failed")
    machine.install(path, "rosetta")
    if machine.shell("arch -x86_64 uname -m") != "x86_64":
        raise ValueError("Rosetta unavailable")


def install(machine, manifest, package):
    build = machine.shell("sw_vers -buildVersion")
    if manifest.get("mac_build", build) != build:
        raise ValueError("macOS image changed. Create a new tag.")
    manifest["mac_build"] = build
    eos = manifest["product"] == "eos"
    if eos:
        rosetta(machine, build)
    print("Installing", manifest["product"], manifest["requested"], flush=True)
    machine.install(package, "install")
    if eos:
        machine.sudo('chown -R "$(id -un)" "$HOME/Library/Application Support/ETC" "$HOME/Documents/ETC"')
    version = manifest["requested"]
    name = "Eos Family Welcome Screen" if eos else "grandMA3 onPC " + version
    app = f"/Applications/{name}.app"
    actual = machine.shell(f"defaults read '{app}/Contents/Info' CFBundleVersion")
    if not re.fullmatch(re.escape(version) + r"(?:\.\d+)?", actual):
        raise ValueError(f"Expected {version}, got {actual}")
    if manifest.get("version", actual) != actual:
        raise ValueError("The installed build changed")
    manifest["version"] = actual
    return app

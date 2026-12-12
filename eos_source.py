"""Resolve a Mac release from ETC's own catalog, never from the Windows list."""
import html
import re
import subprocess
from pathlib import Path
from urllib.parse import urljoin, urlsplit

CATALOG = "https://www.etcconnect.com/All-Eos-Software/"
HOSTS = {"www.etcconnect.com", "etcconnect.com", "cdn.etcconnect.com"}
CURL = ["curl", "--disable", "--proto", "=https", "-fsS", "--connect-timeout", "20",
        "--max-time", "1200", "--retry", "2"]


def parse_catalog(page):
    results = {}
    for href, title in re.findall(r'<a\b[^>]*\bhref=["\']([^"\']+)["\'][^>]*>([^<]+)</a>', page, re.I):
        match = re.fullmatch(r"Eos\s+ETCnomad Mac Software\s+v(\d+(?:\.\d+){2,3})",
                             html.unescape(title).strip(), re.I)
        if match and re.fullmatch(r"/WorkArea/DownloadAsset\.aspx\?id=\d+", href, re.I):
            results[match[1]] = urljoin(CATALOG, href)
    if not results:
        raise ValueError(f"No Mac releases found. Check {CATALOG}")
    return results


def catalog():
    return parse_catalog(subprocess.check_output(CURL + [CATALOG]).decode("utf-8", "replace"))


def versions():
    return list(catalog())


def download(version: str, destination: Path) -> str:
    assets = catalog()
    asset = assets.get(version) or assets.get(".".join(version.split(".")[:3]))
    if not asset:
        raise ValueError(f"ETC does not list Mac {version}. Check {CATALOG}")
    url = asset
    for _ in range(5):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc not in HOSTS:
            raise ValueError("Unexpected ETC download host")
        status, redirect = subprocess.check_output(CURL + [
            "-o", str(destination), "-w", "%{http_code} %{redirect_url}", url
        ], text=True).split(" ", 1)
        if status == "200":
            return asset
        if not redirect:
            break
        url = redirect
    raise ValueError("ETC did not return an installer")

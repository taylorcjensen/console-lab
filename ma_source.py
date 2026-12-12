"""Official grandMA3 onPC macOS downloads. Call download only after EULA consent."""

import re
import shutil
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

LANDING = 'https://www.malighting.com/downloads/products/grandma3/'
_FILENAME = re.compile(r'grandMA3_onPC_mac_v?([0-9]+(?:\.[0-9]+){3})\.zip')


def _vendor(url):
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.netloc not in ('www.malighting.com', 'xom.malighting.com'):
        raise ValueError('Unexpected MA download origin')
    return url


class _Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, _vendor(newurl))


def _open(request):
    try:
        return build_opener(_Redirects()).open(request, timeout=120)
    except Exception as exc:
        # Redirect errors can contain a short-lived download URL.
        status = getattr(exc, 'code', None)
        raise RuntimeError(f'MA request failed ({status or type(exc).__name__})') from None


class _Links(HTMLParser):
    def __init__(self, request):
        super().__init__()
        self.releases = {}
        self.accept = []
        with _open(request) as response:
            self.base = response.url
            self.feed(response.read().decode('utf-8'))
            self.close()

    def handle_starttag(self, tag, attrs):
        if tag != 'a':
            return
        link = dict(attrs)
        if not link.get('href'):
            return
        classes = (link.get('class') or '').split()
        match = _FILENAME.fullmatch(link.get('title') or '')
        if match and 'js-download-link' in classes:
            self.releases[match[1]] = (match[0], urljoin(self.base, link['href']))
        if 'js-download-popup-accept' in classes:
            self.accept.append(urljoin(self.base, link['href']))


def versions() -> list[str]:
    """Return MA's current and archived releases in listing order."""
    releases = _Links(LANDING).releases
    if not releases:
        raise RuntimeError('No MA macOS releases found')
    return list(releases)


def _save(url, filename, destination):
    # Long downloads can end with an early EOF. Resume only this call's file,
    # and only if MA confirms both the byte range and the original entity.
    offset = 0
    for _ in range(4):
        request = Request(url)
        # MA's Accept and download button sets this cookie before following the link.
        request.add_unredirected_header('Cookie', 'tx_cslightpowershop_eula=1')
        if offset:
            request.add_header('Range', f'bytes={offset}-')
            request.add_header('If-Range', etag)
        with _open(request) as response:
            headers = response.headers
            if headers.get_filename() != filename:
                raise RuntimeError('MA returned an unexpected download filename')
            if not offset:
                if response.status != 200:
                    raise RuntimeError('Expected a complete MA download')
                size = int(headers['Content-Length']) if 'Content-Length' in headers else None
                etag = headers.get('ETag')
            elif (response.status != 206 or headers.get('ETag') != etag or
                  headers.get('Content-Range') != f'bytes {offset}-{size - 1}/{size}'):
                raise RuntimeError('MA download changed or cannot be resumed')
            with destination.open('ab' if offset else 'wb') as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
                offset = output.tell()
            if size is None or offset == size:
                return
            if not offset or offset > size or not etag or etag.startswith('W/'):
                break
    raise RuntimeError('Incomplete MA download')


def download(version: str, destination: Path) -> str:
    """Accept the vendor click-through on the consenting user's behalf and save the ZIP."""
    release = _Links(LANDING).releases.get(version)
    if not release:
        raise ValueError('Unknown MA macOS version')
    filename, popup = release
    links = _Links(Request(_vendor(popup), headers={'X-Requested-With': 'XMLHttpRequest'}))
    if len(links.accept) != 1:
        raise RuntimeError('Expected one MA EULA acceptance link')
    _save(_vendor(links.accept[0]), filename, destination)
    with zipfile.ZipFile(destination) as archive:
        package = filename[:-4] + '.pkg'
        if not any(name.rsplit('/', 1)[-1] == package for name in archive.namelist()):
            raise RuntimeError('Expected versioned MA installer not found in ZIP')
    return LANDING

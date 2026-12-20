"""Read an iCloud shared album through its Public Website link.

Apple's public album page reads two JSON endpoints on its "sharedstreams"
servers, and so does this module: `webstream` lists the photos, and
`webasseturls` turns their checksums into short-lived download URLs. The
endpoints are undocumented but have been stable for years. The flow follows
homeframe's reader (https://github.com/homeframe/homeframe, Apache-2.0).
"""

import re
from dataclasses import dataclass

import requests

_BASE62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{10,200}$")
_ASSET_HOST = re.compile(r"^[A-Za-z0-9.-]+\.icloud(-content)?\.com$")
HEADERS = {"User-Agent": "sharedframe", "Content-Type": "text/plain", "Origin": "https://www.icloud.com"}


class AlbumError(Exception):
    pass


@dataclass
class Photo:
    guid: str
    checksum: str
    url: str


def token_from_link(link: str) -> str:
    token = link.strip().rsplit("#", 1)[-1].split(";")[0].strip("/ ")
    if not _TOKEN.match(token):
        raise AlbumError("That isn't an iCloud shared album link (https://www.icloud.com/sharedalbum/#...).")
    return token


def _first_host(token: str) -> str:
    try:
        n = _BASE62.index(token[1]) if token[0] == "A" else _BASE62.index(token[1]) * 62 + _BASE62.index(token[2])
    except (ValueError, IndexError):
        n = 23
    return f"p{n:02d}-sharedstreams.icloud.com" if 0 < n < 1000 else "p23-sharedstreams.icloud.com"


def _post(host: str, token: str, path: str, body: dict) -> tuple[str, dict]:
    for _ in range(2):
        r = requests.post(f"https://{host}/{token}/sharedstreams/{path}", json=body, headers=HEADERS, timeout=30)
        if r.status_code == 330:
            moved = str((r.json() or {}).get("X-Apple-MMe-Host", ""))
            if not re.fullmatch(r"p\d{2,3}-sharedstreams\.icloud\.com", moved):
                raise AlbumError("iCloud redirected the album somewhere unexpected.")
            host = moved
            continue
        if r.status_code in (403, 404):
            raise AlbumError("iCloud doesn't share this album publicly. Turn on Public Website for it in Photos.")
        r.raise_for_status()
        return host, r.json()
    raise AlbumError("iCloud kept redirecting the album.")


def _largest(photo: dict) -> dict | None:
    best, best_size = None, -1
    for item in (photo.get("derivatives") or {}).values():
        if not isinstance(item, dict) or not item.get("checksum"):
            continue
        size = int(item.get("width") or 0) * int(item.get("height") or 0)
        if size > best_size:
            best, best_size = item, size
    return best


def read_album(link: str) -> list[Photo]:
    """Every photo in the album (videos skipped), each with a fresh download URL."""
    token = token_from_link(link)
    host, stream = _post(_first_host(token), token, "webstream", {"streamCtag": None})
    picked = {}
    for photo in stream.get("photos") or []:
        if photo.get("mediaAssetType") == "video" or not photo.get("photoGuid"):
            continue
        best = _largest(photo)
        if best:
            picked[str(photo["photoGuid"])] = str(best["checksum"])

    urls: dict[str, str] = {}
    guids = list(picked)
    for i in range(0, len(guids), 25):
        _, answer = _post(host, token, "webasseturls", {"photoGuids": guids[i : i + 25]})
        for checksum, item in (answer.get("items") or {}).items():
            if not isinstance(item, dict):
                continue
            loc, path = item.get("url_location", ""), item.get("url_path", "")
            if _ASSET_HOST.match(str(loc)) and str(path).startswith("/"):
                urls[checksum] = f"https://{loc}{path}"
    return [Photo(g, c, urls[c]) for g, c in picked.items() if c in urls]


def download(url: str) -> bytes:
    r = requests.get(url, headers={"User-Agent": HEADERS["User-Agent"]}, timeout=60)
    r.raise_for_status()
    return r.content

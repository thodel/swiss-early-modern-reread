"""IIIF access for three providers, Presentation API 2 and 3.

  erara    https://www.e-rara.ch/i3f/v20/<id>/manifest                         (v2, UB Bern, ETH, ZB Zürich …)
  mdz      https://api.digitale-sammlungen.de/iiif/presentation/v2/<bsb id>/manifest   (v2, BSB München)
  archive  https://iiif.archive.org/iiif/3/<identifier>/manifest.json         (v3, Internet Archive)

`pages(man)` reduces either version to a list of Page(label, width, height, service): the image service base URL, to
which `image_url` appends /full/<w>,/0/default.jpg (Image API 2 and 3 accept the same path for this). A "page" is the
0-based canvas index, as in frb_print.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from . import config

MANIFEST = {
    "erara": "https://www.e-rara.ch/i3f/v20/{id}/manifest",
    "mdz": "https://api.digitale-sammlungen.de/iiif/presentation/v2/{id}/manifest",
    "archive": "https://iiif.archive.org/iiif/3/{id}/manifest.json",
}


@dataclass(frozen=True)
class Page:
    label: str
    width: int
    height: int
    service: str
    canvas: str = ""


_client: httpx.Client | None = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(timeout=120, follow_redirects=True, headers={"User-Agent": config.USER_AGENT})
    return _client


def get(url: str, tries: int = 4) -> bytes:
    r = None
    for i in range(tries):
        r = client().get(url)
        if r.status_code == 200:
            return r.content
        if r.status_code in (403, 404):
            break
        time.sleep(5 * (i + 1))
    assert r is not None
    r.raise_for_status()
    return b""


def manifest_url(provider: str, ident: str) -> str:
    return MANIFEST[provider].format(id=ident)


def manifest_path(provider: str, ident: str) -> Path:
    return config.MANIFEST_DIR / provider / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', ident)}.json"


def manifest(provider: str, ident: str, refresh: bool = False) -> dict:
    f = manifest_path(provider, ident)
    if refresh or not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(get(manifest_url(provider, ident)))
        time.sleep(1)
    return json.loads(f.read_text())


def _label(x) -> str:
    if isinstance(x, str):
        return x
    if isinstance(x, dict):  # v3 language map
        for v in x.values():
            return " ".join(v) if isinstance(v, list) else str(v)
    if isinstance(x, list) and x:
        return _label(x[0])
    return ""


def _service(s) -> str:
    s = s[0] if isinstance(s, list) else s
    return (s.get("@id") or s.get("id") or "").rstrip("/")


def pages(man: dict) -> list[Page]:
    out = []
    if "sequences" in man:  # Presentation 2
        for c in man["sequences"][0]["canvases"]:
            res = c["images"][0]["resource"]
            svc = _service(res["service"]) if "service" in res else res["@id"].split("/full/")[0]
            out.append(Page(_label(c.get("label")), int(c.get("width") or 0), int(c.get("height") or 0), svc,
                            c.get("@id", "")))
    else:  # Presentation 3
        for c in man.get("items", []):
            body = c["items"][0]["items"][0]["body"]
            svc = _service(body["service"]) if "service" in body else body["id"].split("/full/")[0]
            out.append(Page(_label(c.get("label")), int(c.get("width") or 0), int(c.get("height") or 0), svc,
                            c.get("id", "")))
    return out


def title(man: dict) -> str:
    return _label(man.get("label"))


def image_url(page: Page, width: int | None = None, region: str = "full") -> str:
    size = f"{width}," if width else "max"
    return f"{page.service}/{region}/{size}/0/default.jpg"


def page_jpeg(volume: str, index: int, page: Page, width: int) -> bytes:
    """The page as JPEG, cached in IMAGE_DIR/<volume>/<index:04d>_w<width>.jpg."""
    f = config.IMAGE_DIR / volume / f"{index:04d}_w{width}.jpg"
    if f.exists():
        return f.read_bytes()
    data = get(image_url(page, width))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    return data

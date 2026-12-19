"""Faction logos for the site, from the Wikipedia/Commons files listed in data/party_logos.json.

Each logo is stored as site/img/party/<slug>.webp, trimmed and fitted inside 240x96 with its own
proportions (most party logos are wide wordmarks). A logo already on disk is not downloaded again
(delete the file, or change its entry, to refresh it).

Needs Pillow.  Run:  python pipeline/fetch_logos.py
"""
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request

from PIL import Image

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "site", "img", "party")
UA = {"User-Agent": "knesset-tracker/1.0 (public transparency site; data pipeline)"}


def get(url):
    for wait in (0, 5, 20):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:  # Wikimedia asks bots to slow down with 429
            if e.code != 429:
                raise
    raise RuntimeError("rate limited: " + url)


def thumb_url(wiki, file):
    q = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "imageinfo", "titles": file,
                                "iiprop": "url", "iiurlwidth": 320})
    pages = json.loads(get(f"https://{wiki}/w/api.php?{q}"))["query"]["pages"]
    info = next(iter(pages.values())).get("imageinfo")
    return info[0].get("thumburl") or info[0]["url"] if info else None


def fit(raw, box=(240, 96)):
    """Trim transparent margins and fit inside box, keeping the logo's own proportions."""
    im = Image.open(io.BytesIO(raw)).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    im.thumbnail(box, Image.LANCZOS)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    spec = json.load(open(os.path.join(ROOT, "data", "party_logos.json")))["logos"]
    done = set()
    for e in spec:
        path = os.path.join(OUT, e["slug"] + ".webp")
        if e["slug"] in done or os.path.exists(path):
            continue
        try:
            url = thumb_url(e["wiki"], e["file"])
            if not url:
                print("not found:", e["name"], e["file"])
                continue
            fit(get(url)).save(path, "WEBP", quality=90, method=6)
            done.add(e["slug"])
            print("saved", e["slug"])
        except Exception as ex:  # noqa: BLE001
            print("failed:", e["name"], ex)
        time.sleep(1.5)


if __name__ == "__main__":
    main()

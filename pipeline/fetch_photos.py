"""Official portraits of every politician on the site, from the Knesset website.

For each person (current and former MKs in data/cache/activity.json, plus current government
members) it asks the Knesset website API for the portrait URL and stores two small WebP files:

  site/img/p/<pid>.webp   portrait, 300x400, for profile pages and cards
  site/img/f/<pid>.webp   face, 128x128, for seats in the plenum and the cabinet table

A portrait is downloaded again only when the Knesset publishes a new file for it
(data/cache/photos.json remembers the source file of each one).

Needs Pillow (pip install pillow).
Run:  python pipeline/fetch_photos.py            (add --recrop to only rebuild the faces)
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import get_json, http_get, site_to_person, WEBAPI  # noqa: E402

from PIL import Image  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
C = os.path.join(ROOT, "data", "cache")
IMG = os.path.join(ROOT, "site", "img")
MANIFEST = os.path.join(C, "photos.json")


def load(name, default):
    try:
        return json.load(open(os.path.join(C, name)))
    except FileNotFoundError:
        return default


def crops(raw):
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    # portrait 3:4, anchored to the top (the Knesset photos are head-and-shoulders, 2:3)
    ph = min(h, round(w * 4 / 3))
    portrait = im.crop((0, 0, w, ph)).resize((300, 400), Image.LANCZOS)
    return portrait, face_of(portrait)


def face_of(portrait):
    """The square shown inside a round seat: the whole head with a little of the collar, so the
    circle doesn't cut through the face (taken from the 300x400 portrait)."""
    side, y0 = 264, 32
    x0 = (300 - side) // 2
    return portrait.crop((x0, y0, x0 + side, y0 + side)).resize((128, 128), Image.LANCZOS)


def recrop():
    """Rebuild every face from the stored portraits, without downloading (after changing face_of)."""
    n = 0
    for f in os.listdir(os.path.join(IMG, "p")):
        if f.endswith(".webp"):
            face_of(Image.open(os.path.join(IMG, "p", f)).convert("RGB")).save(
                os.path.join(IMG, "f", f), "WEBP", quality=82, method=6)
            n += 1
    print("recropped", n, "faces")


def main():
    os.makedirs(os.path.join(IMG, "p"), exist_ok=True)
    os.makedirs(os.path.join(IMG, "f"), exist_ok=True)
    A = load("activity.json", {"people": []})
    LOB = load("lobby.json", {"mks": [], "government": []})
    site = site_to_person()
    json.dump(site, open(os.path.join(C, "site_to_person.json"), "w"))
    to_site = {}
    for s, pid in site.items():
        to_site.setdefault(pid, s)
    for m in LOB["mks"] + LOB.get("government", []):
        if m.get("pid") and m.get("siteId"):
            to_site[m["pid"]] = m["siteId"]
    pids = {p["id"] for p in A["people"]} | {g["pid"] for g in LOB.get("government", []) if g.get("pid")}

    man = load("photos.json", {})
    # official portraits rarely change: a full check (one request per person) runs once a week;
    # on other days only people without a photo yet are looked up
    from datetime import date, timedelta
    weekly = man.get("_checked", "") <= (date.today() - timedelta(days=7)).isoformat()
    got = fail = same = 0
    for pid in sorted(pids):
        if not weekly and str(pid) in man and os.path.exists(os.path.join(IMG, "f", f"{pid}.webp")):
            same += 1
            continue
        sid = to_site.get(pid)
        if not sid:
            fail += 1
            continue
        try:
            h = get_json(f"{WEBAPI}MKs/GetMkdetailsHeader?mkId={sid}&languageKey=he") or {}
        except Exception as e:  # noqa: BLE001
            print("header failed", pid, e)
            fail += 1
            continue
        url = h.get("MkImage") or h.get("LobbyImage")
        if not url:
            fail += 1
            continue
        src = re.sub(r"\?.*$", "", url)
        have = os.path.exists(os.path.join(IMG, "f", f"{pid}.webp"))
        if man.get(str(pid)) == src and have:
            same += 1
            continue
        try:
            _, raw = http_get(src, headers={"Accept": "image/*"})
            portrait, face = crops(raw)
        except Exception as e:  # noqa: BLE001
            print("image failed", pid, src, e)
            fail += 1
            continue
        portrait.save(os.path.join(IMG, "p", f"{pid}.webp"), "WEBP", quality=80, method=6)
        face.save(os.path.join(IMG, "f", f"{pid}.webp"), "WEBP", quality=82, method=6)
        man[str(pid)] = src
        got += 1
    if weekly:
        man["_checked"] = date.today().isoformat()
    json.dump(man, open(MANIFEST, "w"), indent=0)
    print(f"photos: {got} new, {same} unchanged, {fail} without a photo")


if __name__ == "__main__":
    recrop() if "--recrop" in sys.argv else main()

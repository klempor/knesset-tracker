"""Social links of members, cleaned.

The Knesset publishes a member's links in five fields (Facebook, Twitter, Instagram, YouTube,
website), but members fill them as they like: an Instagram or TikTok link in the website field,
share links full of tracking parameters, an address without https. Here every link is filed by
its domain, stripped of tracking, and kept in data/cache/social.json, so a member who left the
Knesset (and the Knesset's list) keeps the links they had.
"""
import json
import os
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ORDER = ["facebook", "x", "instagram", "tiktok", "telegram", "youtube", "threads", "linkedin", "website"]
DOMAINS = [("facebook", r"(^|\.)(facebook\.com|fb\.com|fb\.me)$"), ("x", r"(^|\.)(twitter\.com|x\.com)$"),
           ("instagram", r"(^|\.)instagram\.com$"), ("tiktok", r"(^|\.)tiktok\.com$"), ("telegram", r"(^|\.)(t\.me|telegram\.me)$"),
           ("youtube", r"(^|\.)(youtube\.com|youtu\.be)$"), ("threads", r"(^|\.)threads\.(net|com)$"),
           ("linkedin", r"(^|\.)linkedin\.com$")]
# not a member's own channel
SKIP = r"(^|\.)(wikipedia\.org|knesset\.gov\.il|goo\.gl|bit\.ly|linktr\.ee)$"
# query keys that only track the share (a Facebook profile.php?id= keeps its id)
TRACK = re.compile(r"^(utm_.*|mibextid|rdid|share_url|fref|ref|refid|ref_src|lang|hl|locale|s|t|si|igsh|igshid|igsi|xtok|dmpr|mdxt|_rdr|sk|_t|is_from_webapp|sender_device|feature|exln)$")
FILE = os.path.join(os.path.dirname(__file__), "..", "data", "cache", "social.json")


def clean(u):
    """(kind, url) for one link, or None."""
    u = (u or "").strip()
    if not u or " " in u:
        return None
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u.lstrip("/")
    s = urlsplit(u)
    host = s.netloc.lower().split("@")[-1].split(":")[0]
    if not host or "." not in host or re.search(SKIP, host):
        return None
    kind = next((k for k, rx in DOMAINS if re.search(rx, host)), "website")
    q = urlencode([(k, v) for k, v in parse_qsl(s.query) if not TRACK.match(k)])
    path = s.path.rstrip("/") if s.path not in ("", "/") else ""
    out = urlunsplit(("https", s.netloc, path, q, ""))
    return kind, out


def links(m):
    """The links of one member in the Knesset's list, by kind, first of each kind."""
    out = {}
    for f in ("facebook", "twitter", "instagram", "youtube", "website"):
        r = clean(m.get(f))
        if r and r[0] not in out:
            out[r[0]] = r[1]
    return {k: out[k] for k in ORDER if k in out}


def update(lobby_mks):
    """Merge today's links into the kept file: today's list wins for whoever is in it."""
    kept = json.load(open(FILE)) if os.path.exists(FILE) else {}
    for m in lobby_mks:
        if m.get("pid"):
            kept[str(m["pid"])] = links(m)
    kept = {k: v for k, v in kept.items() if v}
    with open(FILE, "w") as f:
        json.dump(kept, f, ensure_ascii=False, sort_keys=True, indent=0)
    return {int(k): v for k, v in kept.items()}

"""Thin clients for the Knesset's public data endpoints.

* OData v4  – https://knesset.gov.il/OdataV4/ParliamentInfo/   (100 rows per page)
* WebSiteApi – https://knesset.gov.il/WebSiteApi/knessetapi/  (MK lobby, live presence)
* Protocol files – https://fs.knesset.gov.il/<knesset>/Committees/<n>_ptv_<id>.doc (really .docx)
"""
import io
import os
import json
import re
import time
import zipfile
import zlib
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

ODATA = "https://knesset.gov.il/OdataV4/ParliamentInfo/"
WEBAPI = "https://knesset.gov.il/WebSiteApi/knessetapi/"
UA = "Mozilla/5.0 (knesset-tracker; civic transparency project)"


import threading

# The Knesset's firewall answers 481/473/429 when a client asks too fast. We keep a global
# pace (MIN_GAP seconds between requests across all threads) and back off for a minute
# whenever it pushes back.
MIN_GAP = 0.25
_lock = threading.Lock()
_next = [0.0]
BLOCK_CODES = {429, 473, 481, 503}


def _pace():
    with _lock:
        now = time.time()
        wait = max(0.0, _next[0] - now)
        _next[0] = max(now, _next[0]) + MIN_GAP
    if wait:
        time.sleep(wait)


def allowed(url):
    """Only the Knesset's own servers, over https. Addresses of files and pictures come inside the data, so
    a wrong one there must not make us read something else (another server, or file:// on this machine)."""
    u = urllib.parse.urlsplit(url)
    if u.scheme != "https" or not (u.hostname == "knesset.gov.il" or (u.hostname or "").endswith(".knesset.gov.il")):
        raise ValueError(f"not an address of the Knesset: {url[:120]}")
    return url


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, allowed(newurl))


_open = urllib.request.build_opener(_Stay).open
MAX_BYTES = 80_000_000   # far above any real answer


def read_max(r, most=MAX_BYTES):
    b = r.read(most + 1)
    if len(b) > most:
        raise ValueError("the answer is too large")
    return b


def http_get(url, headers=None, tries=6, timeout=60):
    allowed(url)
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    last = None
    for i in range(tries):
        _pace()
        try:
            req = urllib.request.Request(url, headers=h)
            with _open(req, timeout=timeout) as r:
                return r.status, read_max(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 400):
                raise
            last = e
            if e.code in BLOCK_CODES:
                time.sleep(60)
                continue
        except ValueError:   # a wrong address or a huge file: asking again will not help
            raise
        except Exception as e:  # network hiccup
            last = e
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"GET failed {url}: {last}")


def get_json(url):
    _, body = http_get(url)
    return json.loads(body.decode("utf-8"))


def odata_all(entity, flt=None, select=None, workers=4, order="Id"):
    """Fetch every row of an entity (optionally filtered) using parallel $skip paging."""
    q = {"$orderby": order}
    if flt:
        q["$filter"] = flt
    if select:
        q["$select"] = select
    base = ODATA + entity + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)
    first = get_json(base + "&$count=true")
    total = first.get("@odata.count", len(first["value"]))
    rows = list(first["value"])
    page = len(first["value"]) or 100
    skips = list(range(page, total, page))

    def one(s):
        return get_json(f"{base}&$skip={s}")["value"]

    with ThreadPoolExecutor(workers) as ex:
        for chunk in ex.map(one, skips):
            rows.extend(chunk)
    return rows


RAW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "raw")
FULL_EVERY = 7  # days between full re-downloads of a table


def odata_sync(name, entity, flt=None, select=None, workers=4):
    """Every row of an entity, like odata_all, but kept in data/raw/<name>.json between runs: after
    the first run only rows added or changed since the last one (by LastUpdatedDate) are fetched
    and merged in. The whole table is fetched again when the number of rows is not the Knesset's, and
    once a week. On GitHub, data/raw is kept between runs by actions/cache; without it, this is a full
    download, exactly like odata_all."""
    cols = [c for c in (select or "").split(",") if c]
    if cols:
        cols = ["Id"] * ("Id" not in cols) + cols + ["LastUpdatedDate"] * ("LastUpdatedDate" not in cols)
    sel = ",".join(cols) or None
    path = os.path.join(RAW, name + ".json")
    snap = None
    if os.path.exists(path):
        try:
            snap = json.load(open(path))
        except ValueError:
            snap = None
    week_ago = (date.today() - timedelta(days=FULL_EVERY)).isoformat()
    rows = None
    if snap and snap.get("sig") == [entity, flt, sel] and snap.get("full", "") > week_ago and snap.get("mark"):
        f = f"LastUpdatedDate ge {snap['mark']}"
        new = odata_all(entity, f"({flt}) and {f}" if flt else f, sel, workers)
        rows = snap["rows"]
        for r in new:
            rows[str(r["Id"])] = r
        print(f"  {entity}: {len(new)} new or changed rows (of {len(rows)})")
        # rows also appear with an old date (the Knesset releases bills weeks after they were filed, and
        # their initiators keep the day of filing) and disappear without one. The count tells
        there = odata_count(entity, flt) - snap.get("twice", 0)
        if there != len(rows):
            print(f"  {entity}: the Knesset has {there} rows, not {len(rows)}")
            rows = None
    if rows is None:
        got = odata_all(entity, flt, sel, workers)
        rows = {str(r["Id"]): r for r in got}
        # a few votes are listed there more than once; without this the counts would never agree
        snap = {"sig": [entity, flt, sel], "full": date.today().isoformat(), "twice": len(got) - len(rows)}
        print(f"  {entity}: full download, {len(rows)} rows")
    marks = [r["LastUpdatedDate"] for r in rows.values() if r.get("LastUpdatedDate")]
    snap["rows"] = rows
    snap["mark"] = max(marks) if marks else None
    os.makedirs(RAW, exist_ok=True)
    tmp = path + ".tmp"
    json.dump(snap, open(tmp, "w"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)
    return sorted(rows.values(), key=lambda r: r["Id"])


def odata_count(entity, flt):
    q = urllib.parse.urlencode({**({"$filter": flt} if flt else {}), "$count": "true", "$top": "0"},
                               quote_via=urllib.parse.quote)
    return get_json(f"{ODATA}{entity}?{q}").get("@odata.count", 0)


def site_to_person():
    """Knesset-website MK id -> OData PersonID. Uses the older OData v3 service: in v4 the
    KnsID column of KNS_MkSiteCode does not match KNS_Person.Id (checked Dec 2026)."""
    # The service's page size varies (it sometimes returns fewer than 100 rows mid-way), so
    # page by the total count rather than stopping at the first short page.
    out, skip, total = {}, 0, None
    while True:
        j = get_json("https://knesset.gov.il/Odata/ParliamentInfo.svc/KNS_MkSiteCode()"
                     f"?$format=json&$select=KnsID,SiteId&$inlinecount=allpages&$skip={skip}")
        rows = j["value"]
        if total is None:
            total = int(j.get("odata.count") or 0)
        for r in rows:
            out[int(r["SiteId"])] = int(r["KnsID"])
        skip += len(rows)
        if not rows or skip >= total:
            return out


def lobby():
    return get_json(WEBAPI + "MkLobby/GetMkLobbyData?lang=he")


def presence():
    return get_json(WEBAPI + "MKs/GetMksPresence")


# ---------- committee protocols ----------

def protocol_head_text(url, nbytes=24000):
    """Read the start of a protocol (.doc that is really a .docx zip) using an HTTP
    Range request and return the first part of its text, enough for the attendance list."""
    _, data = http_get(url, headers={"Range": f"bytes=0-{nbytes - 1}", "Accept": "*/*"})
    if data[:2] != b"PK":
        return None
    p = 0
    while p + 30 < len(data) and data[p:p + 4] == b"PK\x03\x04":
        method = int.from_bytes(data[p + 8:p + 10], "little")
        csize = int.from_bytes(data[p + 18:p + 22], "little")
        nlen = int.from_bytes(data[p + 26:p + 28], "little")
        elen = int.from_bytes(data[p + 28:p + 30], "little")
        name = data[p + 30:p + 30 + nlen].decode("utf-8", "replace")
        start = p + 30 + nlen + elen
        if name == "word/document.xml":
            comp = data[start:start + csize] if csize else data[start:]
            if method == 0:
                xml = comp
            else:
                d = zlib.decompressobj(-15)
                try:
                    xml = d.decompress(comp)
                except zlib.error:
                    xml = d.unconsumed_tail or b""
            s = xml.decode("utf-8", "ignore")
            s = s.replace("</w:p>", "\n")
            return re.sub(r"<[^>]+>", "", s)
        if not csize:
            return None
        p = start + csize
    return None


ENDS = re.compile(r"^(מוזמנים|מוזמנות|ייעוץ משפטי|יועץ משפטי|יועצת משפטית|מנהל הוועדה|מנהלת הוועדה|"
                  r"מנהלות הוועדה|רישום פרלמנטרי|סדר היום|קצרנית|קצרן|רכז הוועדה|רכזת הוועדה)")


def extract_attendees(text):
    """Return the names listed under 'נכחו' → 'חברי הוועדה' / 'חברי הכנסת'."""
    lines = [re.sub(r"\s+", " ", l).strip() for l in text.split("\n")]
    lines = [l for l in lines if l]
    i = next((k for k, l in enumerate(lines) if l.startswith("נכחו")), None)
    if i is None:
        i = next((k for k, l in enumerate(lines) if l.startswith("חברי הוועדה")), None)
    if i is None:
        return None
    names, on = [], False
    for l in lines[i:i + 80]:
        if ENDS.match(l):
            break
        if re.match(r"^(חברי|חברות)", l) and l.endswith(":"):
            on = True
            continue
        if l.startswith("נכחו"):
            continue
        if not on:
            continue
        if l.endswith(":"):
            on = "חבר" in l
            continue
        if l in ("–", "-"):
            continue
        n = re.split(r"\s+[–-]\s+|\s*–\s*", l)[0].strip()
        if 4 <= len(n) <= 40:
            names.append(n)
    return names


TITLES = re.compile(r"\b(דר|ד ר|פרופ|הרב|עוד|עו ד|השר|השרה|סגן השר|סגנית השר|חהכ|ח כ)\b")


def norm_name(s):
    s = re.sub(r"[\"'״׳`]", "", s)
    s = re.sub(r"[-־]", " ", s)
    s = TITLES.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


class NameMatcher:
    """Match protocol names ('first last', nicknames) to Knesset PersonIDs."""

    def __init__(self, persons, mk_ids):
        self.mk_ids = set(mk_ids)
        self.idx = {}
        self.skel = {}
        for p in persons:
            f, l = (p.get("FirstName") or "").strip(), (p.get("LastName") or "").strip()
            self._add(f"{f} {l}", p["Id"])
            for t in norm_name(f).split(" "):
                if len(t) > 1:
                    self._add(f"{t} {l}", p["Id"])
            # double surnames are often shortened: "אפרת רייטן" for רייטן מרום, "מטי צרפתי" for הרכבי צרפתי
            parts = norm_name(l).split(" ")
            if len(parts) > 1:
                for t in parts:
                    if len(t) > 2:
                        self._add(f"{f} {t}", p["Id"])

    @staticmethod
    def skeleton(s):
        # spelling variants (מישרקי/משריקי, ואליד/וליד, אל הואשלה/אלהואשלה) collapse to one key
        return re.sub(r"[\sויאה]", "", norm_name(s))

    def _add(self, k, pid):
        k = norm_name(k)
        if k:
            self.idx.setdefault(k, set()).add(pid)
            self.skel.setdefault(self.skeleton(k), set()).add(pid)

    def _lookup(self, name):
        s = self.idx.get(norm_name(name))
        if not s:
            s = self.skel.get(self.skeleton(name))
        return s

    # everyday first names used in protocols for the formal ones in the person table
    NICK = {"יוסי": "יוסף", "מטי": "מתי", "מוטי": "מרדכי", "קובי": "יעקב", "אבי": "אברהם", "צחי": "יצחק",
            "שולי": "שולמית", "רובי": "ראובן", "איציק": "יצחק", "בני": "בנימין", "דודי": "דוד"}

    def match(self, name):
        w0 = norm_name(name).split(" ")
        if w0 and w0[0] in self.NICK and not self._lookup(name):
            name = " ".join([self.NICK[w0[0]]] + w0[1:])
        s = self._lookup(name)
        if not s:
            # role prefixes such as "שר הבינוי והשיכון זאב אלקין": try the trailing words
            w = norm_name(name).split(" ")
            tries = [" ".join(w[-n:]) for n in (2, 3) if len(w) > n]
            if len(w) >= 3:
                tries.append(f"{w[0]} {w[-1]}")  # middle names: "אברהם בניהו בצלאל"
            for t in tries:
                s = self._lookup(t)
                if s:
                    break
        if not s:
            return None
        if len(s) == 1:
            return next(iter(s))
        m = [x for x in s if x in self.mk_ids]
        return m[0] if m else sorted(s)[0]

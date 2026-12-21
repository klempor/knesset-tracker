"""MKs' public-contact budget spending, from the Excel files the Knesset publishes at
https://main.knesset.gov.il/mk/Pages/MKExpenses.aspx (one file per year, plus the latest half-year).

Produces per member and per period: total, spending by category, top suppliers and the largest
purchases. Names in the files are "last first"; they are matched to MK ids by their set of words.
"""
import io
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(__file__), "..")
PAGE = "https://main.knesset.gov.il/mk/Pages/MKExpenses.aspx"
BASE = "https://main.knesset.gov.il"


def norm_tokens(name):
    s = re.sub(r"[\"'״׳`()]", " ", name or "")
    s = re.sub(r"[-־]", " ", s)
    return frozenset(t for t in s.split() if t)


def skel(tok):
    return re.sub(r"[ויאה]", "", tok)


class Matcher:
    """Match "last first" spreadsheet names to MKs: same set of words, or the same words up to
    spelling (מרב/מירב, גד/גדי) with at most one word differing."""

    def __init__(self, people):
        self.people = [(p["id"], norm_tokens(p["n"])) for p in people]
        # surname = last word(s) of "first last"; also keep the last two words for double surnames
        self.surnames = {}
        for p in people:
            w = re.sub(r"[\"'״׳`()]", " ", p["n"]).replace("-", " ").split()
            self.surnames[p["id"]] = {w[-1]} if w else set()

    ALIASES = {"אל הואשלה ואליד": "וליד אלהואשלה", "ביטון דבורה": "דבי ביטון", "דיכטר אברהם משה": "אבי דיכטר"}

    def match(self, name):
        name = self.ALIASES.get(" ".join(name.split()), name)
        t = norm_tokens(name)
        exact = [pid for pid, toks in self.people if toks == t]
        if len(exact) == 1:
            return exact[0]
        st = [skel(x) for x in t]

        def score(toks):
            sk = {skel(x) for x in toks}
            return sum(1 for x in st if x in sk)
        scored = [(score(toks), pid, toks) for pid, toks in self.people]
        best = max(s_ for s_, _, _ in scored)
        top = [pid for s_, pid, _ in scored if s_ == best]
        if best >= 2 and len(top) == 1:
            return top[0]
        if best >= 1:
            # one shared word: accept only if it is the candidate's surname and only one MK has it
            sur = [pid for s_, pid, toks in scored if s_ >= 1 and any(skel(w) in st for w in list(self.surnames[pid]))]
            if len(sur) == 1:
                return sur[0]
        return None


def period_label(fname):
    m = re.search(r"(\d{4})(Q2|Q4|H1)?", fname)
    if not m:
        return fname
    y, q = m.group(1), m.group(2)
    return f"{y} (ינואר–יוני)" if q in ("Q2", "H1") else y


def parse(blob, fname, matcher):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header, idx = None, {}
    agg = defaultdict(lambda: {"total": 0.0, "cat": defaultdict(float), "sup": defaultdict(float), "n": 0, "big": []})
    names = {}
    for r in rows:
        if header is None:
            if r and any(c and "חבר הכנסת" in str(c) for c in r):
                header = [str(c or "") for c in r]
                for i, h in enumerate(header):
                    if "חבר הכנסת" in h:
                        idx["name"] = i
                    elif "סעיף" in h or "רכישות" in h:
                        idx["cat"] = i
                    elif "ספק" in h or "בית עסק" in h:
                        idx["sup"] = i
                    elif "תאריך" in h:
                        idx["date"] = i
                    elif "סכום" in h:
                        idx["amt"] = i
            continue
        if not r or r[idx["name"]] in (None, ""):
            continue
        try:
            amt = float(r[idx["amt"]] or 0)
        except (TypeError, ValueError):
            continue
        nm = str(r[idx["name"]]).strip()
        a = agg[nm]
        a["total"] += amt
        a["n"] += 1
        cat = str(r[idx["cat"]] or "אחר").strip()
        a["cat"][cat] += amt
        if "sup" in idx:
            sup = str(r[idx["sup"]] or "").strip()
            if sup:
                a["sup"][sup] += amt
            d = r[idx["date"]] if "date" in idx else None
            a["big"].append((amt, cat, sup, d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d or "")[:10]))
    out = []
    for nm, a in agg.items():
        pid = matcher.match(nm)
        a["big"].sort(key=lambda x: -x[0])
        out.append({"pid": pid, "name": nm, "period": period_label(fname), "file": fname,
                    "total": round(a["total"]), "n": a["n"],
                    "items": sorted([[k, round(v)] for k, v in a["cat"].items()], key=lambda x: -x[1]),
                    "suppliers": sorted([[k, round(v)] for k, v in a["sup"].items()], key=lambda x: -x[1])[:6],
                    "largest": [[round(x[0]), x[1], x[2], x[3]] for x in a["big"][:5]]})
    return out


def file_links():
    with urllib.request.urlopen(urllib.request.Request(PAGE, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
        html = r.read().decode("utf-8", "ignore")
    return sorted(set(re.findall(r'href="(/mk/Documents/MKExpenses[^"]+\.xlsx)"', html, re.I)))


def build(people, local_files=None):
    matcher = Matcher(people)
    reports = []
    if local_files:
        for f in local_files:
            reports += parse(open(f, "rb").read(), os.path.basename(f), matcher)
    else:
        for link in file_links():
            with urllib.request.urlopen(urllib.request.Request(BASE + link, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
                reports += parse(r.read(), os.path.basename(link), matcher)
    return reports


def merge_kept(rep, path):
    """The reports kept from earlier runs, with the periods fetched now replaced.

    The Knesset page sometimes shows no files (to some networks, or while it changes): a run that
    found nothing must not wipe what was kept, and a period is only replaced by a fresh copy of it.
    """
    old = json.load(open(path)).get("reports", []) if os.path.exists(path) else []
    got = {r["period"] for r in rep}
    kept = [r for r in old if r["period"] not in got]
    if not rep:
        print(f"expense spreadsheets: none found, keeping the {len(old)} kept reports")
    return kept + rep


if __name__ == "__main__":
    act = json.load(open(os.path.join(ROOT, "data", "cache", "activity.json")))
    rep = build(act["people"], sys.argv[1:] or None)
    out = os.path.join(ROOT, "data", "cache", "expenses_xlsx.json")
    rep = merge_kept(rep, out)
    json.dump({"reports": rep}, open(out, "w"), ensure_ascii=False)
    print(len(rep), "member-period reports;", sum(1 for r in rep if not r["pid"]), "unmatched")

"""Cuts site/data.json into what the site loads, so that a slow connection shows something soon.

  d/core.json     everything the first screens need: the sitting Knesset, and one line per person
                  about the earlier ones (a quarter of the whole);
  d/p/<id>.json   the details of one person's page;
  d/c/<id>.json   a committee's earlier sessions, fetched when someone asks for more of its schedule;
  d/more.json     the rest (the archive), fetched in the background;
  d/expenses.json every purchase of every office, a third of the whole: fetched only by whoever downloads it all
                  (a person's own are in d/p/<id>.json, and the totals are in core.json);
  img/now.webp    the faces of everyone in the plenum and the government in one small picture,
                  instead of 130 separate files. Each place in it is given by its index in core "sprite".

data.json itself stays whole: it is the open data people download. Runs at the end of build.py and
of build_pages.py.
"""
import hashlib
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from insights import build as insights  # noqa: E402

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
OUT = os.path.join(SITE, "d")
CELL = 64
# fields kept in core.json for an earlier Knesset (cards, history and ranks show these)
OLD = ("faction", "mkFrom", "mkTo", "mkDays", "regDays", "minDays", "track", "score", "rank", "of", "side",
       "blocRank", "blocOf", "bloc", "mkBloc", "interim", "partial", "voteRate", "alt", "minTo")
# fields of the sitting Knesset that only a person's own page (or the comparison) shows
OWN = ("cmtList", "committees", "rec", "hand")
TOP = ("govs", "pastCommittees")


def write(path, obj):
    """Written only when it changed, so that git and the caches see only real changes."""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != s:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(s)
    return len(s.encode())


def sprite(ids):
    """One picture of all the faces, in the order of ids; made again only when a face changed."""
    try:
        from PIL import Image
    except ImportError:
        print("no Pillow: the faces picture was not remade")
        return None
    src = [os.path.join(SITE, "img", "f", f"{i}.webp") for i in ids]
    key = hashlib.sha1(f"{CELL}|{ids}|".encode() + b"".join(open(f, "rb").read() for f in src)).hexdigest()
    out, mark = os.path.join(SITE, "img", "now.webp"), os.path.join(SITE, "..", "data", "cache", "sprite.json")
    cols = 12
    if not (os.path.exists(out) and os.path.exists(mark) and json.load(open(mark)).get("key") == key):
        im = Image.new("RGB", (cols * CELL, -(-len(ids) // cols) * CELL), "#dfe5ec")
        for n, f in enumerate(src):
            im.paste(Image.open(f).convert("RGB").resize((CELL, CELL), Image.LANCZOS), (n % cols * CELL, n // cols * CELL))
        im.save(out, "WEBP", quality=68, method=6)
        json.dump({"key": key}, open(mark, "w"))
    return {"cols": cols, "ids": ids}


def recent(D, keep=6, days=10):
    """The committees with the sessions the pages show at once: those to come, those of the last days (the day's
    agenda replaces them, see extra.js) and the last few held. The earlier ones go to d/c/<id>.json: a committee
    may hold a thousand sessions in a term, and core.json is loaded by every page."""
    edge = str(date.fromisoformat(D["generated"][:10]) - timedelta(days=days))
    out, folder = [], os.path.join(OUT, "c")
    files = set()
    for c in D["now"]["committees"]:
        S = sorted(c.get("sessions") or [], key=lambda x: x["start"], reverse=True)
        held, near, old = 0, [], []
        for x in S:
            if x["start"][:10] >= edge or held < keep:
                near.append(x)
                held += x["start"][:10] < edge and x["status"] in (None, "", "פעילה")
            else:
                old.append(x)
        c = {**c, "sessions": near}
        if old:
            c["older"] = {"n": len(old), "held": sum(x["status"] in (None, "", "פעילה") for x in old)}
            write(os.path.join(folder, f"{c['id']}.json"), old)
            files.add(f"{c['id']}.json")
        by = {x["id"]: x for x in S}
        if c.get("told"):
            c["told"] = [{"id": i, "start": by[i]["start"], "topics": by[i]["topics"]} for i in c["told"]]
        out.append(c)
    for f in os.listdir(folder) if os.path.isdir(folder) else []:   # a committee of an earlier Knesset
        if f not in files:
            os.remove(os.path.join(folder, f))
    return out


def split():
    D = json.load(open(os.path.join(SITE, "data.json"), encoding="utf-8"))
    now = D["now"]["knesset"]
    core = {k: v for k, v in D.items() if k not in TOP + ("people",)}
    core["now"] = {**D["now"], "committees": recent(D)}
    more = {k: D[k] for k in TOP if k in D}
    # numbers of the earlier governments, for the Knesset menu
    core["govs"] = {k: {"gov": g.get("gov")} for k, g in (D.get("govs") or {}).items()}
    # how members vote and work together: a page of its own, and a few lines on each person's page
    ins, per = insights(D)
    if ins:
        write(os.path.join(OUT, "insights.json"), ins)
    # what each minister was at the end of an earlier Knesset
    role = {}
    for k, g in (D.get("govs") or {}).items():
        for m in g.get("members") or []:
            role.setdefault(m["pid"], {})[k] = (m.get("titles") or [m.get("roles")])[0] or ""
    # how many times each was sent out of a debate, called to order and warned, and brought on a recess (order.py)
    told, f = {}, os.path.join(OUT, "order.json")
    for k, x in (json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}).items():
        for p, *n in x["mk"]:
            told.setdefault(p, {})[k] = [*n[:3], n[4]]
    years = D.get("expenseYears") or []
    full = next((y for y in reversed(years) if "(" not in y), years[-1] if years else None)
    core["people"], more["people"], spent = [], {}, {}
    # what all the offices together spent the most on, in the last period (the home page shows it)
    sums = {}
    for p in D["people"]:
        for e in p.get("expenses") or []:
            if years and e["period"] == years[-1]:
                for i in e["items"]:
                    sums[i[0]] = sums.get(i[0], 0) + i[1]
    core["expenseTop"] = [[c, round(v)] for c, v in sorted(sums.items(), key=lambda t: -t[1])[:8]]
    for p in D["people"]:
        c, rest = {k: v for k, v in p.items() if k not in ("k", "expenses")}, {"k": {}}
        if p["id"] in role:
            rest["govRole"] = role[p["id"]]
        if p["id"] in per:
            rest["ins"] = per[p["id"]]
        if p["id"] in told:
            rest["ord"] = told[p["id"]]
        if p.get("expenses"):
            rest["expenses"] = p["expenses"]
            c["expenses"] = [{f: e.get(f) for f in ("period", "total", "n", "rank", "of")}
                             for i, e in enumerate(p["expenses"]) if i == 0 or e["period"] == full]
        c["k"] = {}
        for kn, x in p["k"].items():
            # no score yet in this Knesset: the quick card shows the parts of the last one
            old = OLD + ("pillars",) if (p["k"].get(now) or {}).get("score") is None and now in p["k"] else OLD
            here = (lambda f: f not in OWN) if kn == now else (lambda f: f in old)
            c["k"][kn] = {f: v for f, v in x.items() if here(f)}
            rest["k"][kn] = {f: v for f, v in x.items() if not here(f)}
        core["people"].append(c)
        more["people"][str(p["id"])] = {k: v for k, v in rest.items() if k != "expenses"}
        if p.get("expenses"):
            spent[str(p["id"])] = p["expenses"]
        write(os.path.join(OUT, "p", f"{p['id']}.json"), rest)
    # the median member's spending per category: a person's page compares with it
    cats = {}
    for p in D["people"]:
        for e in p.get("expenses") or []:
            cats.setdefault(e["period"], []).append(dict((i[0], i[1]) for i in e["items"]))
    core["expenseMedians"] = {y: {c: v for c in sorted({c for r in rows for c in r})
                                  if (v := sorted(r.get(c, 0) for r in rows)[len(rows) // 2])} for y, rows in cats.items()}
    photos = set(D.get("photos") or [])
    ids = sorted({m["pid"] for m in D["now"]["members"]} | {g["pid"] for g in D["now"]["government"]})
    core["sprite"] = sprite([i for i in ids if i in photos])
    a = write(os.path.join(OUT, "core.json"), core)
    b = write(os.path.join(OUT, "more.json"), more)
    write(os.path.join(OUT, "expenses.json"), spent)
    print(f"d/core.json {a // 1024} KB, d/more.json {b // 1024} KB, {len(core['people'])} people")


if __name__ == "__main__":
    split()

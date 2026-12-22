"""Hours in the Knesset building, day by day, from 'Zman Knesset' (zmanknesset.co.il).

The Knesset publishes who is in the building right now and keeps no history. Zman Knesset follows
that board all day, records when each member comes in and goes out, and publishes the hours for any
dates. Its about page welcomes quoting its figures and asks for a credit and a link, which the site
gives. Its robots.txt allows this page and closes its API and exports, so only the page is read:
one page a day of data, one at a time, 20 seconds apart, and only for days we do not have yet.

Every full day becomes one line in data/presence/days/YYYY-MM.jsonl:
  {"d": "2026-12-14", "m": {"<PersonID>": minutes, ...}}
with 0 for whoever is on the page and did not come. The page lists only those who serve today, also
for older dates, so someone who has left since is not in "m": not measured, which is not "absent".

A day is saved only if the page is really about that day (for dates it has no data for, the site
answers with other dates) and lists the whole Knesset. A failure never stops the daily run: the
days still missing are tried again on the next one.
"""
import glob
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import site_to_person  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
DAYS = os.path.join(ROOT, "data", "presence", "days")
MAP = os.path.join(ROOT, "data", "cache", "site_to_person.json")
URL = "https://zmanknesset.co.il/presence/all?from_date={0}&to_date={0}"
FIRST = "2026-11-11"   # the first day they publish: the day the 26th Knesset was sworn in
PAUSE = 20             # seconds between pages; at 3 the site answered 429 (too many requests)
PER_RUN = 5            # days in one daily run; --all lifts it (the first time)
ROW = re.compile(r'<tr class="row pr_row[^"]*"(.*?)(?=<tr class="row pr_row|</tbody>)', re.S)


def saved():
    out = {}
    for f in sorted(glob.glob(os.path.join(DAYS, "*.jsonl"))):
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                out[r["d"]] = r["m"]
    return out


def save(days):
    os.makedirs(DAYS, exist_ok=True)
    months = {}
    for d in sorted(days):
        months.setdefault(d[:7], []).append(json.dumps({"d": d, "m": days[d]}, separators=(",", ":")))
    for m, lines in months.items():
        with open(os.path.join(DAYS, m + ".jsonl"), "w") as f:
            f.write("\n".join(lines) + "\n")


def parse(page, day):
    """[(site id, name, seconds)] of one day's page; ValueError if it is not that day, whole."""
    got = re.findall(r'class="pr_(?:from|to)_input" value="([^"]*)"', page)
    if got != [day, day]:
        raise ValueError(f"asked for {day}, the page is about {got}")
    rows = []
    for m in ROW.finditer(page):
        r = m.group(1)
        site = re.search(r"globaldocs/MK/(\d+)/", r)
        name = re.search(r'pr_mk_link"[^>]*><span>([^<]+)', r)
        sec = re.search(r'data-col="time" data-num="(\d+)"', r)
        if not sec or int(sec.group(1)) > 25 * 3600:   # 25: the night the clock goes back
            raise ValueError(f"{day}: a row without sensible hours, the page has changed")
        rows.append((int(site.group(1)) if site else None,
                     html.unescape(name.group(1)) if name else "?", int(sec.group(1))))
    if len(rows) < 110:
        raise ValueError(f"{day}: only {len(rows)} people on the page")
    return rows


def site_map(need):
    """Knesset-website id -> PersonID; downloaded again when someone on the page is not in it."""
    m = {int(k): v for k, v in json.load(open(MAP)).items()} if os.path.exists(MAP) else {}
    if not need <= set(m):
        try:
            m = {**m, **site_to_person()}
            json.dump(m, open(MAP, "w"))
        except Exception as e:  # noqa: BLE001
            print("site ids not refreshed:", e)
    return m


def main():
    today = datetime.now(ZoneInfo("Asia/Jerusalem")).date()
    have = saved()
    d, want = date.fromisoformat(FIRST), []
    while d < today:   # full days only
        if d.isoformat() not in have:
            want.append(d.isoformat())
        d += timedelta(days=1)
    if "--all" not in sys.argv:
        want = want[-PER_RUN:]
    m, bad, new = None, 0, 0
    for i, day in enumerate(want):
        if i:
            time.sleep(PAUSE)
        try:
            req = urllib.request.Request(URL.format(day), headers={"User-Agent": "Mozilla/5.0 (compatible; data reader)"})
            with urllib.request.urlopen(req, timeout=40) as r:
                rows = parse(r.read().decode("utf-8"), day)
        except urllib.error.HTTPError as e:
            # they ask us to slow down or stay out: stop here, the next run goes on from this day
            print("presence stopped at", day, e, "retry after:", e.headers.get("Retry-After"))
            break
        except Exception as e:  # noqa: BLE001  (network, or a changed page)
            print("presence day skipped:", day, e)
            bad += 1
            if bad == 3:
                break
            continue
        here = {s for s, _, _ in rows if s}
        if m is None or not here <= set(m):
            m = site_map(here)
        lost = [(s, n) for s, n, _ in rows if s not in m]
        if lost:
            print(day, "not matched to a person:", lost)
        have[day] = {str(p): v for p, v in sorted((m[s], round(sec / 60)) for s, _, sec in rows if s in m)}
        save(have)
        new += 1
    print("presence days:", len(have), "saved,", new, "new,", len(want) - new, "still missing")


if __name__ == "__main__":
    main()

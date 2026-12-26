"""The agendas of the plenum and the committees, from a week back to two weeks ahead: site/d/day.json.

The sources are the Knesset's own:
  * the open data (OData): plenum sittings with the items on their agenda, votes with their time and
    result, committee sessions with their topics, room and status (a cancelled one is marked so);
  * the calendar of the Knesset's website, which announces a plenum sitting days before the open
    data has it.

.github/workflows/presence.yml runs this every half hour on working days, and publishes the site when
something changed; the daily run does it too. The file is written only when its content changed, so
"at" is the time of the last change.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from knesset_api import WEBAPI, UA, _pace, odata_all  # noqa: E402
from session_url import codes, session_url  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "site", "d", "day.json")
RES = os.path.join(ROOT, "data", "cache", "plenum_votes.json")   # results do not change: fetched once
TZ = ZoneInfo("Asia/Jerusalem")
BACK, AHEAD = 7, 14
FOR, AGAINST, ABSTAIN = 7, 8, 9


def clean(s):
    return " ".join((s or "").split())


def local(s):
    """'2026-12-23T11:00' in Israel, whatever offset the source wrote."""
    if not s:
        return None
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (d.astimezone(TZ) if d.tzinfo else d).strftime("%Y-%m-%dT%H:%M")


def utc(d):
    return datetime(d.year, d.month, d.day, tzinfo=TZ).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


def calendar(day):
    """[start] of the plenum sittings the Knesset's website announces for a day."""
    _pace()
    req = urllib.request.Request(WEBAPI + "KnessetMainEvents/GetEventsToday", method="POST",
                                 data=json.dumps({"SelectedDate": day}).encode(),
                                 headers={"User-Agent": UA, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        ev = json.loads(r.read()).get("CurrentEvents") or []
    return sorted({e["EventStart"][:16] for e in ev if e.get("EventType") == 1 and e.get("EventStart")})


def results(votes):
    """{vote id: [for, against, abstained]}"""
    have = json.load(open(RES)) if os.path.exists(RES) else {}
    new = False
    for v in votes:
        k = str(v["Id"])
        if k in have:
            continue
        rows = odata_all("KNS_PlenumVoteResult", f"VoteID eq {v['Id']}", "MkId,ResultCode", workers=1)
        n = [sum(r["ResultCode"] == c for r in rows) for c in (FOR, AGAINST, ABSTAIN)]
        if sum(n):   # published without results yet: asked again next time
            have[k] = n
            new = True
    if new:
        json.dump(have, open(RES, "w"), separators=(",", ":"))
    return have


def build(today):
    a, b = today - timedelta(days=BACK), today + timedelta(days=AHEAD + 1)
    span = f"StartDate ge {utc(a)} and StartDate lt {utc(b)}"
    days = {}

    def day(d):
        return days.setdefault(d, {"pl": [], "cm": []})

    # ---- the plenum
    ses = odata_all("KNS_PlenumSession", span, "Id,Number,KnessetNum,StartDate,FinishDate,IsSpecialMeeting", workers=2)
    votes = []
    for s in sorted(ses, key=lambda s: s["StartDate"]):
        items = odata_all("KNS_PlmSessionItem", f"PlenumSessionID eq {s['Id']}",
                          "Id,ItemID,ItemTypeID,ItemTypeDesc,Ordinal,Name,StatusID,IsDiscussion", workers=1)
        vs = odata_all("KNS_PlenumVote", f"SessionID eq {s['Id']}",
                       "Id,VoteDateTime,ItemID,VoteTitle,VoteSubject,ForOptionDesc,IsNoConfidenceInGov", workers=1)
        votes += vs
        # what is debated is the agenda; the rest are papers laid on the table (often a hundred bills at once)
        talk = sorted((i for i in items if i.get("IsDiscussion")), key=lambda i: (i.get("Ordinal") or 0, i["Id"]))
        laid = [i for i in items if not i.get("IsDiscussion")]
        start = local(s["StartDate"])
        day(start[:10])["pl"].append({
            "id": s["Id"], "n": s.get("Number"), "start": start, "end": local(s.get("FinishDate")),
            **({"special": True} if s.get("IsSpecialMeeting") else {}),
            "items": [{"i": i["ItemID"], "t": clean(i.get("ItemTypeDesc")), "n": clean(i.get("Name"))} for i in talk],
            "laid": len({i["ItemID"] for i in laid}),
            "_v": [v["Id"] for v in vs]})
    res = results(votes)
    by = {v["Id"]: v for v in votes}
    for d in days.values():
        for p in d["pl"]:
            p["votes"] = [{"at": local(v["VoteDateTime"])[11:], "d": local(v["VoteDateTime"])[:10], "i": v.get("ItemID"),
                           "n": clean(v.get("VoteTitle")), "s": clean(v.get("VoteSubject")) or clean(v.get("ForOptionDesc")),
                           "r": res.get(str(v["Id"]))}
                          for v in sorted((by[i] for i in p.pop("_v")), key=lambda v: v["VoteDateTime"])]
    # announced on the website, not in the open data yet
    for k in range(0, AHEAD + 1):
        d = (today + timedelta(days=k)).isoformat()
        try:
            for start in calendar(d):
                if not any(p["start"][:10] == start[:10] and abs(int(p["start"][11:13]) - int(start[11:13])) <= 2 for p in day(d)["pl"]):
                    day(d)["pl"].append({"id": None, "start": start, "end": None, "items": [], "laid": 0, "votes": []})
        except Exception as e:  # noqa: BLE001
            print("calendar", d, e)
            break

    # ---- the committees
    cs = odata_all("KNS_CommitteeSession", span, "Id,CommitteeID,TypeDesc,StatusDesc,Location,StartDate,FinishDate,Note", workers=2)
    items = {}
    if cs:
        lo, hi = min(c["Id"] for c in cs), max(c["Id"] for c in cs)
        for i in odata_all("KNS_CmtSessionItem", f"CommitteeSessionID ge {lo} and CommitteeSessionID le {hi}",
                           "Id,CommitteeSessionID,Ordinal,Name", workers=2):
            items.setdefault(i["CommitteeSessionID"], []).append(i)
    names = {c["Id"]: clean(c["Name"]) for c in odata_all("KNS_Committee", f"KnessetNum eq {max([s['KnessetNum'] for s in ses] or [26])}", "Id,Name", workers=2)}
    code = codes()
    for c in sorted(cs, key=lambda c: (c["StartDate"], c["Id"])):
        start = local(c["StartDate"])
        x = {"id": c["Id"], "c": c["CommitteeID"], "cn": names.get(c["CommitteeID"], "ועדה"), "start": start, "end": local(c.get("FinishDate")),
             "type": c.get("TypeDesc"), "room": clean(c.get("Location")), "url": session_url(code, c["CommitteeID"], c["Id"]),
             "topics": [clean(i["Name"]) for i in sorted(items.get(c["Id"], []), key=lambda i: i.get("Ordinal") or 0) if clean(i["Name"])]}
        if clean(c.get("StatusDesc")) not in ("", "פעילה"):
            x["off"] = clean(c["StatusDesc"])
        if clean(c.get("Note")):
            x["note"] = clean(c["Note"])
        day(start[:10])["cm"].append(x)
    return {d: v for d, v in sorted(days.items()) if v["pl"] or v["cm"]}


def main():
    now = datetime.now(TZ)
    days = build(now.date())
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if old.get("days") == days:
        print("agenda: no change")
        return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"at": now.strftime("%Y-%m-%dT%H:%M"), "days": days}, f, ensure_ascii=False, separators=(",", ":"))
    print("agenda:", len(days), "days,", sum(len(d["pl"]) for d in days.values()), "plenum sittings,",
          sum(len(d["cm"]) for d in days.values()), "committee sessions")


if __name__ == "__main__":
    main()

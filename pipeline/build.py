"""Combine activity, committee attendance, building presence and contact details into
site/data.json: per-member metrics, member scores, minister scores and party scores.

Run:  python pipeline/build.py
"""
import glob
import re
import json
import math
import os
import statistics as st
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from issues import issue_of, ISSUES
from session_url import codes, session_url
from social import update as social_update
from topics import classify, classify_sub, short_name, LABEL as TOPIC_LABEL, ORDER as TOPIC_ORDER, SUB_LABEL, SUB_PARENT

ROOT = os.path.join(os.path.dirname(__file__), "..")
C = os.path.join(ROOT, "data", "cache")
OUT = os.path.join(ROOT, "site", "data.json")

MONTH = 30.44
MIN_DAYS = 180        # a Knesset gets full scores once it is half a year old
MEMBER_DAYS = 90      # a member needs three months of service to be scored
INTERIM_DAYS = 21
TZ = ZoneInfo("Asia/Jerusalem")
PRES_DAYS = 15        # hours in the building are scored from three weeks (15 working days) of measured days
PRES_GAP = 40         # minutes: two of our samples further apart say nothing about the time between
PRES_COVER = 12       # hours of the day (07:00 to midnight) our samples must cover for the day to count
PRES_CAP = 16         # hours: the most one day of the fixed history counts for
SHRINK_M = 3          # per-month rates are pulled toward the bloc's median by three months of typical work
EXEC = {39, 57, 45, 40, 59, 285079, 285080}
MIN_TRACK = {39, 57, 45}
SPEAKER = {122, 123}

# The score is built from pillars, each the weighted mean of its parts. Every part is a percentile
# among MKs of the same bloc in the same Knesset (see data/blocs.json): the coalition passes the
# laws, chairs the committees and is whipped to every vote, the opposition asks the queries, so
# ranking everyone together rewards being in the coalition rather than working. Comparing within
# the bloc makes the two blocs' averages equal by construction.
# A part with no data for most members drops out and the rest of its pillar is re-weighted; a
# pillar left with less than 40% of its weight drops out the same way.
MK_P = {
    "attend":    {"w": 30, "parts": {"vote": 45, "cmtRate": 35, "presence": 20}},
    # chairing a committee is handed out in coalition deals, so it is not scored: it is shown as a
    # role, and a chair's extra work already shows in the sessions they attend. One thing about it does
    # count: a chair who sends people out far more often than the other chairs loses points here (heavy_hand)
    "committee": {"w": 20, "parts": {"cmtCount": 100}},
    "legis":     {"w": 25, "parts": {"bills": 50, "advanced": 50}},
    "oversight": {"w": 25, "parts": {"queries": 70, "motions": 30}},
}
# Ministers cannot file queries or private bills, so they have their own track: accountability to
# the Knesset, i.e. how their ministry answers MKs' queries, and whether they turn up. Voting weighs
# less than for MKs, since coalition ministers are whipped to vote. The track does not measure the
# ministry's policy results (see Shakuf's Minister Meter for that); the site says so and links it.
MIN_P = {
    "answer": {"w": 70, "parts": {"answer": 60, "speed": 40}},
    "attend": {"w": 30, "parts": {"vote": 60, "presence": 40}},
}

FAC_NORM = {
    "הליכוד בהנהגת בנימין נתניהו לראשות הממשלה": "הליכוד",
    'התאחדות הספרדים שומרי תורה תנועתו של מרן הרב עובדיה יוסף זצ"ל': 'ש"ס',
    "הציונות הדתית בראשות בצלאל סמוטריץ'": "הציונות הדתית",
    "עוצמה יהודית בראשות איתמר בן גביר": "עוצמה יהודית",
    "נעם - בראשות אבי מעוז": "נעם",
    'הרשימה הערבית המאוחדת - רע"ם': 'רע"ם',
    'הרשימה הערבית המאוחדת - רע"מ': 'רע"ם',
    "ישראל ביתנו בראשות אביגדור ליברמן": "ישראל ביתנו",
    "כחול לבן - המחנה הממלכתי": "כחול לבן",
    "ביחד בראשות נפתלי בנט": "ביחד",
    'חה"כ עידן רול': "עידן רול (יחיד)",
}


HAND_PER = 10         # points off the committee pillar for each standard deviation above the mean
HAND_MAX = 30         # and no more than this


def heavy_hand(z):
    """Points off for a chair whose removals per session are more than one standard deviation above the mean of
    the chairs. Fewer than the mean is no merit, only a calmer room, so it adds nothing"""
    return min(HAND_MAX, round(HAND_PER * z, 1)) if z > 1 else 0


def fac_norm(n):
    n = (n or "").strip()
    return FAC_NORM.get(n, n)


def d(s):
    if isinstance(s, date):
        return s
    return date(2000 + int(s[:2]), int(s[2:4]), int(s[4:6]))


def iso(s):
    return d(s).isoformat() if s else None


def union_days(ivs):
    ivs = sorted((d(a), d(b)) for a, b in ivs if a and b)
    tot, cur = 0, None
    for a, b in ivs:
        if cur and a <= cur[1]:
            cur = (cur[0], max(cur[1], b))
        else:
            if cur:
                tot += (cur[1] - cur[0]).days
            cur = (a, b)
    if cur:
        tot += (cur[1] - cur[0]).days
    return tot


def overlap_days(A, B):
    return union_days([(max(a, c), min(b, e)) for a, b in A for c, e in B if max(a, c) < min(b, e)])


def pct_rank(vals, higher_better=True):
    idx = [i for i, v in enumerate(vals) if v is not None]
    xs = sorted(vals[i] for i in idx)
    n = len(xs)
    out = [None] * len(vals)
    for i in idx:
        v = vals[i]
        below = sum(1 for x in xs if x < v)
        eq = sum(1 for x in xs if x == v)
        p = (below + (eq - 1) / 2) / (n - 1) * 100 if n > 1 else 50
        out[i] = p if higher_better else 100 - p
    return out


def load(name, default=None):
    p = os.path.join(C, name)
    return json.load(open(p)) if os.path.exists(p) else default


def load_data(name, default=None):
    p = os.path.join(ROOT, "data", name)
    return json.load(open(p)) if os.path.exists(p) else default


def side_overrides(OV):
    """Coalition-side overrides by person and by faction (data/overrides.json)."""
    out = {"pid": {}, "fac": {}}
    for o in OV.get("coalition", []):
        for pid in o.get("pids", []):
            out["pid"][pid] = o
        for f in o.get("factions", []):
            out["fac"][f] = o
    return out


def presence_days():
    """Minutes in the Knesset building per working day and PersonID.

    The Knesset publishes live who is inside and keeps no history; .github/workflows/presence.yml
    samples it every 15 minutes, 07:00 to midnight, Sunday to Thursday. A day counts only if the
    samples cover most of it: a few samples say who was in then, not how long anyone stayed. Other
    days are left out altogether, so nobody is counted as absent because we did not look.

    The days before our sampling worked (11 November to 24 December 2026) are a fixed history in
    data/presence/days, taken once from Zman Knesset and credited on the site. Nothing is fetched from
    there any more. In those days someone who is not listed was not measured, which is not "absent".
    -> ({day: {pid: minutes}}, {the days of that history})"""
    global LAST_SAMPLE
    old = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "presence", "days", "*.jsonl"))):
        for line in open(f):
            r = json.loads(line)
            if date.fromisoformat(r["d"]).isoweekday() in (7, 1, 2, 3, 4):
                # a stay whose exit nobody reported (some last over 40 hours) counts as one long day
                old[r["d"]] = {int(p): min(m, PRES_CAP * 60) for p, m in r["m"].items()}
    samples = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "presence", "*.jsonl"))):
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                samples.append((datetime.fromisoformat(r["t"]), set(r["p"])))
    samples.sort(key=lambda x: x[0])
    LAST_SAMPLE = {"t": samples[-1][0].isoformat(), "present": sorted(samples[-1][1])} if samples else None
    mins, seen = {}, {}
    for (t, ps), (t2, _) in zip(samples, samples[1:]):
        day, gap = t.astimezone(TZ).date(), (t2 - t).total_seconds() / 60
        if gap <= PRES_GAP and day.isoweekday() in (7, 1, 2, 3, 4):
            day = day.isoformat()
            seen[day] = seen.get(day, 0) + gap
            for p in ps:
                mins.setdefault(day, {})[p] = mins.get(day, {}).get(p, 0) + gap
    now = datetime.now(TZ).date().isoformat()   # today is still going on
    own = {day: {p: round(m) for p, m in mins.get(day, {}).items()}
           for day, covered in seen.items() if covered >= PRES_COVER * 60 and day < now}
    return dict(sorted({**old, **own}.items())), set(old) - set(own)


def recorded_days(att, sess, today):
    """The days on which the Knesset's own records show a member there: they voted in the plenum (votes
    on bills) or are in the attendance list of a committee protocol. Unlike the hours, this goes back
    to the first day of the 25th Knesset. -> ({pid: {day}}, {pid: {vote day}}, [vote days])"""
    V = load("votes.json", {"votes": {}, "res": {}})
    days, vdays, all_v = {}, {}, set()
    for vid, r in V["res"].items():
        d = (V["votes"].get(vid) or [0, None])[1]
        if not d or not any(r.values()):
            continue
        all_v.add(d)
        for p in r["f"] + r["a"] + r["n"]:
            days.setdefault(p, set()).add(d)
            vdays.setdefault(p, set()).add(d)
    for sid, ps in att.items():
        if sid in sess and sess[sid][1]:
            for p in ps:
                days.setdefault(p, set()).add(sess[sid][1])
    return days, vdays, sorted(all_v)


LAST_SAMPLE = None


# where a private bill got to: 4 law, 3 passed first reading, 2 passed the preliminary reading, 1 filed
B_LAW = {118}
B_FIRST = {113, 178, 179, 114, 130, 131, 115, 117, 118}
B_PRELIM = {106, 142, 101, 108, 109, 167, 111, 141} | B_FIRST


# governments by the day they were sworn in; a Knesset can see more than one (the outgoing one
# serves until the new one is sworn in)
GOVS = [("2020-05-17", 35), ("2021-06-13", 36), ("2022-12-29", 37), ("2026-12-10", 38)]
GOV_NO = {"25": 37}  # the government that served through each past Knesset
PM_POS, DPM_POS = {45}, {31, 50, 65, 51, 73}
MIN_POS_ALL, DEP_POS = {39, 57}, {40, 59, 285079, 285080}
DPM_T = {31: "המשנה לראש הממשלה", 50: "סגן ראש הממשלה", 65: "סגנית ראש הממשלה", 51: 'מ"מ ראש הממשלה', 73: "ראש הממשלה החילופי"}


def min_title(org, fem, deputy=False, second=False):
    """'משרד הביטחון' -> 'שר הביטחון'; 'המשרד לשירותי דת' -> 'השר לשירותי דת'; a second minister in a
    ministry -> 'שר במשרד הביטחון'; a deputy -> 'סגן שר החוץ'."""
    o = (org or "").strip()
    if o in ("בלי תיק", ""):
        return f"{'סגנית שר' if deputy and fem else 'סגן שר' if deputy else 'שרה' if fem else 'שר'} בלי תיק"
    if o == "משרד ראש הממשלה":
        return f"{'סגנית שר' if deputy and fem else 'סגן שר' if deputy else 'שרה' if fem else 'שר'} במשרד ראש הממשלה"
    if second:
        return f"{'שרה' if fem else 'שר'} ב{o}"
    if o.startswith("המשרד ל"):
        t = f"{'השרה' if fem and not deputy else 'השר'} {o[len('המשרד '):]}"
    else:
        o = o[5:] if o.startswith("משרד ") else o
        t = f"{'שרת' if fem and not deputy else 'שר'} {o}" if o.startswith("ה") else f"{'השרה' if fem and not deputy else 'השר'} ל{o}"
    return f"{'סגנית' if fem else 'סגן'} {t}" if deputy else t


def gov_no(day):
    return max((n for d0, n in GOVS if d0 <= day), default=None)


def gov_at(xs, t, end):
    """The government on day t, from the members' roles: who held which post, PM first."""
    live = lambda r: r["s"] <= t < r["e"]
    hold = {}
    for p, x in xs:
        rs = sorted([r for r in x["roles"] if live(r) and r["pos"] in MIN_POS_ALL], key=lambda r: r["s"])
        for r in rs:
            hold.setdefault(r["org"], []).append((r is not rs[0], r["s"], p["id"]))
    # when two ministers share a ministry, the one whose main post it is is "the" minister
    primary = {org: min(v)[2] for org, v in hold.items()}
    mem = []
    for p, x in xs:
        rs = [r for r in x["roles"] if live(r)]
        pm = [r for r in rs if r["pos"] in PM_POS]
        mins = [r for r in rs if r["pos"] in MIN_POS_ALL]
        deps = [r for r in rs if r["pos"] in DEP_POS]
        dpm = [r for r in rs if r["pos"] in DPM_POS]
        if not (pm or mins or deps):
            continue
        fem = p.get("female")
        titles = (["ראש הממשלה"] if pm else []) + [DPM_T[r["pos"]] for r in dpm]
        titles += [min_title(r["org"], fem, second=primary.get(r["org"]) != p["id"])
                   for r in mins if not (pm and r["org"] == "משרד ראש הממשלה")]
        if not (pm or mins):
            titles += [min_title(r["org"], fem, True) for r in deps]
        fac = next((f["name"] for f in x["factions"] if (f["s"] or "") <= t < (f["e"] or "9999")), None)
        mem.append({"pid": p["id"], "name": p["name"], "titles": titles, "roles": ", ".join(titles),
                    "faction": fac or (x["factions"][-1]["name"] if x["factions"] else x["faction"]),
                    "isMk": fac is not None, "since": min(r["s"] for r in (pm or mins or deps)),
                    "pm": bool(pm), "dep": not (pm or mins), "dpm": bool(dpm)})
    mem.sort(key=lambda g: (not g["pm"], not g["dpm"], g["dep"], g["since"], g["name"]))
    return mem


def past_governments(people, kn_now, labels):
    """Every version of the government during each past Knesset, from the members' roles, so the
    archive can show the cabinet of any time: a new government whenever a new one was sworn in,
    and a new version whenever a party's ministers entered or left it. Ministers who were never
    MKs in that Knesset are not in its member records and so are missing."""
    out = {}
    for kn in sorted({k for p in people for k in p["k"]}):
        if kn == kn_now:
            continue
        xs = [(p, p["k"][kn]) for p in people if kn in p["k"]]
        start, end = min(x["mkFrom"] for _, x in xs), max(x["mkTo"] for _, x in xs)
        last = (date.fromisoformat(end) - timedelta(days=1)).isoformat()

        def facs(t):
            return {g["faction"] for g in gov_at(xs, t, end) if not g["dep"]}

        days = sorted({d_ for _, x in xs for r in x["roles"] if r["pos"] in EXEC for d_ in (r["s"], r["e"])
                       if start <= d_ < end} | {start})
        phases = []
        for t in days:
            no = gov_no(t)
            prev = phases[-1] if phases else None
            before = facs((date.fromisoformat(t) - timedelta(days=1)).isoformat()) if prev else set()
            now = facs(t)
            joined, left = now - before, before - now
            new_gov = not prev or no != prev["gov"]
            if not (new_gov or joined or left):
                continue
            # changes a few days apart (a minister sworn in the week after, a swap) are one step
            if prev and not new_gov and (date.fromisoformat(t) - date.fromisoformat(prev["date"])).days <= 10:
                prev["joined"] = sorted((set(prev["joined"]) | joined) - left)
                prev["left"] = sorted((set(prev["left"]) | left) - joined)
                prev["date"] = t
                continue
            phases.append({"gov": no, "date": t, "joined": sorted(joined), "left": sorted(left), "new": new_gov})
        for i, ph in enumerate(phases):
            nxt = phases[i + 1]["date"] if i + 1 < len(phases) else end
            ph["to"] = nxt
            ph["members"] = gov_at(xs, ph["date"], end) if i + 1 < len(phases) else gov_at(xs, last, end)
            g0 = min(d0 for d0, n in GOVS if n == ph["gov"])
            if labels.get(ph["date"]):
                ph["label"] = labels[ph["date"]]
            elif ph["new"]:
                ph["label"] = f"הממשלה ה-{ph['gov']} יוצאת, עד השבעת הממשלה החדשה" if g0 < start else f"השבעת הממשלה ה-{ph['gov']}"
            else:
                bits = [f"שרי {f} נכנסו לממשלה" for f in ph["joined"]] + [f"שרי {f} יצאו מהממשלה" for f in ph["left"]]
                ph["label"] = " · ".join(bits)
            ph["since"] = g0
            del ph["new"]
        # drop steps with no ministers on record (an outgoing government with no minister in this Knesset)
        phases = [ph for ph in phases if any(not g["dep"] for g in ph["members"])]
        fin = phases[-1]
        out[kn] = {"gov": fin["gov"], "since": fin["since"], "end": end, "members": fin["members"], "phases": phases}
    return out


def past_committees(A, kn_now, sess, by_cmt, attended_by):
    """Committees of each past Knesset: who served on them, who chaired them, how many sessions
    they held, and how many of them each member attended."""
    out = {}
    for kn in sorted({k for p in A["people"] for k in p["k"]}):
        if kn == kn_now:
            continue
        cm = {}
        for p in A["people"]:
            k = p["k"].get(kn)
            if not k:
                continue
            for cid, s0, e0 in k["cm"]:
                c = cm.setdefault(cid, {"id": cid, "name": A["cm"].get(str(cid), str(cid)), "members": [], "chair": []})
                if p["id"] not in c["members"]:
                    c["members"].append(p["id"])
        for p in A["people"]:
            k = p["k"].get(kn)
            for r in (k or {}).get("ro", []):
                if r[0] == 41 and len(r) > 4 and r[4] in cm:   # by id: committees change their names
                    c = cm[r[4]]
                    if p["id"] not in c["chair"]:
                        c["chair"].append(p["id"])
        for c in cm.values():
            sids = {sid for _, sid in by_cmt.get(c["id"], []) if str(sess[sid][2]) == kn}
            c["sessions"] = len(sids)
            c["att"] = {str(pid): len(sids & attended_by.get(pid, set())) for pid in c["members"]}
        out[kn] = sorted([c for c in cm.values() if c["members"]], key=lambda c: (-c["sessions"], -len(c["members"])))
    return out


def bill_topics(A):
    """The topic of every bill since the 25th Knesset (see topics.py), and the plenum's main votes on
    them, from data/cache/votes.json (fetch_votes.py). Without that file, private bills are still
    sorted by name, from bills.json."""
    V = load("votes.json", None)
    B = load("bills.json", None)
    topic, kn_of, subt = {}, {}, {}
    if V:
        for bid, kn, name, sub, cid, sid in V["bills"]:
            topic[bid] = classify(name, A["cm"].get(str(cid)) if cid else None)
            subt[bid] = classify_sub(name, topic[bid])
            kn_of[bid] = kn
    if B:
        for bid, b in B["bills"].items():
            if int(bid) not in topic:
                topic[int(bid)] = classify(b[1])
                subt[int(bid)] = classify_sub(b[1], topic[int(bid)])
                kn_of[int(bid)] = b[0]
    return topic, kn_of, V, subt


def person_topics(pid, kn, topic, kn_of, V, B_people, subt=None):
    """What a member pushes and opposes, by topic, in one Knesset: bills they initiated (first or
    co-initiator; joining later is a signature, not work), and how they voted in the plenum's main
    votes on bills of each topic (preliminary, first and final reading)."""
    ini, vote, sini, svote = {}, {}, {}, {}
    subt = subt or {}
    for bid, role in B_people.get(str(pid), []):
        if role in (1, 2) and kn_of.get(bid) == int(kn):
            t = topic.get(bid, "other")
            ini[t] = ini.get(t, 0) + 1
            if subt.get(bid):
                sini[subt[bid]] = sini.get(subt[bid], 0) + 1
    if V:
        for vid, (bid, day, st) in V["votes"].items():
            if kn_of.get(bid) != int(kn):
                continue
            r = V["res"].get(vid)
            if not r:
                continue
            k = 0 if pid in r["f"] else 1 if pid in r["a"] else None
            if k is None:
                continue
            t = topic.get(bid, "other")
            vote.setdefault(t, [0, 0])[k] += 1
            if subt.get(bid):
                svote.setdefault(subt[bid], [0, 0])[k] += 1
    out = {"i": ini, "v": vote}
    if sini:
        out["si"] = sini
    if svote:
        out["sv"] = svote
    return out


def faction_at(people):
    """pid -> [(from, to, faction)], to tell a member's faction on the day of a vote."""
    out = {}
    for p in people:
        for x in p["k"].values():
            for f in x.get("factions", []):
                out.setdefault(p["id"], []).append((f.get("s") or "", f.get("e") or "9999", f["name"]))
    return out


def write_votes(people, topic, subt, kn_of, V):
    """The plenum votes behind the topics, for the profile to show which bills a member voted for
    and against: site/v/k<kn>.json lists each Knesset's votes and bills once, and site/v/<id>.json
    each member's votes in them (only vote ids). The profile loads them when a topic is opened."""
    out_dir = os.path.join(os.path.dirname(OUT), "v")
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        os.remove(os.path.join(out_dir, f))
    if not V:
        return
    names = {bid: name for bid, kn, name, *_ in V["bills"]}
    by_k = {}
    for vid, (bid, day, st) in V["votes"].items():
        kn = kn_of.get(bid)
        if kn is None or vid not in V["res"]:
            continue
        K = by_k.setdefault(str(kn), {"v": {}, "b": {}})
        K["v"][vid] = [bid, day, st]
        K["b"][str(bid)] = [short_name(names.get(bid, "")), topic.get(bid, "other"), subt.get(bid)]
        iss = issue_of(names.get(bid, ""))
        if iss:
            K.setdefault("i", {})[str(bid)] = list(iss)
    for kn, K in by_k.items():
        json.dump(K, open(os.path.join(out_dir, f"k{kn}.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    # a vote against one's own faction: the faction (on the day) voted at least two to one the
    # other way, with at least three of its members voting
    FA = faction_at(people)

    def fac(pid, day):
        for a, b, name in FA.get(pid, []):
            if a <= day <= b:
                return name
        return None
    by_issue = {i: True for i, *_ in ISSUES}
    stance = {}  # pid -> kn -> issue -> [toward plus, toward minus, against own faction]
    mine = {}
    for vid, r in V["res"].items():
        bid, day, st = V["votes"].get(vid, [None, None, None])
        kn = kn_of.get(bid)
        if kn is None:
            continue
        side = {pid: k for k, sd in ((0, "f"), (1, "a")) for pid in r[sd]}
        tally = {}
        for pid, k in side.items():
            f = fac(pid, day)
            if f:
                tally.setdefault(f, [0, 0])[k] += 1
        iss = issue_of(names.get(bid, ""))
        for pid, k in side.items():
            rec = mine.setdefault(pid, {}).setdefault(str(kn), [[], [], []])
            rec[k].append(int(vid))
            f = fac(pid, day)
            t = tally.get(f)
            against = bool(t and t[0] + t[1] >= 3 and t[1 - k] >= 2 * t[k])
            if against:
                rec[2].append(int(vid))
            if iss and iss[0] in by_issue:
                plus = (k == 0) == (iss[1] > 0)
                z = stance.setdefault(pid, {}).setdefault(str(kn), {}).setdefault(iss[0], [0, 0, 0])
                z[0 if plus else 1] += 1
                z[2] += against
    for p in people:
        for kn, x in p["k"].items():
            t = x.get("topics")
            if not t:
                continue
            t.pop("v", None)
            t.pop("sv", None)
            if stance.get(p["id"], {}).get(kn):
                t["is"] = stance[p["id"]][kn]
    for p in people:
        if p["id"] in mine:
            json.dump(mine[p["id"]], open(os.path.join(out_dir, f"{p['id']}.json"), "w"), separators=(",", ":"))
            p["votesFile"] = True


def write_bills(people, topic=None):
    """One small file per person, site/b/<id>.json, with every private bill they filed, co-signed or
    joined, by Knesset. The profile page loads it only when it opens."""
    B = load("bills.json", None)
    if not B:
        return
    out_dir = os.path.join(os.path.dirname(OUT), "b")
    os.makedirs(out_dir, exist_ok=True)
    st_name = {int(k): v for k, v in B["status"].items()}
    for p in people:
        rows = B["people"].get(str(p["id"]), [])
        by_k = {}
        for bid, role in rows:
            b = B["bills"].get(str(bid))
            if not b:
                continue
            kn, name, sid, num, pub, n_init = b
            stage = 4 if sid in B_LAW else 3 if sid in B_FIRST else 2 if sid in B_PRELIM else 1
            by_k.setdefault(str(kn), []).append([bid, name, role, stage, st_name.get(sid, ""), pub, n_init, num,
                                                 (topic or {}).get(int(bid), "other")])
        for v in by_k.values():
            v.sort(key=lambda r: (-r[3], r[2], -(r[7] or 0)))
        path = os.path.join(out_dir, f"{p['id']}.json")
        if by_k:
            json.dump(by_k, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
            p["billsFile"] = True
        elif os.path.exists(path):
            os.remove(path)


def main():
    A = load("activity.json")
    ATT = load("attendance.json", {"sessions": {}, "att": {}})
    LOB = load("lobby.json", {"mks": [], "government": []})
    TXT = A["txt"]
    # "today" is the day the activity data was fetched, not the day the build runs: open terms end
    # on the fetch date, so a later build date would drop every current MK. Older caches have no
    # "generated" field, so fall back to the latest term end in the data.
    today = A.get("generated") or max((iso(iv[1]) for p in A["people"] for x in p["k"].values()
                                       for iv in x.get("iv", []) if iv[1]), default=date.today().isoformat())

    # committee attendance index
    sess = {int(k): v for k, v in ATT["sessions"].items()}
    att = {int(k): set(v) for k, v in ATT["att"].items()}
    by_cmt = {}
    for sid in att:
        if sid in sess:
            cid, sd, k = sess[sid]
            by_cmt.setdefault(cid, []).append((sd, sid))
    attended_by = {}
    for sid, ps in att.items():
        for p in ps:
            attended_by.setdefault(p, set()).add(sid)

    # office (public-contact) budget spending: detailed Excel reports, plus budget figures from the lobby API
    XL = load("expenses_xlsx.json", {"reports": []})["reports"]
    EXP = load("expenses.json", {"expenses": [], "years": []})
    budget = {(e["pid"], str(e["year"])): e.get("budget") for e in EXP["expenses"] if e.get("pid")}
    reps = [r for r in XL if r.get("pid")] or [
        {"pid": e["pid"], "period": str(e["year"]), "total": e["total"], "n": None,
         "items": sorted(e["items"], key=lambda i: -i[1]), "suppliers": [], "largest": []}
        for e in EXP["expenses"] if e.get("pid")]
    pkey = lambda per: (per[:4], 1 if "יוני" in per else 2)  # a half-year sorts before nothing, after previous year
    exp_years = sorted({r["period"] for r in reps}, key=pkey)
    exp_by, exp_rank = {}, {}
    for per in exp_years:
        rs = sorted([r for r in reps if r["period"] == per], key=lambda r: -r["total"])
        for i, r in enumerate(rs, 1):
            exp_rank[(r["pid"], per)] = (i, len(rs))
    for r in reps:
        e = {k: r[k] for k in ("period", "total", "n", "items", "suppliers", "largest")}
        e["year"] = r["period"]
        e["budget"] = budget.get((r["pid"], r["period"]))
        exp_by.setdefault(r["pid"], []).append(e)
    PRES, PRES_OLD = presence_days()
    REC, RECV, VDAYS = recorded_days(att, sess, today)
    lob = {m["pid"]: m for m in LOB["mks"] if m.get("pid")}
    SOC = social_update(LOB["mks"])
    gov_now = {g["pid"]: g for g in LOB.get("government", []) if g.get("pid")}

    BL = load_data("blocs.json", {})
    OV = load_data("overrides.json", {})
    kn_now = str(max(int(k) for p in A["people"] for k in p["k"]))
    # a new Knesset gets an interim score from its fourth week, computed the same way and marked
    # as such, until enough of its members have served the full half year
    now_start = min((iso(iv[0]) for p in A["people"] for kk, x in p["k"].items() if kk == kn_now
                     for iv in x.get("iv", []) if iv[0]), default=today)
    interim_now = (date.fromisoformat(today) - date.fromisoformat(now_start)).days < MIN_DAYS + 30
    side_ov = side_overrides(OV)

    def side_now(pid, faction):
        """Coalition side today: the Knesset website, unless overrides.json says otherwise."""
        o = side_ov["pid"].get(pid) or side_ov["fac"].get(faction)
        if o:
            return o["coalition"]
        if pid in gov_now:  # in the government today, a member of the Knesset or not
            return True
        return lob.get(pid, {}).get("coalition")

    def bloc_of(kn, pid, x):
        """(bloc, bloc as a regular MK): the side on most days of the term. A day in the government (as a
        minister or deputy, MK or not) is a coalition day; otherwise the faction decides. The second value
        counts only days as a regular MK, and is the group the MK score is ranked in."""
        if kn == kn_now or kn not in BL:
            sn = side_now(pid, x["faction"])
            b = "co" if sn is True else "op"
            if kn == kn_now and sn in ("outside", "neutral"):
                x["side"] = "mid"  # between the blocs: shown so, and ranked with the opposition group
            return b, b
        # the weeks between the election and the swearing-in of the government belong to no bloc: a
        # minister of the outgoing government in those weeks (still in office by law) is not coalition
        formed = min((w[0] for ws in BL[kn].values() if isinstance(ws, list) for w in ws), default="")
        f0 = date.fromisoformat(formed) if formed else date.min
        def days(a, b):
            a, b = max(date.fromisoformat(a), f0), date.fromisoformat(b or today)
            return {a.toordinal() + i for i in range(max(0, (b - a).days))}
        gov = set()
        for r in x["roles"]:
            if r["pos"] in EXEC and r["s"]:
                gov |= days(r["s"], r["e"])
        fac_co, fac_all = set(), set()
        for f in x["factions"]:
            d_ = days(f["s"] or x["mkFrom"], f["e"])
            fac_all |= d_
            for ws, we in BL[kn].get(f["name"], []):
                fac_co |= d_ & days(ws, we)
        allx = fac_all | gov
        b = "co" if allx and len(gov | fac_co) * 2 > len(allx) else "op"
        reg = fac_all - gov
        mb = "co" if reg and len(fac_co - gov) * 2 > len(reg) else ("op" if reg else b)
        return b, mb

    def bloc_end(kn, x):
        """The bloc on the member's last day in that Knesset (the archive plenum shows the Knesset as it ended)."""
        if kn == kn_now or kn not in BL or not x["factions"]:
            return None
        last = x["factions"][-1]
        day = min(last["e"] or today, x["mkTo"] or today)
        if any(r["e"] >= day and r["pos"] in MIN_TRACK for r in x["roles"]):
            return "co"
        return "co" if any(ws < day <= (we or today) for ws, we in BL[kn].get(last["name"], [])) else "op"

    topic, kn_of, VOT, SUBT = bill_topics(A)
    BP = (load("bills.json", None) or {}).get("people", {})
    people = []
    for p in A["people"]:
        L = lob.get(p["id"], {})
        rec = {"id": p["id"], "name": p["n"], "female": p["g"] == 250, "k": {},
               "contact": {k: L.get(k) or (p.get("email") if k == "email" else None)
                           for k in ("email", "phone")},
               "social": SOC.get(p["id"], {}),
               "siteId": L.get("siteId")}
        if p["id"] in exp_by:
            rec["expenses"] = sorted([dict(e, rank=exp_rank.get((p["id"], e["year"]), (None, None))[0],
                                           of=exp_rank.get((p["id"], e["year"]), (None, None))[1])
                                      for e in exp_by[p["id"]]], key=lambda e: pkey(e["period"]), reverse=True)
        if p["id"] in gov_now:
            rec["govNow"] = {"roles": gov_now[p["id"]]["roles"], "phone": gov_now[p["id"]]["phone"]}
        for kn, k in p["k"].items():
            iv = k["iv"]
            mkd = [(d(a), d(b)) for a, b in iv]
            mk_days = union_days(iv)
            exec_iv = [(r[2], r[3]) for r in k["ro"] if r[0] in EXEC]
            regular = mk_days - overlap_days(mkd, [(d(a), d(b)) for a, b in exec_iv])
            min_days = union_days([(r[2], r[3]) for r in k["ro"] if r[0] in MIN_TRACK])
            chair_days = union_days([(r[2], r[3]) for r in k["ro"] if r[0] == 41])
            speaker_days = union_days([(r[2], r[3]) for r in k["ro"] if r[0] in SPEAKER])
            cm_days = sum((d(e) - d(s)).days for _, s, e in k["cm"] if s and e)
            # committee attendance
            mine = attended_by.get(p["id"], set())
            k_sids = {sid for sid in mine if sess.get(sid, [0, 0, 0])[2] == int(kn)}
            expected, att_member = 0, 0
            for cid, s, e in k["cm"]:
                s_, e_ = iso(s), iso(e) or today
                if not s_:
                    continue
                for sd, sid in by_cmt.get(cid, []):
                    if sd and s_ <= sd <= e_:
                        expected += 1
                        att_member += sid in mine
            facs = sorted(k["fac"], key=lambda f: f[1] or "")
            fac_list = []
            for f in facs:
                nm = fac_norm(TXT[f[0]] if f[0] is not None else "")
                if fac_list and fac_list[-1]["name"] == nm:
                    fac_list[-1]["e"] = iso(f[2])
                else:
                    fac_list.append({"name": nm, "s": iso(f[1]), "e": iso(f[2])})
            v = k.get("v") or {"all": 0, "pres": 0}
            b = k["b"]
            x = {
                "faction": fac_list[-1]["name"] if fac_list else "",
                "factions": fac_list,
                "mkFrom": iso(min(a for a, _ in iv)), "mkTo": iso(max(e for _, e in iv)),
                "mkDays": mk_days, "regDays": regular, "minDays": min_days,
                "roles": [{"pos": r[0], "org": TXT[r[1]] if r[1] is not None else None,
                           "s": iso(r[2]), "e": iso(r[3]), **({"cid": r[4]} if len(r) > 4 else {})} for r in k["ro"]],
                "committees": sorted({A["cm"].get(str(c), str(c)) for c, _, _ in k["cm"]}),
                "cmAvg": round(cm_days / mk_days, 2) if mk_days else 0,
                "chairDays": chair_days,
                "votesHeld": k["vh"], "votesIn": v["all"],
                "voteRate": round(v["all"] / k["vh"] * 100, 1) if k["vh"] else None,
                "cmt": {"attended": len(k_sids), "expected": expected, "attendedMember": att_member,
                        "rate": round(att_member / expected * 100, 1) if expected >= 20 else None},
                "bills": dict(zip(["init", "lead", "joined", "prelim", "first", "law"], b)),
                "laws": [[lid, A["laws"].get(str(lid), "")] for lid in k["lw"]],
                "queries": {"n": k["q"][0], "answered": k["q"][1], "urgent": k["q"][2]},
                "motions": {"n": k["a"][0], "discussed": k["a"][1]},
                "minister": ({"q": k["mn"][0], "ans": k["mn"][1], "medDays": k["mn"][2]} if k.get("mn") else None),
            }
            # hours in the building: the sitting Knesset only (nobody measured the earlier ones), over
            # the measured days on which this person was a member of the Knesset or of the government
            if kn == kn_now:
                served = [(iso(a), iso(b_) or today) for a, b_ in list(iv) + exec_iv if a]
                on = [ms.get(p["id"], 0) for day, ms in PRES.items() if day >= now_start
                      and (p["id"] in ms or day not in PRES_OLD) and any(a <= day <= b_ for a, b_ in served)]
                if on:
                    x["presence"] = {"hours": round(sum(on) / 60, 1), "days": sum(m > 0 for m in on), "of": len(on),
                                     "week": round(sum(on) / 60 / len(on) * 5, 1)}
            # days with a record of them being there, over the days they were a member: every Knesset
            mine_d = [d_ for d_ in REC.get(p["id"], ()) if any(iso(a) <= d_ <= (iso(b_) or today) for a, b_ in iv if a)]
            vd = [d_ for d_ in VDAYS if any(iso(a) <= d_ <= (iso(b_) or today) for a, b_ in iv if a)]
            if vd:
                x["rec"] = {"days": len(mine_d), "vd": sum(d_ in RECV.get(p["id"], ()) for d_ in vd), "of": len(vd)}
            interim = kn == kn_now and interim_now
            thr = INTERIM_DAYS if interim else MEMBER_DAYS
            if interim:
                x["interim"] = True
            # a member is measured on the track where they spent most of the term: someone who was a
            # minister for a few months of four years is scored as the MK they mostly were
            # in the Knesset that sits now, the main track is the role held today: a minister of the
            # outgoing government who is back on the benches is measured as the MK they are now, and a
            # newly sworn minister as a minister (the earlier period stays as the second track)
            mk_now = kn == kn_now and any(e is None or iso(e) >= today for _, e in iv)
            # a minister today, also one who left the Knesset under the "Norwegian law"
            min_now = kn == kn_now and any(r[0] in MIN_TRACK and (r[3] is None or iso(r[3]) >= today) for r in k["ro"])
            if speaker_days >= max(thr, regular - speaker_days):
                x["track"] = "speaker"
            elif mk_now and not min_now and min_days > 0:
                x["track"] = "mk" if regular >= thr else "short"
                x["minTo"] = max(iso(r[3]) for r in k["ro"] if r[0] in MIN_TRACK and r[3])
            elif min_now:
                x["track"] = "minister"
            elif min_days > 0 and (min_days >= regular or (interim and min_days > 0)) and min_days >= min(thr, MEMBER_DAYS):
                x["track"] = "minister"
            elif regular >= thr:
                x["track"] = "mk"
            elif min_days >= thr:
                x["track"] = "minister"
            else:
                x["track"] = "short"
            # the other track, scored too when it lasted long enough (a minister who was an MK before or
            # after, or an MK who was a minister for a while): each period is judged by its own measures
            if x["track"] in ("mk", "short") and min_days >= thr and x["minister"]:
                x["altTrack"] = "minister"
            elif x["track"] == "minister" and regular >= thr:
                x["altTrack"] = "mk"
            x["bloc"], mkb = bloc_of(kn, p["id"], x)
            if mkb != x["bloc"]:
                x["mkBloc"] = mkb  # the MK score is ranked among the bloc of their days as a regular MK
            be = bloc_end(kn, x)
            if be:
                x["blocEnd"] = be
            x["topics"] = person_topics(p["id"], kn, topic, kn_of, VOT, BP, SUBT)
            # each committee they sat on: when, as chair or member, and how many of its sessions in that
            # time they attended (from the protocols' attendance lists)
            cl = {}
            for cid, s0, e0 in k["cm"]:
                s_, e_ = iso(s0), iso(e0) or today
                c = cl.setdefault(cid, {"id": cid, "name": A["cm"].get(str(cid), str(cid)), "from": s_, "to": e_, "held": 0, "att": 0})
                c["from"] = min([z for z in (c["from"], s_) if z], default=None)
                c["to"] = max(c["to"] or "", e_)
                if not s_:
                    continue
                for sd, sid in by_cmt.get(cid, []):
                    if sd and s_ <= sd <= e_:
                        c["held"] += 1
                        c["att"] += sid in mine
            chair_of = {r[4] for r in k["ro"] if r[0] == 41 and len(r) > 4}
            for c in cl.values():
                if c["id"] in chair_of:
                    c["chair"] = True
            x["cmtList"] = sorted(cl.values(), key=lambda c: (not c.get("chair"), -c["att"], -c["held"], c["name"]))
            rec["k"][kn] = x
        people.append(rec)

    # ---------- scoring per Knesset ----------
    def months(days):
        return max(days, 1) / MONTH

    # counts over a stretch of service; turned into per-month rates and pulled toward the bloc median
    COUNT = {
        "cmtCount": lambda x: (x["cmt"]["attended"], x["regDays"]) if ATT["att"] else None,
        # bills as first initiator: co-signing other MKs' bills costs nothing and inflates counts
        "bills": lambda x: (x["bills"]["lead"], x["regDays"]),
        # a bill that advanced counts for every initiator: passing one takes building support
        "advanced": lambda x: (x["bills"]["prelim"] + x["bills"]["law"], x["regDays"]),
        "queries": lambda x: (x["queries"]["n"], x["regDays"]),
        "motions": lambda x: (x["motions"]["n"], x["regDays"]),
    }
    presence = lambda x: x["presence"]["week"] if x.get("presence") and x["presence"]["of"] >= PRES_DAYS else None
    LEVEL = {
        "vote": (lambda x: x["voteRate"], True),
        "cmtRate": (lambda x: x["cmt"]["rate"], True),
        "chair": (lambda x: x["chairDays"] / x["regDays"] if x["regDays"] else None, True),
        "presence": (presence, True),
    }

    def m_answer(x):
        m = x["minister"]
        return m["ans"] / m["q"] * 100 if m and m["q"] >= 5 else None

    def m_speed(x):
        m = x["minister"]
        return m["medDays"] if m and m["q"] >= 5 and m["medDays"] is not None else None

    MIN_LEVEL = {
        "answer": (m_answer, True),
        "speed": (m_speed, False),
        "vote": (lambda x: x["voteRate"] if x["votesHeld"] >= 100 else None, True),
        "presence": (presence, True),
    }

    def median(v):
        v = [z for z in v if z is not None]
        return st.median(v) if v else None

    medians, counts = {}, {}
    told = os.path.join(ROOT, "site", "d", "order.json")      # who sent people out, by order.py
    told = json.load(open(told, encoding="utf-8")) if os.path.exists(told) else {}
    for kn in sorted({kn for p in people for kn in p["k"]}):
        for track, P_ in (("mk", MK_P), ("minister", MIN_P)):
            src = [(p["id"], p["k"][kn]) for p in people if kn in p["k"] and track in (p["k"][kn]["track"], p["k"][kn].get("altTrack"))]
            led = {c[0]: c for c in ((told.get(kn) or {}).get("cm") or {}).get("l", [])} if track == "mk" else {}
            # the second track's results go to x["alt"], so the main record keeps the main track's
            group, pids = [], [i for i, _ in src]
            for _, x in src:
                if x["track"] == track:
                    group.append(x)
                else:
                    a = {k_: x[k_] for k_ in ("faction", "factions", "bloc", "cmt", "voteRate", "votesHeld", "minister",
                                              "presence", "regDays", "minDays", "chairDays", "bills", "queries", "motions") if k_ in x}
                    if track == "mk" and x.get("mkBloc"):
                        a["bloc"] = x["mkBloc"]
                    a["track"] = track
                    x["alt"] = a
                    group.append(a)
            if len(group) < 8:
                continue
            # percentiles within each bloc (ministers are all one bloc, the government); a bloc
            # too small to rank falls back to everyone
            blocs = [(x.get("mkBloc") or x.get("bloc", "co")) if track == "mk" else "all" for x in group]
            groups = {}
            for b in set(blocs):
                idx = [i for i, bb in enumerate(blocs) if bb == b]
                groups[b] = idx if len(idx) >= 8 else list(range(len(group)))
            names = [m for pl in P_.values() for m in pl["parts"]]
            raw = {}
            for m in names:
                if track == "mk" and m in COUNT:
                    cnt = [COUNT[m](x) for x in group]
                    rate = [c[0] / months(c[1]) if c else None for c in cnt]
                    adj = [None] * len(group)
                    for b, idx in groups.items():
                        med = median([rate[i] for i in idx]) or 0
                        for i in idx:
                            if blocs[i] == b and cnt[i]:
                                adj[i] = (cnt[i][0] + SHRINK_M * med) / (months(cnt[i][1]) + SHRINK_M)
                    raw[m] = (rate, adj, True)
                else:
                    f, hb = (LEVEL if track == "mk" else MIN_LEVEL)[m]
                    v = [f(x) for x in group]
                    raw[m] = (v, v, hb)
            pct = {m: [None] * len(group) for m in names}
            for b, idx in groups.items():
                for m in names:
                    pr = pct_rank([raw[m][1][i] for i in idx], raw[m][2])
                    for j, i in enumerate(idx):
                        if blocs[i] == b:
                            pct[m][i] = pr[j]
            live = {m for m in names if sum(v is not None for v in raw[m][1]) >= len(group) * 0.3}
            live_p = {pn: pl for pn, pl in P_.items()
                      if sum(w for m, w in pl["parts"].items() if m in live) >= 0.4 * sum(pl["parts"].values())}
            for i, x in enumerate(group):
                x["raw"] = {m: (round(raw[m][0][i], 3) if raw[m][0][i] is not None else None) for m in live}
                x["parts"] = {m: (round(pct[m][i], 1) if pct[m][i] is not None else None) for m in live}
                pil = {}
                for pn, pl in live_p.items():
                    ws = {m: w for m, w in pl["parts"].items() if m in live}
                    av = {m: w for m, w in ws.items() if pct[m][i] is not None}
                    if av and sum(av.values()) >= 0.5 * sum(ws.values()):
                        pil[pn] = sum(w * pct[m][i] for m, w in av.items()) / sum(av.values())
                if pids[i] in led and "committee" in pil:
                    _, n, o, r, z = led[pids[i]]
                    off = min(pil["committee"], heavy_hand(z))
                    pil["committee"] -= off
                    x["hand"] = {"n": n, "o": o, "r": r, "m": told[kn]["cm"]["mean"], "z": z, "off": round(off, 1)}
                x["pillars"] = {pn: round(v, 1) for pn, v in pil.items()}
                wall = sum(pl["w"] for pl in live_p.values())
                wav = sum(live_p[pn]["w"] for pn in pil)
                # a minister is measured first of all on answering the Knesset's questions (70% of the
                # score): without enough queries to the ministry there is no minister score at all, since
                # turning up alone can't be compared with ministers who are also measured on answers
                ok = wav >= wall * 0.6 if track == "mk" else ("answer" in pil and "attend" in pil)
                x["score"] = round(sum(live_p[pn]["w"] * v for pn, v in pil.items()) / wav, 1) if pil and ok else None
                x["partial"] = x["score"] is not None and wav < wall
            medians.setdefault(kn, {})[track] = {m: round(median(raw[m][0]), 3) for m in live if median(raw[m][0]) is not None}
            counts.setdefault(kn, {})[track] = len(group)
            counts[kn].setdefault("pillars", {})[track] = list(live_p)
            scored = sorted([x for x in group if x.get("score") is not None], key=lambda x: -x["score"])
            for r, x in enumerate(scored, 1):
                x["rank"], x["of"] = r, len(scored)
            for pn in live_p:
                pr = sorted([x for x in group if pn in x.get("pillars", {})], key=lambda x: -x["pillars"][pn])
                for r, x in enumerate(pr, 1):
                    x.setdefault("pRank", {})[pn] = [r, len(pr)]
            fac = {}
            for x in scored:
                fac.setdefault(x["faction"], []).append(x)
            for f, xs in fac.items():
                for r, x in enumerate(xs, 1):
                    x["facRank"], x["facOf"] = r, len(xs)
            if track == "mk":
                for b in ("co", "op"):
                    xs = [x for x in scored if (x.get("mkBloc") or x.get("bloc")) == b]
                    for r, x in enumerate(xs, 1):
                        x["blocRank"], x["blocOf"] = r, len(xs)
                    if xs:
                        medians[kn].setdefault("blocMean", {})[b] = round(st.mean(x["score"] for x in xs), 1)

    # a minister without a minister score who has one as a regular MK: the MK score becomes the main one
    TRK = ("track", "score", "partial", "raw", "parts", "pillars", "hand", "rank", "of", "pRank", "facRank", "facOf",
           "blocRank", "blocOf")
    for p in people:
        for x in p["k"].values():
            a = x.get("alt")
            if x["track"] == "minister" and x.get("score") is None and a and a.get("score") is not None:
                main = {k_: x.pop(k_) for k_ in TRK if k_ in x}
                for k_ in TRK:
                    if k_ in a:
                        x[k_] = a.pop(k_)
                a.update(main)

    # the second track's record keeps only what the site shows
    for p in people:
        for x in p["k"].values():
            a = x.get("alt")
            if a:
                x["alt"] = {k_: a[k_] for k_ in ("track", "score", "partial", "raw", "parts", "pillars", "hand", "rank", "of",
                                                 "pRank", "facRank", "facOf", "blocRank", "blocOf", "bloc") if k_ in a}
                if x["alt"].get("score") is None and not x["alt"].get("pillars"):
                    del x["alt"]
            x.pop("altTrack", None)

    # ---------- parties ----------
    LOGOS = logo_paths()
    parties = []
    colors = {fac_norm(m["faction"]): m.get("color") for m in LOB["mks"]}
    coal = {fac_norm(m["faction"]): m.get("coalition") for m in LOB["mks"]}
    for kn in sorted({kn for p in people for kn in p["k"]}):
        byf = {}
        for p in people:
            if kn in p["k"]:
                byf.setdefault(p["k"][kn]["faction"], []).append(p)
        for f, ps in byf.items():
            xs = [p["k"][kn] for p in ps]
            # the party score is its MKs' scores (ministers are measured on another scale), weighted by service
            mks = [x for x in xs if x["track"] == "mk" and x.get("score") is not None]
            sc = [(x["score"], x["regDays"]) for x in mks]
            pil = {}
            for pn in MK_P:
                v = [(x["pillars"][pn], x["regDays"]) for x in mks if pn in x.get("pillars", {})]
                if len(v) >= 2:
                    pil[pn] = round(sum(a * w for a, w in v) / sum(w for _, w in v), 1)
            wsum = sum(w for _, w in sc)
            score = round(sum(s * w for s, w in sc) / wsum, 1) if wsum and len(sc) >= 2 else None
            prev = [p["k"]["25"]["score"] for p in ps if kn == "26" and "25" in p["k"] and p["k"]["25"].get("score") is not None]
            rates = [x["voteRate"] for x in xs if x["voteRate"] is not None]
            crates = [x["cmt"]["rate"] for x in xs if x["cmt"]["rate"] is not None]
            current = [x for x in xs if x["mkTo"] >= today] if kn == "26" else xs
            parties.append({
                "k": kn, "name": f, "members": [p["id"] for p in ps], "seats": len(current) if kn == "26" else None,
                "score": score, "scored": len(sc), "pillars": pil,
                "prevScore": round(st.mean(prev), 1) if len(prev) >= 2 else None, "prevN": len(prev),
                "voteRate": round(st.mean(rates), 1) if rates else None,
                "cmtRate": round(st.mean(crates), 1) if crates else None,
                # a bill is counted once, under its first initiator; a law once, however many members sponsored it
                "bills": sum(x["bills"]["lead"] for x in xs), "laws": len({l[0] for x in xs for l in x.get("laws", [])}),
                "queries": sum(x["queries"]["n"] for x in xs),
                "color": colors.get(f), "coalition": coal.get(f) if kn == "26" else None,
                "logo": LOGOS.get(f),
            })
    for kn in {p["k"] for p in parties}:
        ranked = sorted([p for p in parties if p["k"] == kn and p["score"] is not None], key=lambda p: -p["score"])
        for r, p in enumerate(ranked, 1):
            p["rank"], p["of"] = r, len(ranked)

    now = current_knesset(A, people, LOB, today, colors)

    out = {
        "now": now,
        "generated": today, "votes": A["votes"], "weights": {"mk": MK_P, "minister": MIN_P},
        "rules": {"memberDays": MEMBER_DAYS, "fullDays": MIN_DAYS, "interimDays": INTERIM_DAYS, "shrinkMonths": SHRINK_M},
        "medians": medians, "counts": counts, "people": people, "parties": parties,
        "attendance": {"sessions": len(att), "protocols": len(att)},
        "presence": {"since": min(PRES, default=None), "to": max(PRES, default=None), "days": len(PRES),
                     "own": min((d_ for d_ in PRES if d_ not in PRES_OLD), default=None), "oldTo": max(PRES_OLD, default=None),
                     "need": PRES_DAYS, "last": LAST_SAMPLE},
        "siteIds": {str(m["siteId"]): m["pid"] for m in LOB["mks"] if m.get("pid")},
        "government": LOB.get("government", []),
        "expenseYears": exp_years,
        "expenseStats": {y: {"median": st.median([r["total"] for r in reps if r["period"] == y]),
                             "total": sum(r["total"] for r in reps if r["period"] == y),
                             "n": sum(1 for r in reps if r["period"] == y)} for y in exp_years},
        "coalitionSeats": LOB.get("coalitionSeats"), "oppositionSeats": LOB.get("oppositionSeats"),
        # people with an official portrait in site/img (see fetch_photos.py)
        "photos": sorted(int(f[:-5]) for f in os.listdir(os.path.join(os.path.dirname(OUT), "img", "f"))
                         if f.endswith(".webp")) if os.path.isdir(os.path.join(os.path.dirname(OUT), "img", "f")) else [],
        # share pages exist (build_pages.py), so the site shares p/<id>.html links
        "pages": os.path.isdir(os.path.join(os.path.dirname(OUT), "p")),
    }
    write_bills(people, topic)
    write_votes(people, topic, SUBT, kn_of, VOT)
    out["topics"] = {"labels": TOPIC_LABEL, "order": TOPIC_ORDER, "votes": bool(VOT), "subs": {k: [SUB_PARENT[k], v] for k, v in SUB_LABEL.items()},
                     "issues": [{"id": i, "l": l, "plus": a, "minus": b, "about": q} for i, l, a, b, q in ISSUES]}
    out["govs"] = past_governments(people, kn_now, load_data("gov_labels.json", {}))
    out["pastCommittees"] = past_committees(A, kn_now, sess, by_cmt, attended_by)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    from split_data import split
    split()
    print("built", OUT, len(people), "people,", len(parties), "party-terms")


EXTRA_COLORS = {"יש עתיד": "#2f6fb0", "בנט (יחיד)": "#6b4c9a"}
BADGE = {45: "ראש הממשלה", 73: "ראש הממשלה החילופי", 51: 'מ"מ ראש הממשלה', 50: "סגן ראש הממשלה",
         65: "סגנית ראש הממשלה", 31: "משנה לראש הממשלה", 39: "שר", 57: "שרה", 40: "סגן שר", 59: "סגנית שר",
         285079: "סגן שר", 285080: "סגנית שר", 122: 'יו"ר הכנסת', 123: 'יו"ר הכנסת', 285078: 'יו"ר הכנסת הזמני',
         70: 'סגן יו"ר הכנסת', 71: 'סגנית יו"ר הכנסת', 41: 'יו"ר ועדה', 130: "ראשת האופוזיציה",
         131: "ראש האופוזיציה", 29: 'יו"ר הקואליציה', 30: 'יו"ר הקואליציה'}
RANK = [45, 73, 51, 31, 50, 65, 122, 123, 285078, 39, 57, 131, 130, 40, 59, 285079, 285080, 29, 30, 41, 70, 71]


def gov_roles(pos_names):
    """Order a minister's titles so the real job comes first: PM, then ministries, then liaison and the like,
    then deputy-minister posts, then honorific titles (deputy/acting PM)."""
    parts = [p.strip() for p in re.split(r',\s*(?=(?:שר|שרת|השר|השרה|ראש|סגן|סגנית|מ"מ|משנה)\s)', pos_names or "")
             if p.strip()]

    def rank(t):
        if t == "ראש הממשלה":
            return 0
        if t.startswith(('מ"מ ראש', "סגן ראש הממשלה", "סגנית ראש הממשלה", "משנה לראש")):
            return 3
        if t.startswith(("סגן שר", "סגנית שר", "סגן השר", "סגנית השר")):
            return 2
        # a minister's title without a ministry of their own comes after one that has it
        if re.search(r"הקשר|המקשר|בלי תיק|^(שר|שרה|השר|השרה) במשרד", t):
            return 1.5
        return 1
    return sorted(parts, key=rank)


def logo_paths():
    """Faction name -> logo path under site/, for the logos fetch_logos.py has stored."""
    spec = load_data("party_logos.json", {"logos": []})["logos"]
    site = os.path.dirname(OUT)
    return {e["name"]: f"img/party/{e['slug']}.webp" for e in spec
            if os.path.exists(os.path.join(site, "img", "party", e["slug"] + ".webp"))}


def current_knesset(A, people, LOB, today, colors):
    """Who sits in the plenum today: faction (official + announced changes), coalition side,
    government roles, key roles, and committee composition."""
    ovp = os.path.join(ROOT, "data", "overrides.json")
    OV = json.load(open(ovp)) if os.path.exists(ovp) else {}
    kn = str(max(int(k) for p in A["people"] for k in p["k"]))
    raw = {p["id"]: p["k"][kn] for p in A["people"] if kn in p["k"]}
    lob = {m["pid"]: m for m in LOB.get("mks", []) if m.get("pid")}
    gov = {g["pid"]: g for g in LOB.get("government", []) if g.get("pid")}
    by_id = {p["id"]: p for p in people}

    members, changes = [], []
    move, note = {}, {}
    for o in OV.get("factionMoves", []):
        for pid in o["pids"]:
            move[pid] = o
    side_ov = side_overrides(OV)
    for o in OV.get("notes", []):
        for pid in o["pids"]:
            note[pid] = o

    for pid, k in raw.items():
        x = by_id[pid]["k"][kn]
        if x["mkTo"] < today:
            continue  # left the Knesset (e.g. a minister who resigned under the Norwegian law)
        official = x["faction"]
        faction, flag = official, None
        o = move.get(pid)
        if o and fac_norm(o["from"]) == official:
            faction, flag = o["to"], {"note": o["note"], "source": o["source"], "since": o.get("since")}
        L = lob.get(pid, {})
        coal = L.get("coalition")
        cflag = None
        o = side_ov["pid"].get(pid) or side_ov["fac"].get(faction)
        if o:
            coal, cflag = o["coalition"], {"note": o["note"], "source": o["source"], "label": o.get("label")}
        g = gov.get(pid)
        badges = gov_roles(g["roles"]) if g else []
        knesset_roles = sorted([r for r in x["roles"] if r["e"] >= today and r["pos"] in BADGE],
                               key=lambda r: RANK.index(r["pos"]) if r["pos"] in RANK else 99)
        for r in knesset_roles:
            if r["pos"] in (39, 57, 40, 59, 285079, 285080, 45, 73, 51, 31, 50, 65):
                if g:
                    continue  # the government list already has the clean wording and order
                org = r.get("org")
                t = BADGE[r["pos"]] + (f" – {org}" if org and r["pos"] in (39, 57, 40, 59, 285079, 285080) else "")
            elif r["pos"] == 41:
                t = f'יו"ר {r["org"]}' if r.get("org") else BADGE[41]
            else:
                t = BADGE[r["pos"]]
            if t not in badges:
                badges.append(t)
        m = {"pid": pid, "faction": faction, "official": official, "coalition": coal,
             "inGov": bool(g), "badges": badges[:5], "primary": badges[0] if badges else None}
        if flag:
            m["moved"] = flag
        if cflag:
            m["coalNote"] = cflag
        if pid in note:
            m["note"] = {"note": note[pid]["note"], "source": note[pid]["source"]}
        members.append(m)

    # The government table: every minister (MK or not) sits there, in the government's protocol
    # order, PM first; the site spreads them along the table. The Knesset's seat chart is updated
    # only weeks after a new government, so it can't be used for the table.
    ministers = [g for g in LOB.get("government", []) if g.get("pid") and any(
        not t.startswith(("סגן שר", "סגנית שר", "סגן השר", "סגנית השר")) for t in gov_roles(g["roles"]))]
    table = [g["pid"] for g in ministers]
    at_table = set(table)

    # plenum seats: the number each MK's page on the Knesset site gives, placed on the measured
    # seat map. Clashes and missing numbers get the nearest free seat to their faction and are flagged.
    # Seats 1–28 are the presidium and the government table, so members sit only in 29 and up.
    SP = json.load(open(os.path.join(ROOT, "data", "plenum_seats.json")))
    coords = {int(k): v for k, v in SP["seats"].items()}
    taken, asked = {}, {}
    for m in members:
        if m["pid"] in at_table:
            m["table"] = table.index(m["pid"])
    for m in members:
        if "table" in m:
            continue
        sn = lob.get(m["pid"], {}).get("seat")
        if sn == 1 or (sn in coords and sn >= 29):
            asked.setdefault(sn, []).append(m)

    def to_mates(m, sn):
        """how far the nearest member of the faction is whose number nobody else has"""
        return min((math.dist(coords[sn], coords[n]) for n, L in asked.items()
                    if n in coords and len(L) == 1 and L[0]["faction"] == m["faction"]), default=math.inf)
    # one number given to two members is an old one that was not cleared for one of them: it belongs to
    # the one whose faction sits around it, not to a coalition member in the middle of the opposition
    alone = {n: L[0] for n, L in asked.items() if n in coords and len(L) == 1}

    def left_over(m, sn):
        """an old number too: far from the whole faction, and everyone around is from the other side"""
        near = sorted((n for n in alone if n != sn), key=lambda n: math.dist(coords[n], coords[sn]))[:6]
        far = min((math.dist(coords[sn], coords[n]) for n, x in alone.items() if n != sn and x["faction"] == m["faction"]), default=0)
        return far > 60 and all(alone[n]["coalition"] != m["coalition"] for n in near)
    for sn, L in asked.items():
        m = L[0] if len(L) == 1 else min(L, key=lambda m: to_mates(m, sn))
        if sn in alone and left_over(m, sn):
            continue
        taken[sn] = m["pid"]
        m["seat"] = sn
    for m in members:
        if "table" in m or m.get("seat"):
            continue
        mates = [coords[x["seat"]] for x in members if x.get("seat") and x["faction"] == m["faction"]]
        cx = sum(c[0] for c in mates) / len(mates) if mates else 140
        cy = sum(c[1] for c in mates) / len(mates) if mates else 200
        free = [n for n in coords if n >= 29 and n not in taken]
        if free:
            n = min(free, key=lambda n: (coords[n][0] - cx) ** 2 + (coords[n][1] - cy) ** 2)
            taken[n] = m["pid"]
            m["seat"], m["seatApprox"] = n, True

    # government members who are not MKs (resigned under the Norwegian law, or never elected)
    mk_ids = {m["pid"] for m in members}
    government = [{"pid": g["pid"], "name": g["name"], "roles": g["roles"], "titles": gov_roles(g["roles"]),
                   "isMk": g["pid"] in mk_ids, "since": g.get("since"),
                   "faction": next((m["faction"] for m in members if m["pid"] == g["pid"]), None)}
                  for g in LOB.get("government", [])]

    # factions: co = coalition, out = between the blocs (supports from outside / abstains /
    # unaffiliated), op = opposition
    fac = {}
    for m in members:
        f = fac.setdefault(m["faction"], {"name": m["faction"], "seats": 0, "co": 0, "out": 0, "op": 0})
        f["seats"] += 1
        f["co" if m["coalition"] is True else "out" if m["coalition"] in ("outside", "neutral") else "op"] += 1
    logos = logo_paths()
    for f in fac.values():
        same = {m["coalition"] for m in members if m["faction"] == f["name"]}
        f["coalition"] = same.pop() if len(same) == 1 else "mixed"
        lab = {(m.get("coalNote") or {}).get("label") for m in members if m["faction"] == f["name"]} - {None}
        if len(lab) == 1 and f["coalition"] != "mixed":
            f["label"] = lab.pop()
        f["color"] = colors.get(f["name"]) or EXTRA_COLORS.get(f["name"])
        f["logo"] = logos.get(f["name"])

    # committees today
    cmt = {}
    for pid, k in raw.items():
        if pid not in mk_ids:
            continue
        for cid, s, e in k["cm"]:
            if not e or iso(e) >= today:
                c = cmt.setdefault(cid, {"id": cid, "name": A["cm"].get(str(cid), str(cid)), "members": [], "chair": []})
                if pid not in c["members"]:
                    c["members"].append(pid)
    was = {}   # who chaired each committee last, for the ones that have no chair now
    for pid, k in raw.items():
        for r in k["ro"]:
            if r[0] != 41 or len(r) < 5:
                continue
            cid, e = r[4], iso(r[3]) or today
            if e >= today and pid in mk_ids:
                c = cmt.setdefault(cid, {"id": cid, "name": A["cm"].get(str(cid), str(cid)), "members": [], "chair": []})
                c["chair"].append(pid)
                if pid not in c["members"]:
                    c["members"].append(pid)
            elif e > was.get(cid, ("",))[0]:
                was[cid] = (e, pid)
    CM = load("committees.json", {"sessions": [], "items": [], "committees": []})
    items = {}
    for it in sorted(CM["items"], key=lambda i: i.get("Ordinal") or 0):
        items.setdefault(it["CommitteeSessionID"], []).append(" ".join((it["Name"] or "").split()))
    for c in CM["committees"]:
        if c["Id"] not in cmt:
            cmt[c["Id"]] = {"id": c["Id"], "name": c["Name"], "members": [], "chair": []}
        if c["Id"] in cmt:
            cmt[c["Id"]].update({"type": c.get("CommitteeTypeDesc"), "current": bool(c.get("IsCurrent")),
                                 "email": c.get("Email"), "since": (c.get("StartDate") or "")[:10]})
            if c.get("FinishDate") and not c.get("IsCurrent"):
                cmt[c["Id"]]["to"] = c["FinishDate"][:10]
    for cid, (e, pid) in was.items():
        if cid in cmt and not cmt[cid]["chair"]:
            cmt[cid]["was"] = {"pid": pid, "to": e}
    cmt_codes = codes()
    for ss in CM["sessions"]:
        cid = ss["CommitteeID"]
        if cid not in cmt:
            continue
        cmt[cid].setdefault("sessions", []).append({
            "id": ss["Id"], "start": (ss.get("StartDate") or "")[:16], "type": ss.get("TypeDesc"),
            "status": ss.get("StatusDesc"), "room": ss.get("Location"),
            "url": session_url(cmt_codes, cid, ss["Id"]), "video": ss.get("BroadcastUrl"),
            "topics": items.get(ss["Id"], [])})
    # the last sessions with a summary (protocols.py), for the top of the committee's page
    told = os.path.join(ROOT, "site", "d", "s", "index.json")
    told = set(json.load(open(told, encoding="utf-8"))["ids"]) if os.path.exists(told) else set()
    for c in cmt.values():
        last = sorted((x for x in c.get("sessions") or [] if x["id"] in told), key=lambda x: x["start"], reverse=True)[:3]
        if last:
            c["told"] = [x["id"] for x in last]
    for c in cmt.values():
        c.setdefault("sessions", []).sort(key=lambda x: x["start"], reverse=True)
        c.setdefault("type", None)
        c.setdefault("current", True)
    committees = sorted([c for c in cmt.values() if c.get("current") or c["members"] or c["sessions"]],
                        key=lambda c: (-len(c["members"]), -len(c["sessions"]), c["name"]))

    speaker = next((m["pid"] for m in members for r in by_id[m["pid"]]["k"][kn]["roles"]
                    if r["pos"] in (122, 123) and r["e"] >= today), None)
    for o in OV.get("factionMoves", []) + OV.get("coalition", []):
        changes.append({"note": o["note"], "source": o["source"], "since": o.get("since"),
                        "names": [by_id[p]["name"] for p in o.get("pids", []) if p in by_id] + o.get("factions", [])})
    return {"knesset": kn, "asOf": today, "members": members, "government": government, "table": table,
            "confidence": OV.get("confidence"), "logos": logos,
            "factions": sorted(fac.values(), key=lambda f: -f["seats"]), "committees": committees,
            "speaker": speaker, "changes": changes, "overridesAsOf": OV.get("asOf"),
            "seatMap": {"w": SP["width"], "h": SP["height"], "seats": SP["seats"]}}


if __name__ == "__main__":
    main()

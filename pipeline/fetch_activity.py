"""Pull parliamentary activity for Knesset 25 and 26 from the Knesset OData API and
aggregate it per member. Writes data/cache/activity.json (same shape the site builder reads).

Incremental: every table is kept in data/raw between runs (knesset_api.odata_sync), so a daily run
fetches only the rows that were added or changed since the last one, and the vote counts are
updated from the new vote results alone. Once a week everything is fetched again from scratch.

Run:  python pipeline/fetch_activity.py
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import odata_all, odata_count, odata_sync, get_json, ODATA, RAW, FULL_EVERY  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "cache", "activity.json")

KNESSETS = {25: ("2022-11-15", "2026-11-09"), 26: ("2026-11-10", None)}
LAW = {118}
FIRST = {113, 178, 179, 114, 130, 131, 115, 117, 118}
PRELIM = {106, 142, 101, 108, 109, 167, 111, 141} | FIRST
DISC = {304, 305, 307, 309, 310, 311, 315, 337, 338, 339}
ROLE = {29, 30, 31, 39, 40, 41, 45, 48, 50, 51, 57, 59, 65, 70, 71, 73, 122, 123, 130, 131,
        285078, 285079, 285080}
MK_POS = {43, 61}
MIN_POS = {39, 57, 45}


def d10(s):
    return s[:10] if s else None


def ym(s):
    return s[2:10].replace("-", "") if s else None


def main():
    today = date.today().isoformat()
    end = {25: KNESSETS[25][1], 26: today}
    print("positions…")
    ptp = odata_sync("act_positions", "KNS_PersonToPosition", "KnessetNum ge 25",
                    "PersonID,PositionID,KnessetNum,StartDate,FinishDate,GovMinistryID,GovMinistryName,"
                    "DutyDesc,FactionID,FactionName,CommitteeID,CommitteeName")
    print("persons…")
    person = {p["Id"]: p for p in odata_sync("act_persons", "KNS_Person", "Id gt 0", "Id,FirstName,LastName,GenderID,Email")}
    print("bills…")
    bills = odata_sync("act_bills", "KNS_Bill", "KnessetNum ge 25", "Id,KnessetNum,Name,SubTypeID,StatusID")
    bill_by = {b["Id"]: b for b in bills}
    print("initiators…")
    binit = odata_sync("act_initiators", "KNS_BillInitiator", f"BillID ge {min(bill_by)}", "BillID,PersonID,IsInitiator,Ordinal", workers=6)
    print("queries…")
    queries = odata_sync("act_queries", "KNS_Query", "KnessetNum ge 25",
                        "Id,KnessetNum,TypeDesc,StatusID,PersonID,GovMinistryID,SubmitDate,ReplyMinisterDate")
    print("motions…")
    agenda = odata_sync("act_agenda", "KNS_Agenda", "KnessetNum ge 25", "Id,KnessetNum,StatusID,InitiatorPersonID,MinisterPersonID")
    print("votes…")
    votes = odata_sync("act_votes", "KNS_PlenumVote", "VoteDateTime ge 2022-11-15T00:00:00Z", "Id,VoteDateTime")
    vote_dates = sorted(v["VoteDateTime"][:10] for v in votes)

    def votes_between(a, b):
        return sum(1 for x in vote_dates if a <= x <= b)

    mk_rows = [r for r in ptp if r["PositionID"] in MK_POS]
    pk = sorted({(r["PersonID"], r["KnessetNum"]) for r in mk_rows})

    def vote_counts(key):
        pid, k = key
        s, e = KNESSETS[k]
        rng = f"VoteDate ge {s}T00:00:00Z" + (f" and VoteDate lt {KNESSETS[26][0]}T00:00:00Z" if k == 25 else "")
        allv = odata_count("KNS_PlenumVoteResult", f"MkId eq {pid} and {rng}")
        pres = odata_count("KNS_PlenumVoteResult", f"MkId eq {pid} and ResultCode eq 6 and {rng}")
        return key, {"all": allv, "pres": pres}

    # Vote counts per member and Knesset. Counting them takes two queries per member (hundreds of
    # requests), so the counts are kept in data/raw with the last vote result counted, and a daily
    # run adds only the results published since. Once a week they are counted again from scratch.
    vc_path = os.path.join(RAW, "vote_counts.json")
    snap = json.load(open(vc_path)) if os.path.exists(vc_path) else {}
    week_ago = (date.today() - timedelta(days=FULL_EVERY)).isoformat()
    if snap.get("full", "") > week_ago and snap.get("mark"):
        new = odata_all("KNS_PlenumVoteResult", f"Id gt {snap['mark']}", "Id,MkId,ResultCode,VoteDate", workers=4)
        c = snap["c"]
        for r in new:
            k = 26 if (r.get("VoteDate") or "")[:10] >= KNESSETS[26][0] else 25
            key = f"{r['MkId']}:{k}"
            c.setdefault(key, [0, 0])
            c[key][0] += 1
            c[key][1] += r.get("ResultCode") == 6
        if new:
            snap["mark"] = max(r["Id"] for r in new)
        print(f"vote counts: {len(new)} new results")
    else:
        # the last result now: anything published while counting is counted again next time
        mark = get_json(ODATA + "KNS_PlenumVoteResult?$top=1&$orderby=Id%20desc&$select=Id")["value"][0]["Id"]
        print(f"vote counts for {len(pk)} member-terms…")
        with ThreadPoolExecutor(4) as ex:
            full = dict(ex.map(vote_counts, pk))
        snap = {"full": date.today().isoformat(), "mark": mark,
                "c": {f"{p_}:{k_}": [v["all"], v["pres"]] for (p_, k_), v in full.items()}}
    os.makedirs(RAW, exist_ok=True)
    json.dump(snap, open(vc_path, "w"))
    vc = {}
    for (p_, k_) in pk:
        a_, pr_ = snap["c"].get(f"{p_}:{k_}", [0, 0])
        vc[(p_, k_)] = {"all": a_, "pres": pr_}

    by_person_bills = {}
    for x in binit:
        by_person_bills.setdefault(x["PersonID"], []).append(x)

    txt, laws, cm_names = [], {}, {}

    def ti(s):
        if s is None:
            return None
        if s not in txt:
            txt.append(s)
        return txt.index(s)

    # a committee may change its name (the temporary finance committee became the Finance Committee) and
    # the older rows keep the old one, so the newest row names it, and a role keeps the committee's id
    for r in sorted(ptp, key=lambda r: r.get("LastUpdatedDate") or ""):
        if r["PositionID"] in (41, 42, 66) and r.get("CommitteeID"):
            cm_names[str(r["CommitteeID"])] = r["CommitteeName"]

    people = []
    for pid in sorted({r["PersonID"] for r in mk_rows}):
        p = person.get(pid, {"FirstName": "", "LastName": "", "GenderID": None})
        rec = {"id": pid, "n": f'{p["FirstName"]} {p["LastName"]}'.strip(), "g": p.get("GenderID"),
               "email": p.get("Email"), "k": {}}
        for k in (25, 26):
            rows = [r for r in ptp if r["PersonID"] == pid and r["KnessetNum"] == k]
            mk = [r for r in rows if r["PositionID"] in MK_POS]
            if not mk:
                continue
            iv = [(d10(r["StartDate"]), d10(r["FinishDate"]) or end[k]) for r in mk]
            fac = []
            for r in rows:
                if r["PositionID"] == 54 or (r["PositionID"] in MK_POS and r.get("FactionName")):
                    f = (r["FactionName"], d10(r["StartDate"]), d10(r["FinishDate"]) or end[k])
                    if f not in fac:
                        fac.append(f)
            roles = [(r["PositionID"], r.get("GovMinistryName") or cm_names.get(str(r.get("CommitteeID"))) or r.get("CommitteeName") or r.get("DutyDesc"),
                      r.get("GovMinistryID"), d10(r["StartDate"]), d10(r["FinishDate"]) or end[k], r.get("CommitteeID"))
                     for r in rows if r["PositionID"] in ROLE]
            cms = [(r["CommitteeID"], d10(r["StartDate"]), d10(r["FinishDate"]) or end[k])
                   for r in rows if r["PositionID"] in (42, 66) and r.get("CommitteeID")]
            bi = [x for x in by_person_bills.get(pid, []) if bill_by.get(x["BillID"], {}).get("KnessetNum") == k]
            ini = [x for x in bi if x["IsInitiator"] and bill_by[x["BillID"]]["SubTypeID"] == 54]
            joi = [x for x in bi if not x["IsInitiator"] and bill_by[x["BillID"]]["SubTypeID"] == 54]
            lw = [x["BillID"] for x in ini if bill_by[x["BillID"]]["StatusID"] in LAW]
            for b in lw:
                laws[str(b)] = " ".join(bill_by[b]["Name"].split())[:110]
            q = [x for x in queries if x["PersonID"] == pid and x["KnessetNum"] == k]
            a = [x for x in agenda if x["InitiatorPersonID"] == pid and x["KnessetNum"] == k]
            mn = None
            min_roles = [r for r in roles if r[0] in MIN_POS and r[2]]
            if min_roles:
                seen, n, ans, days = set(), 0, 0, []
                for r in min_roles:
                    for x in queries:
                        sd = d10(x.get("SubmitDate"))
                        if x["GovMinistryID"] == r[2] and sd and r[3] <= sd <= r[4] and x["Id"] not in seen:
                            seen.add(x["Id"])
                            n += 1
                            if x["StatusID"] == 9:
                                ans += 1
                                if x.get("ReplyMinisterDate"):
                                    days.append((date.fromisoformat(x["ReplyMinisterDate"][:10]) -
                                                 date.fromisoformat(sd)).days)
                days.sort()
                mag = sum(1 for x in agenda if x.get("MinisterPersonID") == pid and x["KnessetNum"] == k)
                mn = [n, ans, days[len(days) // 2] if days else None, mag]
            rec["k"][str(k)] = {
                "iv": [[ym(a_), ym(b_)] for a_, b_ in iv],
                "fac": [[ti(n), ym(s), ym(e)] for n, s, e in fac],
                "ro": [[r[0], ti(r[1]), ym(r[3]), ym(r[4])] + ([r[5]] if r[5] else []) for r in roles],
                "cm": [[c, ym(s), ym(e)] for c, s, e in cms],
                "sub": sum(1 for r in rows if r["PositionID"] == 67),
                "vh": sum(votes_between(a_, b_) for a_, b_ in iv),
                "b": [len(ini), sum(1 for x in ini if x["Ordinal"] == 1), len(joi),
                      sum(1 for x in ini if bill_by[x["BillID"]]["StatusID"] in PRELIM),
                      sum(1 for x in ini if bill_by[x["BillID"]]["StatusID"] in FIRST), len(lw)],
                "lw": lw,
                "q": [len(q), sum(1 for x in q if x["StatusID"] == 9),
                      sum(1 for x in q if "דחופה" in (x.get("TypeDesc") or ""))],
                "a": [len(a), sum(1 for x in a if x["StatusID"] in DISC)],
                "mn": mn,
                "v": vc.get((pid, k)),
            }
        people.append(rec)

    out = {"people": people, "cm": cm_names, "laws": laws, "txt": txt,
           "votes": {"k25": sum(1 for x in vote_dates if x < KNESSETS[26][0]),
                     "k26": sum(1 for x in vote_dates if x >= KNESSETS[26][0])},
           "generated": today}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("wrote", OUT, len(people), "members")


if __name__ == "__main__":
    main()

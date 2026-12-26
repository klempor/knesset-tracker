"""Committee schedules and agendas (current Knesset) and MKs' office-expense reports.
Writes data/cache/committees.json and data/cache/expenses.json.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import odata_all, odata_sync, lobby, site_to_person  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
C = os.path.join(ROOT, "data", "cache")


def plenum():
    """When the plenum sat, and at which hours it voted: data/cache/plenum.json."""
    ses = odata_sync("plenum_sessions", "KNS_PlenumSession", "KnessetNum ge 25", "Id,Number,KnessetNum,StartDate,FinishDate")
    votes = odata_sync("act_votes", "KNS_PlenumVote", "VoteDateTime ge 2022-11-15T00:00:00Z", "Id,VoteDateTime")
    S = [{"k": s["KnessetNum"], "n": s["Number"], "start": s["StartDate"][:16], "end": (s["FinishDate"] or "")[:16] or None}
         for s in sorted(ses, key=lambda s: s["StartDate"]) if s["StartDate"]]
    first = {}
    for s in S:
        first.setdefault(s["k"], s["start"])
    ks, hours = sorted(first, reverse=True), {}
    for v in votes:
        t = v["VoteDateTime"][:16]
        k = next((k for k in ks if t >= first[k]), None)
        if k:
            hours.setdefault(str(k), [0] * 24)[int(t[11:13])] += 1
    json.dump({"sessions": S, "hours": hours}, open(os.path.join(C, "plenum.json"), "w"), separators=(",", ":"))
    print(len(S), "plenum sittings")


def main():
    k = max(r["KnessetNum"] for r in odata_all("KNS_KnessetDates", "IsCurrent eq true", "KnessetNum"))
    sessions = odata_all("KNS_CommitteeSession", f"KnessetNum eq {k}",
                         "Id,CommitteeID,Number,TypeDesc,StatusDesc,Location,StartDate,FinishDate,SessionUrl,BroadcastUrl")
    ids = {s["Id"] for s in sessions}
    items = [i for i in odata_all("KNS_CmtSessionItem", f"CommitteeSessionID ge {min(ids)}",
                                  "CommitteeSessionID,ItemID,Ordinal,Name,ItemTypeID,StatusID")
             if i["CommitteeSessionID"] in ids] if ids else []
    committees = odata_all("KNS_Committee", f"KnessetNum eq {k}",
                           "Id,Name,CategoryDesc,CommitteeTypeDesc,StartDate,FinishDate,IsCurrent,ParentCommitteeID,Email")
    json.dump({"sessions": sessions, "items": items, "committees": committees},
              open(os.path.join(C, "committees.json"), "w"), ensure_ascii=False)
    plenum()
    site = site_to_person()
    L = lobby()
    exp = [{"pid": site.get(e["MkId"]), "siteId": e["MkId"], "name": e["Fullname"], "year": e["Year"],
            "total": e["TotalCost"], "budget": e["TotalBudget"],
            "items": [[i["Description"], i["Cost"]] for i in e.get("items") or []]}
           for e in L.get("mksExcpences", [])]
    json.dump({"years": L.get("distinctedYears"), "expenses": exp},
              open(os.path.join(C, "expenses.json"), "w"), ensure_ascii=False)
    # detailed spending (Excel files per year / half-year)
    try:
        from expenses_xlsx import build as build_xlsx, merge_kept
        act = json.load(open(os.path.join(C, "activity.json")))
        rep = merge_kept(build_xlsx(act["people"]), os.path.join(C, "expenses_xlsx.json"))
        json.dump({"reports": rep}, open(os.path.join(C, "expenses_xlsx.json"), "w"), ensure_ascii=False)
        print(len(rep), "detailed expense reports")
    except Exception as e:  # keep the older summary if the Excel files can't be read
        print("expense spreadsheets skipped:", e)
    print(len(sessions), "sessions,", len(items), "agenda items,", len(exp), "expense reports")


if __name__ == "__main__":
    main()

"""How every MK voted on every bill since the 25th Knesset, and what each bill is about.

1. Every bill (private, government and committee bills) since the 25th Knesset: name, type,
   the committee that handled it, and where it stands. build.py sorts them into topics.
2. The plenum's main votes on bills: the preliminary reading, the first reading and the
   third (final) reading. Votes on reservations and on single clauses are left out: they are
   many, technical, and say little about where a member stands on the bill.
3. For each of those votes, who voted for, against and abstained. Vote results never change
   once published, so the cache keeps them and later runs fetch only new votes.

Writes data/cache/votes.json.

Run:  python pipeline/fetch_votes.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import odata_all, odata_sync  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "cache", "votes.json")
SINCE = "2022-11-15T00:00:00Z"

# the main question of a vote on a bill, by the option put to the plenum
STAGE = [("בקריאה שלישית", 3), ("להכנה לקריאה שניה ושלישית", 1), ("להכנה לקריאה ראשונה", 0)]
# result codes: 7 for, 8 against, 9 abstained
FOR, AGAINST, ABSTAIN = 7, 8, 9


def stage_of(v):
    if v.get("VoteSubject"):
        return None
    o = v.get("ForOptionDesc") or ""
    for key, st in STAGE:
        if key in o:
            # "to committee to prepare for first reading" after a preliminary vote = preliminary;
            # "to committee to prepare for second and third reading" = first reading
            return {3: "third", 1: "first", 0: "prelim"}[st]
    return None


def main():
    old = {}
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT))
        except ValueError:
            old = {}
    print("bills…")
    bills = odata_sync("votes_bills", "KNS_Bill", "KnessetNum ge 25", "Id,KnessetNum,Name,SubTypeID,CommitteeID,StatusID", workers=6)
    print(f"{len(bills)} bills; votes…")
    votes = odata_sync("votes_votes", "KNS_PlenumVote", f"VoteDateTime ge {SINCE}",
                      "Id,VoteDateTime,ItemID,VoteSubject,ForOptionDesc", workers=6)
    bill_ids = {b["Id"] for b in bills}
    main_votes = {}
    for v in votes:
        st = stage_of(v)
        if st and v.get("ItemID") in bill_ids:
            main_votes[str(v["Id"])] = [v["ItemID"], v["VoteDateTime"][:10], st]
    res = old.get("res", {})
    todo = [vid for vid in main_votes if vid not in res]
    print(f"{len(main_votes)} main votes on bills, {len(todo)} to fetch")

    def one(vid):
        rows = odata_all("KNS_PlenumVoteResult", f"VoteID eq {vid}", "MkId,ResultCode", workers=1)
        r = {"f": [], "a": [], "n": []}
        for x in rows:
            k = {FOR: "f", AGAINST: "a", ABSTAIN: "n"}.get(x["ResultCode"])
            if k:
                r[k].append(x["MkId"])
        return vid, r

    from concurrent.futures import ThreadPoolExecutor
    done = 0
    with ThreadPoolExecutor(4) as ex:
        for vid, r in ex.map(one, todo):
            res[vid] = r
            done += 1
            if done % 200 == 0:
                print(f"  {done}/{len(todo)}")
                json.dump({"bills": old.get("bills", []), "votes": main_votes, "res": res},
                          open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    out = {"bills": [[b["Id"], b["KnessetNum"], " ".join((b["Name"] or "").split()), b["SubTypeID"],
                      b.get("CommitteeID"), b["StatusID"]] for b in bills],
           "votes": main_votes, "res": res}
    json.dump(out, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {OUT}: {len(bills)} bills, {len(res)} votes with results")


if __name__ == "__main__":
    main()

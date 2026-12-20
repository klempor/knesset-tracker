"""Committee attendance – the method used by civic watchdogs such as Shakuf:
every committee protocol opens with a 'נכחו' list of the MKs who attended. We read only the
start of each protocol (HTTP Range request), extract the names and match them to MKs.

Incremental: sessions already parsed are kept in data/cache/attendance.json, so a daily run
only downloads the new protocols.

Run:  python pipeline/fetch_attendance.py
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import (odata_all, odata_sync, protocol_head_text, extract_attendees,  # noqa: E402
                         NameMatcher)

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "cache", "attendance.json")


def main():
    cache = {"sessions": {}, "att": {}, "unmatched": {}}
    if os.path.exists(OUT):
        cache = json.load(open(OUT))
    sessions = odata_sync("att_sessions", "KNS_CommitteeSession", "KnessetNum ge 25",
                         "Id,CommitteeID,StartDate,KnessetNum")
    for s in sessions:
        cache["sessions"][str(s["Id"])] = [s["CommitteeID"], (s["StartDate"] or "")[:10], s["KnessetNum"]]
    min_id = min(s["Id"] for s in sessions)
    docs = odata_sync("att_docs", "KNS_DocumentCommitteeSession",
                     f"CommitteeSessionID ge {min_id} and GroupTypeID eq 23",
                     "CommitteeSessionID,FilePath")
    todo = [d for d in docs if str(d["CommitteeSessionID"]) not in cache["att"]
            and str(d["CommitteeSessionID"]) in cache["sessions"]]
    print(f"{len(docs)} protocols, {len(todo)} new")

    mk_ids = {r["PersonID"] for r in odata_all("KNS_PersonToPosition", "KnessetNum ge 25 and (PositionID eq 43 or PositionID eq 61)", "PersonID")}
    # only the people who were MKs: the full person table is tens of thousands of rows
    persons = []
    ids = sorted(x for x in mk_ids if x)
    for i in range(0, len(ids), 15):
        persons += odata_all("KNS_Person", " or ".join(f"Id eq {x}" for x in ids[i:i + 15]), "Id,FirstName,LastName")
    matcher = NameMatcher(persons, mk_ids)
    print(f"{len(persons)} MKs to match")

    def save():
        json.dump(cache, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))

    def one(d):
        url = d["FilePath"].replace("//", "/").replace("https:/", "https://")
        try:
            names = None
            for n in (24000, 90000):
                t = protocol_head_text(url, n)
                names = extract_attendees(t) if t else None
                if names is not None:
                    break
            return d["CommitteeSessionID"], names
        except Exception as e:  # a missing file should not stop the run
            print("skip", url, e)
            return d["CommitteeSessionID"], None

    with ThreadPoolExecutor(2) as ex:
        for i, (sid, names) in enumerate(ex.map(one, todo), 1):
            if i % 250 == 0:  # progress, and a checkpoint so an interrupted run is not lost
                print(f"{i}/{len(todo)}", flush=True)
                save()
            if names is None:
                continue
            ids = []
            for n in names:
                m = matcher.match(n)
                if m:
                    ids.append(m)
                else:
                    cache["unmatched"][n] = cache["unmatched"].get(n, 0) + 1
            cache["att"][str(sid)] = sorted(set(ids))
    save()
    print("parsed sessions:", len(cache["att"]))


if __name__ == "__main__":
    main()

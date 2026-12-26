"""Who filed each bill, also after the Knesset took them off it.

A member who becomes a minister (or a deputy, or leaves the Knesset) is removed from KNS_BillInitiator:
the bill goes on without them, and those left are numbered again, so the second initiator becomes the
first. The work was still theirs, so here they are put back and everyone gets their first place again.
KNS_BillHistoryInitiator says who was removed and why, but not what their place was. That is known
from our own list (data/cache/bills.json) as it was before, which every run carries on. Bills that we
never saw whole (the 25th Knesset, before this site) stay as the Knesset gives them.
Someone who withdrew from a bill is not put back.
"""
import json
import os

from knesset_api import odata_all, odata_sync

SAVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cache", "bills.json")
LEFT = {1200, 1201, 1202, 1206}   # made a minister, made a deputy, resigned, the seat went back to another


def role(r):
    """1 first initiator, 2 co-initiator, 3 joined later"""
    return 3 if not r["IsInitiator"] else 1 if r.get("Ordinal") == 1 else 2


def as_row(n):
    return {"IsInitiator": n != 3, "Ordinal": n if n < 3 else None}


def restore(rows, gone, saved):
    """rows: the initiators now. gone: {(bill, person)} removed on leaving. saved: {bill: {person: role}} before."""
    back = {(b, p) for b, p in gone if p in saved.get(b, {})}
    bills = {b for b, _ in back}
    # a bill whose first initiator left is sometimes handed to another member, who is then listed as the
    # first. They took it over, they did not file it: they count as a co-initiator
    filed_by = {b: p for b, p in back if saved[b][p] == 1}

    def place(b, p, r):
        return 2 if r == 1 and filed_by.get(b, p) != p else r

    out, seen = [], set()
    for r in rows:
        k = (r["BillID"], r["PersonID"])
        seen.add(k)
        if k[0] in bills:
            r = {**r, **as_row(place(*k, saved.get(k[0], {}).get(k[1]) or role(r)))}
        out.append(r)
    for b, p in sorted(back - seen):
        out.append({"BillID": b, "PersonID": p, **as_row(saved[b][p])})
    return out


def initiators(name, bills):
    """Every initiator of these bills ({id: row with KnessetNum}), with those who left put back."""
    rows = odata_sync(name, "KNS_BillInitiator", f"BillID ge {min(bills)}", "BillID,PersonID,IsInitiator,Ordinal", workers=6)
    saved = {}
    if os.path.exists(SAVED):
        for p, L in json.load(open(SAVED, encoding="utf-8"))["people"].items():
            for b, r in L:
                saved.setdefault(b, {})[int(p)] = r
    now = max(b["KnessetNum"] for b in bills.values())
    first = min(i for i, b in bills.items() if b["KnessetNum"] == now)
    gone = {(r["BillID"], r["PersonID"]) for r in odata_all("KNS_BillHistoryInitiator", f"BillID ge {first}", "Id,BillID,PersonID,ReasonID")
            if r["ReasonID"] in LEFT and r["BillID"] in bills}
    out = restore(rows, gone, saved)
    print(f"  put back on their bills: {len(out) - len(rows)}")
    return out

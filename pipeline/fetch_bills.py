"""Every private member's bill since the 25th Knesset, with who initiated it.

The Knesset lists, for each bill, its initiators in order (Ordinal 1 is the first initiator,
the one who wrote and filed it), the co-initiators who signed it with them, and the members who
joined it later (IsInitiator false). This keeps all three, with the bill's name and where it
stands, so each MK's page can list exactly which bills they filed, co-signed or joined.

Writes data/cache/bills.json. build.py turns it into one small file per person, site/b/<id>.json,
which the profile page loads only when it is opened.

Run:  python pipeline/fetch_bills.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import odata_all, odata_sync  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "cache", "bills.json")
PRIVATE = 54


def main():
    print("statuses…")
    status = {s["Id"]: s["Desc"] for s in odata_all("KNS_Status", "TypeID eq 2", "Id,Desc")}
    print("bills…")
    bills = odata_sync("bills_private", "KNS_Bill", f"KnessetNum ge 25 and SubTypeID eq {PRIVATE}",
                      "Id,KnessetNum,Name,StatusID,PrivateNumber,PublicationDate", workers=6)
    by = {b["Id"]: b for b in bills}
    print(f"{len(bills)} private bills; initiators…")
    rows = odata_sync("bills_initiators", "KNS_BillInitiator", f"BillID ge {min(by)}", "BillID,PersonID,IsInitiator,Ordinal", workers=6)
    people = {}
    n_init = {}
    for r in rows:
        if r["BillID"] not in by or not r.get("PersonID"):
            continue
        # 1 = first initiator, 2 = co-initiator, 3 = joined later
        role = 3 if not r["IsInitiator"] else 1 if r.get("Ordinal") == 1 else 2
        people.setdefault(str(r["PersonID"]), []).append([r["BillID"], role])
        if r["IsInitiator"]:
            n_init[r["BillID"]] = n_init.get(r["BillID"], 0) + 1
    out = {
        "status": status,
        # id -> [knesset, name, status id, private number, publication date of the law, number of initiators]
        "bills": {str(b["Id"]): [b["KnessetNum"], " ".join((b["Name"] or "").split()), b["StatusID"],
                                 b.get("PrivateNumber"), (b.get("PublicationDate") or "")[:10] or None,
                                 n_init.get(b["Id"], 0)] for b in bills},
        "people": people,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print("wrote", OUT, len(bills), "bills,", len(people), "people")


if __name__ == "__main__":
    main()

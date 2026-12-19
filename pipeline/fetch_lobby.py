"""Current MKs' official contact details, coalition/opposition side, faction colours and the
current government, from the Knesset website API. Writes data/cache/lobby.json.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import lobby, presence, site_to_person, get_json, WEBAPI  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "cache", "lobby.json")
MAP = os.path.join(ROOT, "data", "cache", "site_to_person.json")


def main():
    site = site_to_person()
    json.dump(site, open(MAP, "w"))
    L = lobby()
    P = presence()
    colors = {}
    for key in ("MkCoalitionNotPresence", "MkOpositionNotPresence"):
        for x in P.get(key, []):
            colors[x["faction_id"]] = x.get("ColorName")
    mks = []
    for m in L["mks"]:
        mks.append({
            "pid": site.get(m["MkId"]), "siteId": m["MkId"],
            "name": f'{m["Firstname"]} {m["Lastname"]}'.replace("  ", " ").strip(),
            "factionId": m["FactionId"], "faction": m["FactionName"],
            "coalition": m.get("IsCoalition"),
            "email": m.get("Email") or None, "phone": m.get("Phone") or None,
            "facebook": m.get("Facebook") or None, "twitter": m.get("Twitter") or None,
            "instagram": m.get("Instegram") or None, "youtube": m.get("Youtube") or None,
            "website": m.get("WebsiteUrl") or None,
            "color": colors.get(m["FactionId"]),
        })
    # each MK's plenum seat number, as shown on their page on the Knesset website
    for m in mks:
        try:
            c = get_json(f"{WEBAPI}MKs/GetMkDetailsContent?mkId={m['siteId']}&languageKey=he") or {}
            m["seat"] = int(c["PlenumSeatNumber"]) if str(c.get("PlenumSeatNumber") or "").isdigit() else None
        except Exception:
            m["seat"] = None
    gov = [{"pid": site.get(g["MkID"]), "siteId": g["MkID"], "name": " ".join(g["FullName"].split()), "roles": g.get("PosNames"),
            "phone": g.get("TELEPHONE"), "since": (g.get("mk_gov_hist_begin_date") or "")[:10],
            "gov": g.get("FK_GovermentKEY")}
           for g in P.get("MkGovermentList", [])]
    totals = (P.get("MkTotalSides") or [{}])[0]
    out = {"mks": mks, "government": gov, "knesset": L.get("CurrentKnesset"),
           "coalitionSeats": totals.get("TotalCoalition"), "oppositionSeats": totals.get("TotalOposition"),
           "committeeRoles": [{"pid": site.get(c["MkId"]), "committee": c["CommitteeName"], "role": c["RoleName"]}
                              for c in L.get("committeePresences", [])]}
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=0)
    print("lobby:", len(mks), "MKs,", len(gov), "government members")


if __name__ == "__main__":
    main()

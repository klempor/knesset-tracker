"""Brings a new copy of the Knesset's list of lobbyists (see lobby_registry.js) into data/lobbyists.json.

Nothing is forgotten: someone who is no longer on the list stays in the file with the date on which they were
found missing ("left"), and a client that was dropped stays with "until". So with every copy the file also
becomes a history of who represented whom. The Knesset itself shows only the present.

Run:  python pipeline/lobby_registry.py lobbyists-2027-02-01.json [date]
      python pipeline/protocols.py --all && python pipeline/lobbyists.py --scan      looks at the sessions again
"""
import json
import os
import re
import sys
from datetime import date

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "lobbyists.json")
SOURCE = "https://main.knesset.gov.il/About/Lobbyist/Pages/Lobbyist.aspx"
ALONE = "שדלן עצמאי"
# one firm that is written in two ways (the same clients, and the same number with a digit missing)
SAME_FIRM = {"פישר ושות'": "משרד עורכי דין פישר בכר חן וול אוריון ושות'",
             "משרד עורכי דין -פישר בכר חן וול אוריון ושות'": "משרד עורכי דין פישר בכר חן וול אוריון ושות'"}
SAME_PARTY = {"ליכוד": "הליכוד", "המילאומניקים": "המילואימניקים"}


def tidy(s):
    return re.sub(r"\s+", " ", (s or "").replace("''", '"').replace("׳", "'")).strip(" -")


def client(s):
    m = re.match(r"(.*?)\s*-\s*ייצוג (קבוע|זמני)$", s.strip())
    return (tidy(m[1]), m[2] == "זמני") if m else (tidy(s), False)


def one(x):
    firm = tidy(x["firm"])
    C = {}
    for n, temp in map(client, x["clients"]):
        C[n] = C.get(n, True) and temp   # listed twice: the permanent one counts
    corp = x.get("corp")
    return {"id": int(x["id"]), "name": tidy(x["name"]), "firm": None if firm in ("", ALONE) else SAME_FIRM.get(firm, firm),
            "corp": corp if corp and re.fullmatch(r"5\d{8}", corp) else None,
            "party": None if x["party"] in (None, "", "לא") else SAME_PARTY.get(tidy(x["party"]), tidy(x["party"])),
            "permit": x["permit"], "clients": [{"name": n, **({"temp": True} if t else {})} for n, t in C.items()]}


def merge(old, new, day):
    was = {x["id"]: x for x in old.get("lobbyists", [])}
    out = []
    for x in new:
        w = was.pop(x["id"], None)
        x["since"] = w.get("since", day) if w else day
        if w:
            now = {c["name"] for c in x["clients"]}
            gone = [c for c in w.get("past", []) if c["name"] not in now] + [{"name": c["name"], "until": day} for c in w["clients"] if c["name"] not in now]
            if gone:
                x["past"] = gone
        out.append(x)
    for w in was.values():
        out.append({**w, "left": w.get("left", day)})
    return {"source": SOURCE, "fetched": day, "lobbyists": sorted(out, key=lambda x: x["id"])}


def main():
    raw = json.load(open(sys.argv[1], encoding="utf-8"))
    m = re.search(r"\d{4}-\d\d-\d\d", " ".join(sys.argv[2:]) or os.path.basename(sys.argv[1]))
    old = json.load(open(PATH, encoding="utf-8")) if os.path.exists(PATH) else {}
    here = sum(not x.get("left") for x in old.get("lobbyists", []))
    if len(raw) < .6 * here or not all(x["clients"] for x in raw):
        sys.exit(f"only {len(raw)} lobbyists (the last copy had {here}), or some without clients: this copy is not whole, nothing was changed")
    J = merge(old, [one(x) for x in raw], m[0] if m else date.today().isoformat())
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(J, f, ensure_ascii=False, indent=1)
    L = J["lobbyists"]
    print(len(raw), "on the list,", sum(x["since"] == J["fetched"] for x in L), "new,", sum(x.get("left") == J["fetched"] for x in L), "left")


if __name__ == "__main__":
    main()

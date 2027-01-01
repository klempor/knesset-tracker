"""The last step before the site is published: refuse a broken site.

A daily run once published a data.json with git conflict markers in it (two pushes met, the
rebase stopped half way, and the files were uploaded as they were): the site loaded with no
data at all. This check fails the run instead, so the site that is live stays the last good one.

  * no conflict markers in any text file of the site;
  * every JSON file parses; data.json has people and the current Knesset;
  * every asset index.html points to exists.
"""
import json
import os
import re
import sys

SITE = os.path.join(os.path.dirname(__file__), "..", "site")
MARK = re.compile(rb"^(<{7}|={7}|>{7})( |$)", re.M)


def main():
    bad = []
    for root, _, files in os.walk(SITE):
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, SITE)
            if not f.endswith((".json", ".html", ".js", ".css", ".svg", ".xml", ".txt", ".webmanifest")):
                continue
            b = open(p, "rb").read()
            if MARK.search(b):
                bad.append(f"conflict markers: {rel}")
            if f.endswith(".json"):
                try:
                    json.loads(b)
                except ValueError as e:
                    bad.append(f"bad JSON: {rel}: {e}")
    try:
        D = json.load(open(os.path.join(SITE, "data.json")))
        if len(D.get("people", [])) < 100 or not D.get("now", {}).get("knesset"):
            bad.append("data.json: too few people or no current Knesset")
        # the parts the site loads (split_data.py) belong to this very data.json
        core = json.load(open(os.path.join(SITE, "d", "core.json")))
        more = json.load(open(os.path.join(SITE, "d", "more.json")))
        ids = [p["id"] for p in D["people"]]
        if [p["id"] for p in core["people"]] != ids or sorted(more["people"]) != sorted(map(str, ids)) \
                or core["presence"] != D["presence"] or core["generated"] != D["generated"]:
            bad.append("d/: does not match data.json, run pipeline/split_data.py")
        if json.load(open(os.path.join(SITE, "d", "expenses.json"))) != {str(p["id"]): p["expenses"] for p in D["people"] if p.get("expenses")}:
            bad.append("d/expenses.json: does not match data.json, run pipeline/split_data.py")
        for p, c in zip(D["people"], core["people"]):
            rest = more["people"].get(str(p["id"]), {"k": {}})
            if any({**c["k"][k], **rest["k"][k]} != x for k, x in p["k"].items()):
                bad.append(f"d/: {p['id']} is not the same person as in data.json")
                break
            if not os.path.exists(os.path.join(SITE, "d", "p", f"{p['id']}.json")):
                bad.append(f"missing d/p/{p['id']}.json")
        # every session of a committee is in core.json or in the committee's own file
        for c, d in zip(core["now"]["committees"], D["now"]["committees"]):
            f = os.path.join(SITE, "d", "c", f"{c['id']}.json")
            old = json.load(open(f)) if c.get("older") else []
            if sorted(x["id"] for x in c["sessions"] + old) != sorted(x["id"] for x in d.get("sessions") or []):
                bad.append(f"d/c/{c['id']}.json: sessions are missing")
        # the lobbyists: a list that is whole, and nobody shown without a ground
        LB = json.load(open(os.path.join(SITE, "d", "lobbyists.json")))
        ids = {x["id"] for x in LB["l"]}
        if len(ids) < 40 or not all(x["n"] and x["c"] for x in LB["l"]):
            bad.append("d/lobbyists.json: the list of lobbyists is not whole")
        fields = [c for f in LB["fl"] for c in f[2]]
        if len(fields) != len(set(fields)) or not {c for x in LB["l"] for c in x["c"]} <= set(fields):
            bad.append("d/lobbyists.json: a client has no field, or two")
        LC = json.load(open(os.path.join(SITE, "d", "lobby_committees.json")))
        if sum(c[0] for c in LC["c"].values()) != len(LB["s"]) or set(LC["l"]) != set(map(str, ids)):
            bad.append("d/lobby_committees.json: does not match d/lobbyists.json, run pipeline/lobbyists.py")
        if any(a.get("ev") not in ("label", "client", "firm", "said", "hand") or a.get("id", LB["l"][0]["id"]) not in ids for s in LB["s"].values() for a in s["lob"]):
            bad.append("d/lobbyists.json: somebody is shown without a ground")
        # who was sent out: everybody in the tables is known, and each removal has the words it was read from
        OR = json.load(open(os.path.join(SITE, "d", "order.json")))
        mks = {p["id"] for p in D["people"]}
        if not OR or any(m[0] not in mks for x in OR.values() for m in x["mk"]):
            bad.append("d/order.json: empty, or somebody in it is not a member")
        for k, x in OR.items():
            for key, n in [(f"{k}-{m[0]}", m[1] + m[5]) for m in x["mk"] if m[1] + m[5]] + [(f"{k}-g{i // 10}", sum(g[2] + g[6] for g in x["g"][i:i + 10])) for i in range(0, len(x["g"]), 10)]:
                f = os.path.join(SITE, "d", "o", f"{key}.json")
                L = json.load(open(f)) if os.path.exists(f) else []
                L = [e for y in L for e in y] if "-g" in key else L
                if len(L) != n or not all(e.get("q") and e.get("doc") for e in L) or sum(bool(e.get("cx")) for e in L) < len(L) * .9:
                    bad.append(f"d/o/{key}.json: not the removals that were counted")
        # a session's link opens that session (session_url.py), or there is none
        day = json.load(open(os.path.join(SITE, "d", "day.json")))
        links = [(c["id"], c.get("url")) for d in day["days"].values() for c in d["cm"]]
        links += [(x["id"], x.get("url")) for c in D["now"]["committees"] for x in c.get("sessions") or []]
        wrong = [u for i, u in links if u and not re.fullmatch(rf"https://main\.knesset\.gov\.il/APPS/committees/\d+/sessions/{i}", u)]
        if wrong:
            bad.append(f"{len(wrong)} session links do not open the session, e.g. {wrong[0]}")
    except (OSError, ValueError, KeyError) as e:
        bad.append(f"data.json: {e!r}")
    html = open(os.path.join(SITE, "index.html"), encoding="utf-8").read()
    for ref in re.findall(r'(?:src|href)="((?:assets|img|og)/[^"?#]+)', html):
        if not os.path.exists(os.path.join(SITE, ref)):
            bad.append(f"missing asset: {ref}")
    if bad:
        print("The site is broken, not publishing:\n  " + "\n  ".join(bad[:30]))
        sys.exit(1)
    print("site ok")


if __name__ == "__main__":
    main()

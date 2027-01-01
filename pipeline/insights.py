"""What the votes and the bills say about how members work with each other: site/d/insights.json, and
a few lines for each person's own page (returned to split_data.py).

Everything comes from data the site already has:
  * the main plenum votes on bills (preliminary, first, third reading), by member: data/cache/votes.json;
  * the private bills and all who initiated each: data/cache/bills.json;
  * the plenum sittings, and the hour of every vote: data/cache/plenum.json (fetch_extra.py).

Definitions, also written on the page:
  against the faction   a vote for when most of the faction's voters were against, or the other way
                        round. Counted only when at least three members of the faction took a side and
                        two thirds of them were on one. Abstaining is not counted as either.
  agreement             of the votes in which both took a side, how many were on the same one.
  together on a bill    both among the initiators when it was filed (joining later is not counted).
"""
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
STAGE = {"prelim": "טרומית", "first": "קריאה ראשונה", "third": "קריאה שלישית"}
MIN_VOTES = {"25": 150, "26": 15}     # votes a member needs to be listed
MIN_BOTH = {"25": 120, "26": 15}      # votes two members need in common to be compared


def load(name, default):
    p = os.path.join(ROOT, "data", "cache", name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def faction_on(x, day):
    for f in x["factions"]:
        if (f["s"] or "") <= day and (f["e"] is None or day <= f["e"]):
            return f["name"]
    return x["faction"]


def of_knesset(k, people, V, B, bname):
    P = {p["id"]: p for p in people if k in p["k"]}
    cur = {b[0]: b for b in V["bills"]}
    first = min(x["k"][k]["mkFrom"] for x in P.values())
    last = max(x["k"][k]["mkTo"] for x in P.values())
    votes = sorted(((vid, v[0], v[1], v[2]) for vid, v in V["votes"].items() if first <= v[1] <= last), key=lambda v: (v[2], int(v[0])))
    F, A = Counter(), Counter()          # bit masks: vote number n is bit n
    took, against, cases, coh = Counter(), Counter(), {}, {}
    close = []
    for n, (vid, bill, day, st) in enumerate(votes):
        r = V["res"].get(vid)
        if not r:
            continue
        side = {p: 1 for p in r["f"]} | {p: -1 for p in r["a"]}
        for p, s in side.items():
            (F if s > 0 else A)[p] += 1 << n
        by = {}
        for p, s in side.items():
            if p in P:
                by.setdefault(faction_on(P[p]["k"][k], day), []).append((p, s))
        for f, L in by.items():
            if len(L) < 3:
                continue
            up = sum(s > 0 for _, s in L)
            most = 1 if up * 2 > len(L) else -1
            share = max(up, len(L) - up) / len(L)
            c = coh.setdefault(f, [0, 0])
            c[0] += max(up, len(L) - up)
            c[1] += len(L)
            if share < 2 / 3:
                continue
            for p, s in L:
                took[p] += 1
                if s != most:
                    against[p] += 1
                    cases.setdefault(p, []).append([day, bill, st, s])
        f_, a_ = len(r["f"]), len(r["a"])
        if f_ + a_ >= 60:
            close.append((abs(f_ - a_), -int(day.replace("-", "")), bill, day, st, f_, a_, len(r["n"])))
    name = lambda b: bname.get(b) or (cur.get(b) or [0, 0, ""])[2]
    out = {}
    lim = MIN_VOTES.get(k, 100)
    R = sorted(((against[p] / took[p], against[p], took[p], p) for p in took if took[p] >= lim and p in P), reverse=True)
    out["rebels"] = [{"p": p, "n": a, "of": t, "last": [[d, name(b), STAGE[st], s] for d, b, st, s in cases[p][-3:][::-1]]}
                     for _, a, t, p in R[:10] if a]
    out["loyal"] = sum(1 for x in R if x[1] == 0)
    out["listed"] = len(R)
    out["factions"] = sorted(([f, round(c[0] / c[1] * 100, 1), c[1]] for f, c in coh.items() if c[1] >= lim * 2), key=lambda z: z[1])
    close.sort()
    out["close"] = [{"b": name(b), "id": b, "d": d, "st": STAGE[st], "r": [f, a, n]} for _, _, b, d, st, f, a, n in close[:8]]
    out["votes"] = len(votes)

    # ---- who votes like whom
    both = MIN_BOTH.get(k, 100)
    one = {}
    ids = [p for p in took if p in P and took[p] >= lim]
    bloc = {p: P[p]["k"][k].get("mkBloc") or P[p]["k"][k].get("bloc") for p in ids}
    fac = {p: P[p]["k"][k]["faction"] for p in ids}
    for p in ids:
        best = {"other": None, "across": None}
        for q in ids:
            if q == p or fac[q] == fac[p]:
                continue
            same = (F[p] & F[q]).bit_count() + (A[p] & A[q]).bit_count()
            n = ((F[p] | A[p]) & (F[q] | A[q])).bit_count()
            if n < both:
                continue
            z = (round(same / n * 100), n, q)
            for key in ("other",) + (("across",) if bloc[q] != bloc[p] else ()):
                if best[key] is None or z > best[key]:
                    best[key] = z
        one[p] = {"n": took[p], "ag": against[p], **{key: [z[2], z[0]] for key, z in best.items() if z}}
        if cases.get(p):
            one[p]["last"] = [[d, name(b), STAGE[st], s, b] for d, b, st, s in cases[p][::-1]]     # every one, for their own page

    # ---- bills together, across the line between coalition and opposition
    who = {}
    for pid, L in B["people"].items():
        for b, role in L:
            if role in (1, 2) and B["bills"][str(b)][0] == int(k):
                who.setdefault(b, []).append(int(pid))
    side = {p: P[p]["k"][k].get("mkBloc") or P[p]["k"][k].get("bloc") for p in P}
    pair, lawp, mixed, own = Counter(), {}, Counter(), Counter()
    for b, L in who.items():
        L = [p for p in L if p in side]
        co, op = [p for p in L if side[p] == "co"], [p for p in L if side[p] == "op"]
        law = "התקבלה בקריאה שלישית" in (B["status"].get(str(B["bills"][str(b)][2])) or "")
        for p in L:
            own[p] += 1
            mixed[p] += bool(op if side[p] == "co" else co)
        for p in co:
            for q in op:
                pair[(p, q)] += 1
                if law:
                    lawp.setdefault((p, q), []).append(b)
    out["pairs"] = [{"a": a, "b": b, "n": n, "laws": len(lawp.get((a, b), [])), "ex": name(lawp[(a, b)][-1]) if lawp.get((a, b)) else None}
                    for (a, b), n in sorted(pair.items(), key=lambda z: (-z[1], z[0]))[:8] if n >= (5 if k == "25" else 3)]
    least = 40 if k == "25" else 8
    out["bridges"] = [{"p": p, "pct": round(mixed[p] / own[p] * 100), "n": mixed[p], "of": own[p]}
                      for p in sorted((p for p in own if own[p] >= least), key=lambda p: -mixed[p] / own[p])[:6]]
    for p in P:
        if own[p] >= 5:
            q = max(((n, (b if a == p else a)) for (a, b), n in pair.items() if p in (a, b)), default=None)
            one.setdefault(p, {})["mix"] = [mixed[p], own[p]] + ([q[1], q[0]] if q and q[0] >= 3 else [])
    # ---- what becomes of a private bill
    st = Counter()
    for b in who:
        st["filed"] += 1
        s = B["bills"][str(b)][5] if len(B["bills"][str(b)]) > 5 else 0
        st["law"] += "התקבלה בקריאה שלישית" in (B["status"].get(str(B["bills"][str(b)][2])) or "")
    voted = {}
    for _, b, _, s in votes:
        voted.setdefault(b, set()).add(s)
    passed = Counter()
    for vid, b, _, s in votes:
        r = V["res"].get(vid)
        if b in who and r and len(r["f"]) > len(r["a"]):
            passed[(b, s)] = 1
    out["funnel"] = [st["filed"], sum(1 for b in who if passed[(b, "prelim")]), sum(1 for b in who if passed[(b, "first")]), st["law"]]
    return out, one


def sittings(k, S):
    """How long the plenum sits, when it ends, and at which hours it votes."""
    L = [(s["start"], s["end"], s.get("n")) for s in S.get("sessions", []) if str(s["k"]) == k and s["end"] and s["end"] > s["start"]]
    if not L:
        return None
    from datetime import datetime
    hrs = lambda a, b: (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600
    # an end more than a day and a half later is a typing error at the source
    L = [(a, b, n, round(hrs(a, b), 1)) for a, b, n in L if hrs(a, b) <= 36]
    return {"n": len(L), "hours": round(sum(x[3] for x in L)), "avg": round(sum(x[3] for x in L) / len(L), 1),
            "night": sum(x[1][:10] > x[0][:10] for x in L),
            "long": [{"start": a, "end": b, "h": h} for a, b, _, h in sorted(L, key=lambda x: -x[3])[:5]],
            "hour": S.get("hours", {}).get(k)}


def build(D):
    V, B, S = load("votes.json", None), load("bills.json", None), load("plenum.json", {})
    if not V or not B:
        return None, {}
    bname = {int(b): v[1] for b, v in B["bills"].items()}
    out, per = {}, {}
    for k in sorted({k for p in D["people"] for k in p["k"]}):
        o, one = of_knesset(k, D["people"], V, B, bname)
        o["plenum"] = sittings(k, S)
        out[k] = o
        for p, x in one.items():
            per.setdefault(p, {})[k] = x
    return out, per


if __name__ == "__main__":
    D = json.load(open(os.path.join(ROOT, "site", "data.json"), encoding="utf-8"))
    nm = {p["id"]: p["name"] for p in D["people"]}
    o, per = build(D)
    for k, x in o.items():
        print("\n==", k, "votes", x["votes"], "listed", x["listed"], "never against", x["loyal"], "funnel", x["funnel"], "\nplenum", x["plenum"])
        print("rebels", [(nm[r["p"]], r["n"], r["of"]) for r in x["rebels"][:6]])
        print("factions", x["factions"])
        print("close", [(c["r"], c["st"], c["b"][:40], c["d"]) for c in x["close"][:4]])
        print("pairs", [(nm[r["a"]], nm[r["b"]], r["n"], r["laws"]) for r in x["pairs"][:5]])
        print("bridges", [(nm[r["p"]], r["pct"], r["of"]) for r in x["bridges"]])
    print(per.get(30811), "\n", per.get(30818))

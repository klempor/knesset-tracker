"""Opens the site in a real browser and checks the two things that are easy to break without noticing:

  * every page fits every screen: from a 320 px phone to a 1920 px desktop nothing scrolls sideways, no text
    is cut off or runs over other text or over a score ring, and no page throws an error;
  * the site answers while it is still loading: the menu opens the page that was pressed at once, a button
    pressed too early is carried out when the data arrives, and the first screens need only d/core.json.

Run:  pip install playwright && playwright install chromium firefox
      python tests/site_test.py            (about a minute; exits with 1 if something is wrong)
.github/workflows/test.yml runs it after every push that changes the site.
"""
import asyncio
import functools
import glob
import json
import os
import sys
import threading
from datetime import datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
WIDTHS = [320, 390, 600, 768, 1024, 1440, 1920]
AT_ONCE = 6

FIT = r"""(() => {
  const out = [], items = [], seen = new Set(), view = document.querySelector('.view:not([hidden])');
  if (!view) return ['no page is shown'];
  const hidden = e => { for (let a = e; a && a !== view; a = a.parentElement) { const s = getComputedStyle(a); if (s.clipPath !== 'none' || s.visibility === 'hidden' || s.opacity === '0') return true } return false };
  // inside a closed fold, except its own heading (a heading inside a closed fold is closed with it)
  const shut = e => { for (let d = e.closest('details'); d; d = d.parentElement.closest('details')) if (!d.open && !d.querySelector(':scope > summary')?.contains(e)) return true; return false };
  const name = e => { const c = e.closest('[class]'); return (c?.className?.baseVal ?? c?.className ?? '') + ' > ' + e.tagName.toLowerCase() };
  const walk = document.createTreeWalker(view, NodeFilter.SHOW_TEXT); let n;
  while (n = walk.nextNode()) {
    const e = n.parentElement; if (!n.data.trim() || shut(e) || e.closest('svg,script,style,.pop,select,option') || !e.getClientRects().length || hidden(e)) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    // a text shortened to two lines on purpose: what is under the cut is not on the screen
    const cut = getComputedStyle(e).webkitLineClamp !== 'none' ? e.getBoundingClientRect().bottom + 1 : 1e9, dots = getComputedStyle(e).textOverflow === 'ellipsis' ? e.getBoundingClientRect() : null;
    for (const q of r.getClientRects()) if (q.width > 1 && q.bottom <= cut) items.push({ e, l: dots ? Math.max(q.left, dots.left) : q.left, t: q.top + q.height * .18, r: dots ? Math.min(q.right, dots.right) : q.right, b: q.bottom - q.height * .18, s: n.data.trim().slice(0, 26) });
    for (let a = e; a && a !== view; a = a.parentElement) {
      const s = getComputedStyle(a); if (s.overflowX === 'visible' || !a.clientWidth) continue;
      if (/hidden|clip/.test(s.overflowX)) { const b = a.getBoundingClientRect(), t = r.getBoundingClientRect(); if ((t.right > b.right + 1.5 || t.left < b.left - 1.5) && s.textOverflow !== 'ellipsis' && !seen.has(name(a))) { seen.add(name(a)); out.push(`cut off: "${n.data.trim().slice(0, 40)}" in ${name(a)}`) } }
      break;   // a strip that scrolls (auto) shows its text when it is scrolled
    }
  }
  view.querySelectorAll('.ring').forEach(e => { if (e.getClientRects().length && !hidden(e)) { const q = e.getBoundingClientRect(); items.push({ e, l: q.left, t: q.top, r: q.right, b: q.bottom, s: 'score ' + e.textContent.trim() }) } });
  items.sort((a, b) => a.t - b.t);
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length && items[j].t < items[i].b; j++) {
    const a = items[i], b = items[j]; if (a.e === b.e || a.e.contains(b.e) || b.e.contains(a.e)) continue;
    if (Math.min(a.r, b.r) - Math.max(a.l, b.l) > 1.5 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 1.5) { const k = name(a.e) + name(b.e); if (!seen.has(k)) { seen.add(k); out.push(`"${a.s}" runs over "${b.s}" (${name(a.e)}, ${name(b.e)})`) } }
  }
  const W = document.documentElement; if (W.scrollWidth > W.clientWidth) out.push(`scrolls sideways: ${W.scrollWidth} in ${W.clientWidth}`);
  return out })()"""
READY = "!!document.querySelector('#upd')?.textContent.trim() && !document.body.matches('.waiting, .drawing')"


def lobby_pages(J):
    """The fullest pages of the lobbyists: the largest firm, the firm with the longest name, a firm of one
    person, who was seen most, one who works alone, and one who is not in the list."""
    now = [x for x in J["l"] if not x.get("left")]
    F, met = {}, {}
    for x in now:
        if x.get("f"):
            F.setdefault(x["f"], []).append(x)
    for s in J["s"].values():
        for y in s["lob"]:
            k = y.get("id") or y.get("as") or y["n"]
            met[k] = met.get(k, 0) + 1
    ids = {x["id"] for x in now}
    big = max(F, key=lambda f: len(F[f]))
    L = [big, max(F, key=len), next((f for f in F if len(F[f]) == 1), big), max((k for k in met if k in ids), key=met.get, default=None),
         next((x["id"] for x in now if not x.get("f")), None), max((k for k in met if isinstance(k, str)), key=met.get, default=None)]
    return list(dict.fromkeys(x for x in L if x is not None))


def pages(D):
    """One page of every kind, with the longest names and the fullest lists, in both Knessets."""
    now, old = D["now"]["knesset"], str(int(D["now"]["knesset"]) - 1)
    P = [p for p in D["people"] if now in p["k"]]
    both = [p for p in P if old in p["k"]]
    long_ = max(P, key=lambda p: len(p["name"]))["id"]
    full = max(both, key=lambda p: len(p["k"][old].get("cmtList") or []))["id"]
    minister = next((p["id"] for p in both if p["k"][old].get("minister")), full)
    party = max(D["now"]["factions"], key=lambda f: len(f["name"]))["name"]
    past = max((p for p in D["parties"] if p["k"] == old), key=lambda p: len(p["members"]))["name"]
    cmt = next((c["id"] for c in D["now"].get("committees") or [] if c.get("members")), None)
    a = ["home", "plenum", "mks", "parties", "government", "rankings-score", "rankings-minister", "rankings-exp", "committees",
         "schedule", "schedule-week", "insights", "press", "method", "lobbyists", "lobbyists-clients", f"mk-{long_}", f"mk-{full}", f"compare-{full}-{minister}", f"party-{now}-{party}"]
    if cmt:
        a.append(f"committee-{cmt}")
    f = os.path.join(SITE, "d", "s", "index.json")
    have = set(json.load(open(f))["ids"]) if os.path.exists(f) else set()
    a += [f"committee-{c['id']}" for c in D["now"]["committees"] if c["id"] != cmt and any(s["id"] in have for s in c.get("sessions") or [])][:1]
    LB = json.load(open(os.path.join(SITE, "d", "lobbyists.json"), encoding="utf-8"))
    met = {}
    for s in LB["s"].values():
        for x in s["lob"]:
            met[x.get("id")] = met.get(x.get("id"), 0) + ("id" in x)
        if s["k"] == now and f"committee-{s['ci']}" not in a:
            a.append(f"committee-{s['ci']}")
    a += [f"lobbyists-{quote(str(x))}" for x in lobby_pages(LB)]
    J = json.load(open(os.path.join(SITE, "d", "day.json"), encoding="utf-8"))["days"]
    if J:
        a.append("schedule-" + max(J, key=lambda d: len(J[d]["cm"]) + 3 * len(J[d]["pl"])))
    b = ["home", "plenum", "mks", "parties", "government", "rankings-minister", "insights", f"mk-{minister}", f"party-{old}-{past}"]
    return [f"#k{now}/{h}" for h in a] + [f"#k{old}/{h}" for h in b]


async def ready(pg, ms=15000):
    for _ in range(ms // 100):
        if await pg.evaluate(READY):
            return True
        await pg.wait_for_timeout(100)
    return False


async def fits(br, base, routes, bad):
    sem = asyncio.Semaphore(AT_ONCE)

    async def one(w, h):
        async with sem:
            pg = await br.new_page(viewport={"width": w, "height": 900}, reduced_motion="reduce")
            errs = []
            pg.on("pageerror", lambda e: errs.append(f"error: {str(e)[:160]}"))
            await pg.route("**/WebSiteApi/**", lambda r: r.abort())
            await pg.goto(base + h)
            if not await ready(pg):
                errs.append("the data did not load")
            for _ in range(40):   # the parts that come after the page itself
                if not await pg.evaluate("[...document.querySelectorAll('.kday:empty,.insg:empty,#lbBody:empty')].some(e => e.offsetParent)"):
                    break
                await pg.wait_for_timeout(100)
            await pg.evaluate("document.querySelectorAll('.view:not([hidden]) details:not(.morenav)').forEach(d => { d.open = true })")
            await pg.wait_for_timeout(900)
            errs += await pg.evaluate(FIT)
            await pg.close()
            bad.extend(f"{w}px {h}: {x}" for x in errs)

    await asyncio.gather(*[one(w, h) for w in WIDTHS for h in routes])


async def answers(br, base, D, bad):
    """The first data is held back for a moment, as on a slow line."""
    def ok(name, cond):
        if not cond:
            bad.append("while loading: " + name)

    for w in (390, 1440):
        pg = await br.new_page(viewport={"width": w, "height": 860})
        go = asyncio.Event()

        async def hold(r):
            await go.wait()
            await r.continue_()
        await pg.route("**/WebSiteApi/**", lambda r: r.abort())
        await pg.route("**/d/core.json*", hold)
        await pg.goto(base + "#home", wait_until="commit")
        for _ in range(100):   # (wait_for_function polls with eval, which the site's own security policy blocks)
            if await pg.evaluate("!!(window.SHELL && SHELL.menus)"):
                break
            await pg.wait_for_timeout(100)
        await pg.evaluate("[...document.querySelectorAll('a[data-r=plenum]')].find(a => a.offsetParent).click()")
        await pg.wait_for_timeout(150)
        s = await pg.evaluate("({ v: !document.querySelector('#v-plenum').hidden, h: document.querySelector('#v-home').hidden, w: !document.querySelector('#wait').hidden })")
        ok(f"{w}px the menu opens the page at once and says the data is coming", s["v"] and s["h"] and s["w"])
        await pg.evaluate("document.querySelector('.modes [data-m=vote]').click()")
        ok(f"{w}px an early press is shown as taken", await pg.evaluate("document.querySelector('.modes [data-m=vote]').classList.contains('pend')"))
        if w < 700:
            await pg.click("#tabMore")
            ok("the phone menu opens before the data", await pg.evaluate("!!document.querySelector('.menusheet')"))
            await pg.evaluate("document.querySelector('.menusheet .close').click()")
        go.set()
        ok(f"{w}px the data arrives", await ready(pg))
        await pg.wait_for_timeout(300)
        s = await pg.evaluate("({ on: document.querySelector('.modes [data-m=vote]').getAttribute('aria-pressed'), p: document.querySelectorAll('.pend').length, w: document.querySelector('#wait').hidden, n: document.querySelectorAll('#plenum .st').length })")
        ok(f"{w}px the early press is carried out", s["on"] == "true" and s["p"] == 0 and s["w"] and s["n"] > 100)
        await pg.close()

    # with all the data here, a press still changes the page before the new one is built
    pg = await br.new_page(viewport={"width": 390, "height": 860})
    await pg.route("**/WebSiteApi/**", lambda r: r.abort())
    await pg.goto(base + "#home")
    await ready(pg)
    c = await pg.context.new_cdp_session(pg)
    await c.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    for v in ("plenum", "government", "rankings"):
        s = await pg.evaluate("v => new Promise(f => { [...document.querySelectorAll(`a[data-r=${v}]`)].find(a => a.offsetParent).click(); addEventListener('hashchange', () => setTimeout(() => f([!document.querySelector('#v-' + v).hidden, document.body.classList.contains('drawing')])), { once: true }) })", v)
        ok(f"a press goes to {v} before it is built", s == [True, True])
        await pg.wait_for_timeout(1500)
        ok(f"{v} is built after the press", await pg.evaluate("v => !document.body.classList.contains('drawing') && document.querySelector('#v-' + v).textContent.length > 900", v))
    await pg.close()

    # without the rest of the data the sitting Knesset still works
    pg = await br.new_page(viewport={"width": 390, "height": 860})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
    await pg.route("**/WebSiteApi/**", lambda r: r.abort())
    await pg.route("**/d/more.json*", lambda r: r.abort())
    now = D["now"]["knesset"]
    few = next((p["id"] for p in D["people"] if now in p["k"] and p["k"][now]["cmt"]["rate"] is None and p["k"][now]["cmt"]["expected"]), None)
    some = few or D["now"]["members"][0]["pid"]
    for h, q in (("home", "#gates .gate"), ("plenum", "#plenum .st"), ("mks", "#mgrid .pc"), ("government", "#govGrid .minc"), ("rankings", "#rankList .rl-row"), (f"mk-{some}", "#mkBody .gauge")):
        await pg.goto(base + "#" + h)
        for _ in range(50):
            await pg.wait_for_timeout(100)
            full = await pg.evaluate("q => [...document.querySelectorAll(q)].filter(e => e.getClientRects().length).length > 3", q)
            if full:
                break
        ok(f"{h} opens with the first data only", full)
        if h == "home":
            await pg.wait_for_timeout(500)
            n = await pg.evaluate("performance.getEntriesByType('resource').filter(r => /img\\//.test(r.name)).length")
            ok(f"the home page asks for {n} pictures, the faces should come as one", n < 40)
    if few:
        t = await pg.evaluate("[...document.querySelectorAll('#mkBody .gauge')].map(e => e.textContent).find(t => /הוועדות ש/.test(t)) || ''")
        ok("committee attendance shows a share also after a few sessions", "%" in t and "—" not in t)
    ok("no errors: " + "; ".join(errs), not errs)
    await pg.close()


async def agenda(br, base, bad):
    """The day's agenda at three moments of a real sitting: before it, in the middle and after."""
    J = json.load(open(os.path.join(SITE, "d", "day.json"), encoding="utf-8"))["days"]
    s = next((p for d in J.values() for p in d["pl"] if p["end"] and len(p["items"]) > 2), None)
    if not s:
        return   # a recess: no sitting in these weeks
    t0, t1 = (datetime.fromisoformat(s[k]).replace(tzinfo=ZoneInfo("Asia/Jerusalem")) for k in ("start", "end"))
    now = s["items"][1]
    for name, t, speaks, state in (("before", t0 - timedelta(hours=1), False, "before"), ("during", t0 + (t1 - t0) / 2, True, "on"), ("after", t1 + timedelta(minutes=30), False, "over")):
        cx = await br.new_context(viewport={"width": 390, "height": 900}, timezone_id="America/New_York")   # a visitor abroad
        pg = await cx.new_page()
        await pg.clock.set_fixed_time(t)
        body = {"speaker1Name": "פלוני אלמוני" if speaks else "", "speaker1Faction": "", "currentSubject": now["n"] if speaks else ""}
        await pg.route("**/WebSiteApi/**", lambda r, _q, b=body: r.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps(b)) if "Speakers" in r.request.url else r.abort())
        await pg.goto(base + f"#schedule-{s['start'][:10]}")
        r = None
        for _ in range(60):
            await pg.wait_for_timeout(100)
            r = await pg.evaluate("(e => e && ({ c: e.className, on: e.querySelector('.x-ag .on p')?.textContent, done: e.querySelectorAll('.x-ag .done').length, now: document.querySelector('#schBox .lanes em b')?.textContent }))(document.querySelector('#schBox .sit'))")
            if r:
                break
        if not r or state not in r["c"].split():
            bad.append(f"agenda {name} a sitting: shows {r}")
        elif speaks and (r["on"] != now["n"] or r["done"] < 1):
            bad.append(f"agenda during a sitting: the item on the board is not marked: {r}")
        elif t.strftime("%H:%M") not in (r["now"] or "") and t.date() == t0.date():
            bad.append(f"agenda {name}: the clock is not Israel's: {r['now']}")
        # the Knesset page has only the gist of it
        await pg.goto(base + "#plenum")
        await pg.wait_for_selector('#sec-day a[href^="#schedule"]', timeout=15000)
        await pg.wait_for_timeout(700)
        g = await pg.evaluate("(e => ({ t: e?.innerText || '', on: e?.querySelector('.brf li.on')?.textContent, li: e?.querySelectorAll('li').length, a: !!e?.querySelector('a[href^=\"#schedule\"]') }))(document.querySelector('#sec-day'))")
        if not g["a"] or g["li"] > 6 or (speaks and now["n"] != g["on"]) or (state == "before" and s["start"][11:] not in g["t"]):
            bad.append(f"the gist on the Knesset page {name} a sitting: {g}")
        await cx.close()


async def summaries(br, base, D, bad, width=390):
    """What happened in a session opens where the session is, with its figures and speakers, links the protocol,
    and nothing in it sticks out of its box."""
    f = os.path.join(SITE, "d", "s", "index.json")
    if not os.path.exists(f):
        return
    have = set(json.load(open(f))["ids"])
    c = next(((c["id"], s["id"]) for c in D["now"]["committees"] for s in (c.get("sessions") or [])[:20] if s["id"] in have), None)
    if not c:
        return
    pg = await br.new_page(viewport={"width": width, "height": 900})
    await pg.route("**/WebSiteApi/**", lambda r: r.abort())
    await pg.goto(f"{base}#committee-{c[0]}")
    await ready(pg)
    r = None
    for _ in range(50):
        await pg.wait_for_timeout(100)
        await pg.evaluate("id => { const d = document.querySelector(`[data-sid=\"${id}\"] .smyd`); if (d) d.open = true; else if (!document.querySelector(`[data-sid=\"${id}\"]`)) [...document.querySelectorAll('.schedbox .morebtn')].pop()?.click() }", c[1])
        r = await pg.evaluate("id => { const b = document.querySelector(`[data-sid=\"${id}\"] .smy`); return b && b.querySelector('.sst') ? { t: b.textContent, a: !!b.querySelector('.smy-n a'), n: b.querySelectorAll('.says li').length, w: b.clientWidth } : null }", c[1])
        if r:
            break
    if not r or not r["n"] or not r["a"] or r["w"] < 240:
        bad.append(f"the summary of session {c[1]} does not open as it should: {str(r)[:120]}")
    # the last ones are also near the top, before the members' cards
    for _ in range(50):
        await pg.evaluate("() => { const d = document.querySelector('.told details'); if (d) d.open = true }")
        await pg.wait_for_timeout(100)
        top = await pg.evaluate("""() => { const t = document.querySelector('.told'), m = document.querySelector('#cmtBody .mgrid') || document.querySelector('.schedbox');
          return !!t && !!t.querySelector('.sst') && t.getBoundingClientRect().top < m.getBoundingClientRect().top }""")
        if top:
            break
    if not top:
        bad.append(f"{br.browser_type.name} at {width}: the last summaries of committee {c[0]} are not at the top of its page")
    out = await pg.evaluate("""() => [...document.querySelectorAll('.smy')].flatMap(b => { b.querySelectorAll('details').forEach(d => d.open = true); const r = b.getBoundingClientRect();
      return [...b.querySelectorAll('*')].filter(e => { const q = e.getBoundingClientRect(); return q.width && (q.left < r.left - 1 || q.right > r.right + 1) }).map(e => e.className || e.tagName) })""")
    if out:
        bad.append(f"{br.browser_type.name} at {width}: {len(out)} parts of the summary of session {c[1]} stick out of it: {sorted(set(map(str, out)))[:4]}")
    await pg.close()


async def lobbyists(br, base, bad):
    """The firms stand by the number of their lobbyists, each has a page with all that is known of it, a client leads to who
    represents them, and a session says who was there."""
    J = json.load(open(os.path.join(SITE, "d", "lobbyists.json"), encoding="utf-8"))
    now = [x for x in J["l"] if not x.get("left")]
    pg = await br.new_page(viewport={"width": 390, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
    await pg.route("**/WebSiteApi/**", lambda r: r.abort())

    async def until(js, arg=None):
        for _ in range(60):
            r = await pg.evaluate(js, arg)
            if r:
                return r
            await pg.wait_for_timeout(100)

    await pg.goto(base + "#lobbyists")
    await until("() => document.querySelectorAll('.lbf').length")
    n = await pg.evaluate("() => [...document.querySelectorAll('.lbf .lbno b')].map(e => +e.textContent)")
    if n != sorted(n, reverse=True) or sum(n) != sum(bool(x.get("f")) for x in now):
        bad.append(f"the firms of lobbyists are not in order, or some are missing: {n}")
    if await pg.evaluate("() => !!document.querySelector('#lbBody :is(.lbv, q)')"):
        bad.append("the list of lobbyists shows sessions or quotes")
    F = {}
    for x in now:
        if x.get("f"):
            F.setdefault(x["f"], []).append(x)

    # a press on a firm opens a page of its own, with its people, its clients and its sessions from the newest
    big = await pg.evaluate("() => { const a = document.querySelector('.lbf'); a.click(); return a.querySelector('.lbx b').textContent }")
    await until("n => document.querySelector('.lbhd h1')?.textContent === n", big)
    t = await pg.evaluate("() => document.querySelector('#lbBody').textContent")
    lost = [w for x in F[big] for w in [x["n"], *x["c"]] if w not in t]
    if lost:
        bad.append(f"the page of {big} lacks {lost[:3]}")
    if big not in await pg.title():
        bad.append(f"the page of {big} is not named after it")
    ids = {x["id"] for x in F[big]}
    # each card says whom that person spoke for in the most sessions
    for x in F[big]:
        n = {}
        for s in J["s"].values():
            for c in {y["c"] for y in s["lob"] if y.get("id") == x["id"] and y.get("c")}:
                n[c] = n.get(c, 0) + 1
        got = await pg.evaluate("h => document.querySelector(`#lbBody .lbf[href='${h}'] .lbwho em`)?.title.replace(/: [^:]*$/, '') || null", f"#lobbyists-{x['id']}")
        if (n.get(got) != max(n.values())) if n else got:
            bad.append(f"the card of {x['n']} says {got}, and the sessions {n}")
    met = sum(any(y.get("id") in ids for y in s["lob"]) for s in J["s"].values())
    for _ in range(40):
        if not await pg.evaluate("() => { const b = document.querySelector('.lbvs + .morebtn'); b?.click(); return !!b }"):
            break
    d = await pg.evaluate("() => [...document.querySelectorAll('.lbv time')].map(e => e.dateTime)")
    if len(d) != met or d != sorted(d, reverse=True):
        bad.append(f"the page of {big} shows {len(d)} sessions of {met}, or not from the newest")
    order = await pg.evaluate("() => [document.querySelector('.lbst.s-c'), ...document.querySelectorAll('#lbBody h2')].map(e => e?.matches('h2') ? e.textContent : e && 'stats')")
    if order != ["stats", "הלקוחות", "השדלנים", "פעילות בוועדות"]:
        bad.append(f"the parts of the page of {big} are {order}")
    ids_ = {i: s for i, s in J["s"].items() if any(y.get("id") in ids for y in s["lob"])}
    most = max(sum(s["cn"] == c for s in ids_.values()) for c in {s["cn"] for s in ids_.values()})
    if (got := await pg.evaluate("() => +document.querySelector('.lbst.s-c li b').textContent")) != most:
        bad.append(f"the committee {big} came to most shows {got} sessions of {most}")
    f = await pg.evaluate("() => { const b = document.querySelectorAll('.lbst.s-c button')[1]; if (!b) return null; b.click(); return [b.dataset.c, +b.querySelector('b').textContent] }")
    if f:
        for _ in range(40):
            if not await pg.evaluate("() => { const b = document.querySelector('.lbvs + .morebtn'); b?.click(); return !!b }"):
                break
        c = await pg.evaluate("() => [...document.querySelectorAll('.lbv > summary small')].map(e => e.textContent)")
        if len(c) != f[1] or not all(f[0] in x for x in c):
            bad.append(f"the choice of {f[0]} on the page of {big} shows {len(c)} sessions of {f[1]}")

    # a search survives the way to a page and back
    c = min((c for x in now for c in x["c"]), key=lambda c: (sum(c in x["c"] for x in now), -len(c)))
    who = next(x for x in now if c in x["c"])
    await pg.goto(base + "#home")
    await pg.goto(base + "#lobbyists")
    await until("() => document.querySelectorAll('.lbf').length")
    await pg.fill("#lbQ", c)
    await pg.wait_for_timeout(500)
    if (who.get("f") or who["n"]) not in await pg.evaluate("() => document.querySelector('#lbList').textContent"):
        bad.append(f"a search for the client {c} does not lead to {who['n']}")
    await pg.evaluate("() => document.querySelector('#lbList .lbf').click()")
    await until("() => document.querySelector('.lbhd')")
    await pg.go_back()
    if not await until("c => document.querySelector('#lbQ')?.value && document.querySelectorAll('#lbList .lbf').length < 6", c):
        bad.append("the search among the lobbyists is lost on the way back")
    await pg.goto(base + "#home")
    await pg.goto(base + "#lobbyists")
    if not await until("() => document.querySelector('#lbQ')?.value === '' && document.querySelectorAll('#lbList .lbf').length > 30"):
        bad.append("an old search among the lobbyists is still there on a new visit")

    # a search for a person finds the person, and leads to their page
    p_ = next(x for x in F[big] if big not in x["n"])
    await pg.fill("#lbQ", p_["n"])
    await pg.wait_for_timeout(400)
    if (got := await pg.evaluate("() => [...document.querySelectorAll('#lbList .lbf')].map(a => a.getAttribute('href'))")) != [f"#lobbyists-{p_['id']}"]:
        bad.append(f"a search for {p_['n']} finds {got}")

    # every address opens the page it names
    for x in lobby_pages(J):
        await pg.goto(f"{base}#lobbyists-{quote(str(x))}")
        m = next((y for y in now if y["id"] == x), None)
        name = m["n"] if m else x
        if not await until("n => document.querySelector('.lbhd h1')?.textContent === n", name):
            bad.append(f"the address of {x} does not open the page of {name}")
    s = next(((i, s) for i, s in J["s"].items() if os.path.exists(os.path.join(SITE, "d", "s", f"{i}.json"))), None)
    if s:
        await pg.goto(f"{base}#committee-{s[1]['ci']}")
        t = await until("""id => { const d = document.querySelector(`[data-sid="${id}"] .smyd`); if (d) d.open = true; else document.querySelector('.schedbox .sched:last-of-type + .morebtn')?.click(); return d?.querySelector('.smy .lbsl')?.textContent }""", s[0])
        if not t or s[1]["lob"][0]["n"] not in t:
            bad.append(f"session {s[0]} does not show its lobbyists: {str(t)[:80]}")
        if not await until("() => document.querySelector('#cmtBody .lbcm li')?.textContent"):
            bad.append(f"committee {s[1]['ci']} does not show its lobbyists")
    if errs:
        bad.append(f"the lobbyists' page: {errs}")
    await pg.close()


async def long_lists(br, base, D, bad):
    """A long list shows its beginning, and its button brings the rest, all of it and nothing twice."""
    now, old = D["now"]["knesset"], str(int(D["now"]["knesset"]) - 1)
    big = max(D["now"]["committees"], key=lambda c: len(c.get("sessions") or []))
    seats = len({m["pid"] for m in D["now"]["members"]})
    for h, q, total in ((f"#k{now}/mks", "#mgrid .pc", seats), (f"#k{now}/rankings-score", "#rankList .rl-row", None),
                        (f"#k{old}/committees", "#cgrid .ccard", len((D.get("pastCommittees") or {}).get(old) or [])),
                        (f"#k{now}/committee-{big['id']}", ".schedbox [data-sid]", len(big.get("sessions") or []))):
        pg = await br.new_page(viewport={"width": 390, "height": 900})
        await pg.route("**/WebSiteApi/**", lambda r: r.abort())
        await pg.goto(base + h)
        await ready(pg)
        await pg.wait_for_timeout(1500)
        count = "q => { const L = [...document.querySelectorAll(q)]; return [L.length, new Set(L.map(e => e.dataset.sid || e.getAttribute('href'))).size] }"
        first = (await pg.evaluate(count, q))[0]
        for _ in range(60):
            if not await pg.evaluate("() => { const b = document.querySelector('.view:not([hidden]) .morebtn'); if (b && !b.disabled) b.click(); return !!b }"):
                break
            await pg.wait_for_timeout(150)
        n, own = await pg.evaluate(count, q)
        if n != own or n < first or first > 40 or (total is not None and n != total):
            bad.append(f"{h}: the list begins with {first} and ends with {n} ({own} different), of {total}")
        await pg.close()


async def rankings(br, base, D, bad):
    """A filter leaves the reader where they are; the office expenses are of the chosen Knesset; the same laws since the
    same day give the same rate."""
    for w in (1440, 390):
        pg = await br.new_page(viewport={"width": w, "height": 700})
        await pg.goto(base + "#rankings-queries")
        await pg.wait_for_selector("#rankTabs button")
        await pg.wait_for_timeout(500)
        top = "s => document.querySelector(s).getBoundingClientRect().top"
        for box, b in (("#rankTabs", "laws"), ("#rankTabs", "exp"), ("#rankTabs", "vote"), ("#rankK", None), ("#rankK", None)):
            sel = f'{box} [data-r="{b}"]' if b else f'{box} button[aria-pressed="false"]'
            await pg.evaluate("s => scrollBy(0, document.querySelector(s).getBoundingClientRect().top - 150)", box)
            was = await pg.evaluate(top, box)
            await pg.click(sel)
            await pg.wait_for_timeout(700)
            now = await pg.evaluate(top, box)
            if abs(now - was) > 4:
                bad.append(f"rankings at {w}: {sel} moved the page by {now - was:.0f}px")
        await pg.goto(base + "#k26/rankings-laws")
        await pg.wait_for_selector(".rl-row")
        rate = await pg.evaluate("Object.fromEntries([...document.querySelectorAll('.rl-row')].map(r => [r.querySelector('b').textContent, r.querySelector('.val small').textContent]))")
        same = {}
        for p in D["people"]:
            x = p["k"].get("26") or {}
            if p["name"] in rate and x.get("track") == "mk":
                same.setdefault((x["mkFrom"], x["bills"]["law"]), set()).add(rate[p["name"]])
        for k, v in same.items():
            if len(v) > 1:
                bad.append(f"rankings: {k[1]} laws since {k[0]} shown as different rates: {sorted(v)}")
        if not any(y[:4] >= "2027" for y in D["expenseYears"]):
            await pg.goto(base + "#k26/rankings-exp")
            await pg.wait_for_selector(".rnone a")
            if await pg.query_selector(".rl-row"):
                bad.append("rankings: expenses of the last Knesset shown as the 26th's")
            await pg.click(".rnone a")
            await pg.wait_for_selector(".rl-row")
        await pg.close()


async def quick_cards(br, base, D, bad):
    """The card over a seat of someone without a score yet: why, and the whole score of the last Knesset if there was one."""
    now = D["now"]["knesset"]
    seated = {m["pid"] for m in D["now"]["members"]}
    L = [p for p in D["people"] if p["id"] in seated and now in p["k"] and p["k"][now].get("score") is None]
    pg = await br.new_page(viewport={"width": 1280, "height": 900})
    await pg.route("**/WebSiteApi/**", lambda r: r.abort())
    await pg.route("**/d/more.json*", lambda r: r.abort())   # it arrives later; the card must not wait for it
    await pg.goto(f"{base}#k{now}/plenum")
    await ready(pg)
    await pg.wait_for_timeout(800)
    for p in L:
        old = [k for k, x in p["k"].items() if k < now and x.get("score") is not None]
        t = await pg.evaluate("""id => { const s = document.querySelector(`#plenum [data-pid="${id}"]`); if (!s) return null;
          s.dispatchEvent(new PointerEvent('pointerover', { bubbles: true, pointerType: 'mouse' }));
          const c = [...document.querySelectorAll('.pop')].find(e => e.querySelector('h4')); return c && [c.querySelector('h4').textContent, c.querySelector('.ps-h')?.textContent || '', c.querySelectorAll('.plr').length, (c.querySelector('.nowk') || c.querySelector('.ps2 p'))?.textContent || ''] }""", p["id"])
        if not t:
            continue
        back = any(k < now for k in p["k"])
        if t[0] != p["name"] or not t[3] or (old and (f"ה-{max(old)}" not in t[1] or t[2] < 2)) or (back and "נכנס" in t[3]):
            bad.append(f"the quick card of {p['name']} without a score: {t}")
    await pg.close()


async def card_beside(br, base, D, bad):
    """The quick card opens right by the seat it is about, on the screen, for every seat of the hall and the cabinet's table."""
    pg = await br.new_page(viewport={"width": 1366, "height": 768})
    await pg.route("**/WebSiteApi/**", lambda r: r.abort())
    for page, box, card, sel in (("plenum", "#hall", "#pop", ".st"), ("government", "#cabBox", "#cpop", ".cs")):
        await pg.goto(f"{base}#k{D['now']['knesset']}/{page}")
        await ready(pg)
        await pg.wait_for_timeout(1200)
        far = await pg.evaluate("""([box, card, sel]) => { const c = document.querySelector(card), out = []; let n = 0; c.style.transition = 'none';
          document.querySelector(box).scrollIntoView({ block: 'center', behavior: 'instant' });
          for (const s of document.querySelectorAll(`${box} ${sel}`)) { s.dispatchEvent(new PointerEvent('pointerover', { bubbles: true, pointerType: 'mouse' }));
            const r = [...s.querySelectorAll('circle')].map(e => e.getBoundingClientRect()).sort((a, b) => b.width - a.width)[0], k = c.getBoundingClientRect(); n++;
            if (r.top < 70 || r.bottom > innerHeight) continue;
            const gap = Math.hypot(Math.max(k.left - r.right, r.left - k.right, 0), Math.max(k.top - r.bottom, r.top - k.bottom, 0));
            if (gap > 30 || k.left < -1 || k.right > innerWidth + 1 || k.top < 0 || k.bottom > innerHeight + 1) out.push(`${s.getAttribute('aria-label')}: ${Math.round(gap)}px away, ${[k.left, k.top, k.right, k.bottom].map(Math.round)}`) }
          return n ? out : ['no seats'] }""", [box, card, sel])
        if far:
            bad.append(f"{page}: the quick card is not by its seat ({len(far)}): {far[0]}")
    await pg.close()


async def every_width(br, base, D, bad):
    """The party cards at every width, not only the seven: a name must never touch its score or logo."""
    now = D["now"]["knesset"]
    js = """[...document.querySelectorAll('#partyGrid .pcard')].map(c => { const g = document.createRange(), h = c.querySelector('h3'); g.selectNodeContents(h); const n = g.getBoundingClientRect();
      return ['.ring', '.plogo', '.pdot', '.psc small'].some(q => { const r = c.querySelector('.hd ' + q)?.getBoundingClientRect(); return r && Math.min(n.right, r.right) - Math.max(n.left, r.left) > .5 && Math.min(n.bottom, r.bottom) - Math.max(n.top, r.top) > .5 }) ? h.textContent : null }).filter(Boolean)"""

    async def one(k):
        pg = await br.new_page(viewport={"width": 1000, "height": 900}, reduced_motion="reduce")
        await pg.route("**/WebSiteApi/**", lambda r: r.abort())
        await pg.goto(f"{base}#k{k}/parties")
        await ready(pg)
        await pg.wait_for_timeout(400)
        hit = {}
        for w in range(320, 2001, 20):
            await pg.set_viewport_size({"width": w, "height": 900})
            await pg.wait_for_timeout(30)
            for name in await pg.evaluate(js):
                hit.setdefault(name, []).append(w)
        bad.extend(f"party card of {n} in the {k}th Knesset: the name touches the score or the logo at {w[0]}-{w[-1]}px" for n, w in hit.items())
        await pg.close()

    await asyncio.gather(one(now), one(str(int(now) - 1)))


async def main():
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    class Server(ThreadingHTTPServer):
        def handle_error(self, *a):   # a page closed before its files arrived
            pass
    srv = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=SITE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    D = json.load(open(os.path.join(SITE, "data.json"), encoding="utf-8"))
    routes, bad = pages(D), []
    async with async_playwright() as p:
        local = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"))
        br = await p.chromium.launch(executable_path=local[0] if local else None)
        await answers(br, base, D, bad)
        await asyncio.gather(agenda(br, base, bad), every_width(br, base, D, bad), summaries(br, base, D, bad), lobbyists(br, base, bad), long_lists(br, base, D, bad), quick_cards(br, base, D, bad), card_beside(br, base, D, bad), rankings(br, base, D, bad))
        await fits(br, base, routes, bad)
        await br.close()
        try:   # Firefox lays some things out differently
            fx = await p.firefox.launch()
        except Exception:
            print("Firefox is not installed (playwright install firefox): the summaries were checked in Chromium only")
        else:
            await asyncio.gather(*(summaries(fx, base, D, bad, w) for w in (390, 1280)))
            await fx.close()
    print(f"{len(routes)} pages at {len(WIDTHS)} widths, and the first seconds of loading:", "all good" if not bad else f"{len(bad)} problems")
    for b in sorted(bad):
        print("  " + b)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    asyncio.run(main())

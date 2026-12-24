"""Opens the site in a real browser and checks the two things that are easy to break without noticing:

  * every page fits every screen: from a 320 px phone to a 1920 px desktop nothing scrolls sideways, no text
    is cut off or runs over other text or over a score ring, and no page throws an error;
  * the site answers while it is still loading: the menu opens the page that was pressed at once, a button
    pressed too early is carried out when the data arrives, and the first screens need only d/core.json.

Run:  pip install playwright && playwright install chromium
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
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.async_api import async_playwright

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
WIDTHS = [320, 390, 600, 768, 1024, 1440, 1920]
AT_ONCE = 6

FIT = r"""(() => {
  const out = [], items = [], seen = new Set(), view = document.querySelector('.view:not([hidden])');
  if (!view) return ['no page is shown'];
  const hidden = e => { for (let a = e; a && a !== view; a = a.parentElement) { const s = getComputedStyle(a); if (s.clipPath !== 'none' || s.visibility === 'hidden' || s.opacity === '0') return true } return false };
  const name = e => { const c = e.closest('[class]'); return (c?.className?.baseVal ?? c?.className ?? '') + ' > ' + e.tagName.toLowerCase() };
  const walk = document.createTreeWalker(view, NodeFilter.SHOW_TEXT); let n;
  while (n = walk.nextNode()) {
    const e = n.parentElement; if (!n.data.trim() || e.closest('svg,script,style,.pop,select,option') || !e.getClientRects().length || hidden(e)) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const q of r.getClientRects()) if (q.width > 1) items.push({ e, l: q.left, t: q.top + q.height * .18, r: q.right, b: q.bottom - q.height * .18, s: n.data.trim().slice(0, 26) });
    for (let a = e; a && a !== view; a = a.parentElement) {
      const s = getComputedStyle(a); if (s.overflowX === 'visible' || !a.clientWidth) continue;
      if (/hidden|clip/.test(s.overflowX)) { const b = a.getBoundingClientRect(), t = r.getBoundingClientRect(); if ((t.right > b.right + 1.5 || t.left < b.left - 1.5) && !seen.has(name(a))) { seen.add(name(a)); out.push(`cut off: "${n.data.trim().slice(0, 40)}" in ${name(a)}`) } }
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
         "press", "method", f"mk-{long_}", f"mk-{full}", f"compare-{full}-{minister}", f"party-{now}-{party}"]
    if cmt:
        a.append(f"committee-{cmt}")
    b = ["home", "plenum", "mks", "parties", "government", "rankings-minister", f"mk-{minister}", f"party-{old}-{past}"]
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
            await pg.route("**/GetMksPresence", lambda r: r.abort())
            await pg.goto(base + h)
            if not await ready(pg):
                errs.append("the data did not load")
            await pg.evaluate("document.querySelectorAll('.view:not([hidden]) details:not(.morenav)').forEach(d => { d.open = true })")
            await pg.wait_for_timeout(700)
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
        await pg.route("**/GetMksPresence", lambda r: r.abort())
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
    await pg.route("**/GetMksPresence", lambda r: r.abort())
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
    await pg.route("**/GetMksPresence", lambda r: r.abort())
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
        await fits(br, base, routes, bad)
        await br.close()
    print(f"{len(routes)} pages at {len(WIDTHS)} widths, and the first seconds of loading:", "all good" if not bad else f"{len(bad)} problems")
    for b in sorted(bad):
        print("  " + b)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    asyncio.run(main())

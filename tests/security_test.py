"""Can text that is not ours become code on the page?

Everything the site shows comes from elsewhere: names, bills, protocols, links, the board of the plenum.
This test plays an attacker who got hold of all of it, and of the address and the search boxes: every
Hebrew text gets a tag that would run, every link becomes javascript:, and then the pages are opened.
Nothing of it may turn into an element, an attribute that runs, or a link that runs.

Run:  python tests/security_test.py     (needs playwright, see site_test.py)
"""
import asyncio
import functools
import glob
import json
import os
import re
import sys
import threading
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.async_api import async_playwright

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
EVIL = "\"'><img class=pwn src=x onerror=window.PWN=1><svg class=pwn onload=window.PWN=1></svg>${window.PWN=1}"
LOOK = """() => [window.PWN ? 'code ran' : '', ...[...document.querySelectorAll('.pwn')].slice(0, 3).map(e => 'element in ' + (e.parentElement.closest('[id],[class]')?.outerHTML || '').slice(0, 90)),
  ...[...document.querySelectorAll('*')].flatMap(e => [...e.attributes].filter(a => /^on/i.test(a.name) || (/^(href|src|action|xlink:href)$/i.test(a.name) && /^\\s*(javascript|vbscript|data:text)/i.test(a.value))).map(a => `${e.tagName} ${a.name}=${a.value.slice(0, 60)}`)).slice(0, 3)].filter(Boolean)"""


def poison(x, links):
    if isinstance(x, dict):
        return {k: poison(v, links) for k, v in x.items()}
    if isinstance(x, list):
        return [poison(v, links) for v in x]
    if isinstance(x, str):
        if links:
            return "javascript:window.PWN=1//" + x if x.startswith("http") else x
        if re.search("[א-ת]", x):
            return x + EVIL
    return x


async def main():
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=SITE))
    srv.handle_error = lambda *a: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    D = json.load(open(os.path.join(SITE, "data.json"), encoding="utf-8"))
    now = D["now"]["knesset"]
    old = str(int(now) - 1)
    told = next((c for c in D["now"]["committees"] if c.get("told") and c["members"]), D["now"]["committees"][0])
    pid = D["now"]["members"][0]["pid"]
    gov = D["now"]["government"][0]["pid"]
    # a lobbyist, one who works alone, the largest firm (its planted name is another address), and one not in the list
    LB = json.load(open(os.path.join(SITE, "d", "lobbyists.json"), encoding="utf-8"))
    firms = [x["f"] for x in LB["l"] if x.get("f")]
    big = max(firms, key=firms.count)
    out = next((y.get("as") or y["n"] for s in LB["s"].values() for y in s["lob"] if "id" not in y), big)
    seen_ = {y.get("id") for s in LB["s"].values() for y in s["lob"]}
    LOBBY = [f"lobbyists-{urllib.parse.quote(str(x))}" for x in (big, big + EVIL, out + EVIL, next(x["id"] for x in LB["l"] if x.get("f") == big and x["id"] in seen_),
                                                                 next(x["id"] for x in LB["l"] if not x.get("f")))]
    party = urllib.parse.quote(D["now"]["members"][0]["faction"])
    pages = [f"#k{now}/{h}" for h in ("home", "plenum", "mks", "parties", "government", "rankings-score", "rankings-exp", "rankings-minister",
                                      "committees", f"committee-{told['id']}", "schedule", "schedule-week", "insights", "insights-order", "insights-votes", "insights-together", "insights-laws", "lobbyists", "lobbyists-clients", *LOBBY, "press", "method",
                                      f"mk-{pid}", *(f"mk-{pid}-{t}" for t in ("bills", "votes", "work", "order", "more")), f"mk-{gov}", f"compare-{pid}-{gov}", f"party-{now}-{party}", f"embed-{pid}")] \
        + [f"#k{old}/{h}" for h in ("home", "plenum", "government", "committees", "insights", "insights-order", "insights-votes", "insights-together", "insights-laws", f"mk-{pid}", *(f"mk-{pid}-{t}" for t in ("bills", "votes", "work", "order", "more")))]
    q = urllib.parse.quote(EVIL)
    typed = [f"#k{now}/{h}-{e}" for h in ("mk", "party", f"party-{now}", "committee", "compare", "embed", "rankings", "schedule", "press", "lobbyists") for e in (q, EVIL)] \
        + [f"#{q}", f"#k{q}/home", f"#k{now}/{q}", "#javascript:window.PWN=1"]
    bad, seen = [], 0

    async with async_playwright() as p:
        local = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"))
        br = await p.chromium.launch(executable_path=local[0] if local else None)
        gate = asyncio.Semaphore(4)

        async def visit(route, mode):
            nonlocal seen
            async with gate:
                # without the page's own policy: the escaping has to hold by itself
                cx = await br.new_context(viewport={"width": 1100, "height": 900}, bypass_csp=True)
                pg = await cx.new_page()

                async def data(r):
                    try:
                        f = os.path.join(SITE, urllib.parse.urlparse(r.request.url).path.lstrip("/"))
                        await r.fulfill(json=poison(json.load(open(f, encoding="utf-8")), mode == "links"))
                    except OSError:
                        await r.abort()
                if mode != "address":
                    await pg.route(lambda u: u.startswith(base) and ".json" in u, data)
                await pg.route("**/WebSiteApi/**", lambda r: r.fulfill(headers={"access-control-allow-origin": "*"}, json={
                    "speaker1Name": "ח\"כ" + EVIL, "speaker1Faction": EVIL, "currentSubject": EVIL}))
                await pg.goto(base + route)
                await pg.wait_for_timeout(1800)
                await pg.evaluate("() => document.querySelectorAll('details').forEach(d => d.open = true)")
                if route.endswith("/insights-order"):   # each list of who was sent out, with everything in it open
                    for v in ("g", "by", "mk"):
                        await pg.evaluate("v => { document.querySelector(`#insOrder [data-v=${v}]`)?.click(); document.querySelectorAll('#insOrder details').forEach(d => d.open = true) }", v)
                        await pg.wait_for_timeout(400)
                        for x in await pg.evaluate(LOOK):
                            bad.append(f"{mode} {route} {v}: {x}")
                await pg.evaluate("e => document.querySelectorAll('input[type=search], input[type=text], input:not([type])').forEach(i => { i.value = e; i.dispatchEvent(new Event('input', { bubbles: true })) })", EVIL)
                await pg.evaluate("() => { const s = document.querySelector('[data-pid]'); s && s.dispatchEvent(new PointerEvent('pointerover', { bubbles: true, pointerType: 'mouse' })) }")
                await pg.wait_for_timeout(900)
                for x in await pg.evaluate(LOOK):
                    bad.append(f"{mode} {urllib.parse.unquote(route)[:50]}: {x}")
                if mode == "text" and "onerror" in await pg.evaluate("document.body.innerText"):
                    seen += 1   # the text did reach the page, as text
                await cx.close()
        await asyncio.gather(*(visit(r, m) for r in pages for m in ("text", "links")), *(visit(r, "address") for r in typed))
        await br.close()
    # the pages made by the pipeline, and the policy that is the second wall
    for f in ("index.html", "404.html"):
        t = open(os.path.join(SITE, f), encoding="utf-8").read()
        if re.search(r"<script(?![^>]*\bsrc=)[^>]*>|\son\w+=", t):
            bad.append(f"{f}: a script inside the page")
    csp = re.search(r'Content-Security-Policy" content="([^"]+)', open(os.path.join(SITE, "index.html"), encoding="utf-8").read())
    if not csp or "script-src 'self';" not in csp[1] or "object-src 'none'" not in csp[1] or "base-uri 'self'" not in csp[1]:
        bad.append("index.html: the content policy is missing or weaker")
    if seen < len(pages) // 2:
        bad.append(f"the planted text showed on {seen} pages only, so this test does not test much")
    print(f"{len(pages) * 2 + len(typed)} attacks:", "nothing got through" if not bad else f"{len(bad)} got through", f"(planted text seen on {seen} pages)")
    for b in sorted(set(bad)):
        print("  " + b)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    asyncio.run(main())

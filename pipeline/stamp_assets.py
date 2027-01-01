"""Stamp the script, the stylesheet, the icon and the data in the site's pages with a version taken from their
content (assets/app.js?v=1a2b3c4d5e). Browsers and GitHub Pages cache these files; a new version
means a new address, so a visitor always gets the code that matches the page.

Runs at the end of build_pages.py, and on its own after editing the site by hand:
    python pipeline/stamp_assets.py
"""
import hashlib
import json
import os
import re

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
ASSETS = ["assets/app.css", "assets/app.js", "assets/shell.js", "assets/extra.js", "assets/lobby.js", "assets/icon.svg", "d/core.json", "d/more.json", "img/now.webp"]
PAGES = ["index.html", "404.html"]


def stamp():
    ver = {}
    for a in ASSETS:
        with open(os.path.join(SITE, a), "rb") as fh:
            ver[a] = hashlib.sha1(fh.read()).hexdigest()[:10]
    with open(os.path.join(SITE, "d", "core.json"), encoding="utf-8") as fh:
        now = int(json.load(fh)["now"]["knesset"])
    for page in PAGES:
        path = os.path.join(SITE, page)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as fh:
            html = fh.read()
        new = html
        for a, v in ver.items():
            new = re.sub(re.escape(a) + r'(\?v=[0-9a-f]*)?(?=["\'])', f"{a}?v={v}", new)
        # which Knesset sits now: shell.js needs it before the data is here
        new = re.sub(r'(<meta id="dMore" data-now=")\d*(")', rf"\g<1>{now}\g<2>", new)
        if new != html:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(new)
    return ver


if __name__ == "__main__":
    for a, v in stamp().items():
        print(f"{a}?v={v}")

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
    except (OSError, ValueError) as e:
        bad.append(f"data.json: {e}")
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

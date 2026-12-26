"""The address of a committee session on the Knesset's website.

The address in the open data (SessionUrl) is of the old site, and now opens the committees' front page.
The working one is  https://main.knesset.gov.il/APPS/committees/<code>/sessions/<session id>  where the
code is the website's own number for the committee (2229 for national security). The open data has no
list of these codes for the 26th Knesset, and the website turns scripts away, so nothing is fetched from
it: the codes are kept in data/cache/cmt_codes.json, {committee id: code}. A committee that is not there
has no address (None), rather than one that opens something else.

To add a committee, open any session of it on the Knesset's website and give its link (several are fine):
    python pipeline/session_url.py https://main.knesset.gov.il/APPS/committees/2229/sessions/2248548
Without a link it lists the committees whose code is still missing.
"""
import json
import os
import re
import sys

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cache")
PATH = os.path.join(CACHE, "cmt_codes.json")


def codes():
    return json.load(open(PATH)) if os.path.exists(PATH) else {}


def session_url(have, committee, session):
    code = have.get(str(committee))
    return f"https://main.knesset.gov.il/APPS/committees/{code}/sessions/{session}" if code else None


def learn(text):
    """Adds the codes in the session links found in text."""
    C = json.load(open(os.path.join(CACHE, "committees.json"), encoding="utf-8"))
    of, name = {s["Id"]: s["CommitteeID"] for s in C["sessions"]}, {c["Id"]: c["Name"] for c in C["committees"]}
    have, seen = codes(), {}
    for code, sid in re.findall(r"/committees/(\d+)/sessions/(\d+)", text, re.I):
        if int(sid) in of:
            seen.setdefault(str(of[int(sid)]), set()).add(int(code))
        else:
            print("session", sid, "is not in our data (yet)")
    for c, v in sorted(seen.items()):
        if len(v) > 1:   # one committee, one code: anything else is not understood
            print("skipped, several codes:", name.get(int(c)), sorted(v))
        elif have.get(c) != min(v):
            have[c] = min(v)
            print("added:", name.get(int(c)), min(v))
    json.dump(dict(sorted(have.items())), open(PATH, "w"), indent=0)
    missing = sorted({s["CommitteeID"] for s in C["sessions"]} - {int(c) for c in have})
    print(len(have), "known; missing:", ", ".join((name.get(c) or str(c))[:50] for c in missing) or "none")


if __name__ == "__main__":
    learn(" ".join(sys.argv[1:]))

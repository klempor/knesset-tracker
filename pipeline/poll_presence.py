"""One sample of who is in the Knesset building.

The Knesset publishes live who is inside the building right now (updated by the Knesset
ushers) and keeps no history, so this script appends a sample to data/presence/YYYY-MM.jsonl.
.github/workflows/presence.yml runs it every 15 minutes during working hours. build.py uses the
samples for days that fetch_presence.py has no hours for, if they cover enough of the day.
"""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from knesset_api import presence, site_to_person  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
DIR = os.path.join(ROOT, "data", "presence")
MAP = os.path.join(ROOT, "data", "cache", "site_to_person.json")


def site_map():
    if os.path.exists(MAP):
        return {int(k): v for k, v in json.load(open(MAP)).items()}
    m = site_to_person()
    json.dump(m, open(MAP, "w"))
    return m


def main():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    data = presence()
    m = site_map()
    present = sorted(m.get(x["MkID"], -x["MkID"]) for x in data["Mks"] if x.get("IsPresent"))
    serving = sorted(m.get(x["MkID"], -x["MkID"]) for x in data["Mks"])
    os.makedirs(DIR, exist_ok=True)
    path = os.path.join(DIR, now.strftime("%Y-%m") + ".jsonl")
    with open(path, "a") as f:
        f.write(json.dumps({"t": now.isoformat(), "p": present, "n": len(serving)}) + "\n")
    print(now.isoformat(), len(present), "present of", len(serving))


if __name__ == "__main__":
    main()

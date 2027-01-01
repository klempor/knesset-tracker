"""What happened in a session, taken straight from its official protocol: site/d/s/<session id>.json.

The Knesset publishes a protocol of every open committee session (about two weeks later) and the
verbatim record of every plenum sitting (usually the same evening). They are .doc files that are really
.docx, with the speakers, the subjects and the votes marked. Nothing here is written or judged by a
model: the numbers are counted, and every sentence is a quotation, picked by a fixed rule:
  * the chair of a committee: how the first real turn opens and how the last one ends;
  * a member: how their longest speech opens (greetings are skipped);
  * a vote: the numbers in the record, and the words with which the chair put it or announced its result.

Run:  python pipeline/protocols.py          sessions of this Knesset with a new protocol
      python pipeline/protocols.py --all    write all of them again (after a change here)
"""
import html
import io
import json
import os
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from knesset_api import NameMatcher, extract_attendees, http_get, odata_all  # noqa: E402
from lobbyists import Registry, guests, in_session  # noqa: E402
from order import in_session as order_in, kept, setup  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RAW = os.path.join(ROOT, "data", "raw", "protocols")   # not in git; kept between runs like the other raw tables
OUT = os.path.join(ROOT, "site", "d", "s")
INDEX = os.path.join(OUT, "index.json")                          # the ids, for the site
STATE = os.path.join(ROOT, "data", "cache", "protocols.json")    # {id: when its document last changed}


# ---- the documents

def documents(sessions, sittings):
    """[{id, kind: c|p, url, at}] of every session that has a protocol. sessions, sittings: sets of ids."""
    out = {}
    for ids, entity, key, kind in ((sessions, "KNS_DocumentCommitteeSession", "CommitteeSessionID", "c"),
                                   (sittings, "KNS_DocumentPlenumSession", "PlenumSessionID", "p")):
        if not ids:
            continue
        for d in odata_all(entity, f"{key} ge {min(ids)}", f"Id,{key},GroupTypeDesc,ApplicationDesc,FilePath,LastUpdatedDate"):
            if d[key] in ids and d["ApplicationDesc"] == "DOC" and d["GroupTypeDesc"] in ("פרוטוקול ועדה", "דברי הכנסת"):
                if d[key] not in out or d["LastUpdatedDate"] > out[d[key]]["at"]:
                    out[d[key]] = {"id": d[key], "kind": kind, "url": d["FilePath"], "at": d["LastUpdatedDate"]}
    return sorted(out.values(), key=lambda d: -d["id"])


def docx_text(b):
    if b[:2] != b"PK":
        return None
    z = zipfile.ZipFile(io.BytesIO(b))
    if z.getinfo("word/document.xml").file_size > 200_000_000:   # a small file that opens into a huge one
        return None
    x = z.read("word/document.xml").decode("utf-8", "replace")
    x = re.sub(r"<w:tab/>|<w:br/>", " ", x)
    P = (html.unescape(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S))
    return "\n".join(re.sub(r"\s+", " ", p).strip() for p in P if p.strip())


def fetch(d):
    """The text of a protocol, or None if it is not whole yet (a sitting that is still going on)."""
    path = os.path.join(RAW, f"{d['id']}.txt")
    if os.path.exists(path):
        return open(path, encoding="utf-8").read()
    t = docx_text(http_get(d["url"], headers={"Accept": "*/*"}, tries=2)[1])
    if not t or (d["kind"] == "p" and not re.search(r"(ננעלה|הסתיימה) בשעה", t[-900:])):
        return None
    os.makedirs(RAW, exist_ok=True)
    open(path, "w", encoding="utf-8").write(t)
    return t


# ---- reading one

TAG = re.compile(r"<< ?([א-ת_]+) ?>> ?(.*?) ?<< ?\1 ?>>")
SPEAK = ("יור", "ור", "דובר", "דובר_המשך", "אורח", "קריאה")
SUBJ = ("נושא", "הצח", "שאילתה", "הלסי")
VOTE = re.compile(r"^הצבעה( מס['׳’]? ?\d+)?\.?$")
ROLL = re.compile(r"^הצבעה שמית\.?$")
NUM = {"אין": 0, "אפס": 0, "אחד": 1, "אחת": 1, "שניים": 2, "שתיים": 2, "שני": 2, "שלושה": 3, "ארבעה": 4, "חמישה": 5, "שישה": 6, "שבעה": 7, "שמונה": 8, "תשעה": 9, "עשרה": 10}
NO = re.compile(r"(לא|אינה|אינו) (אושר|נתקבל|התקבל|עבר|קיבל)|נדח|נפל|הוסר")
YES = re.compile(r"אושר|נתקבל|התקבל|עברה?\b|הביעה אמון|תיכנס")


def who(s):
    """'היו"ר מתן כהנא (ישר!)' -> 'מתן כהנא'"""
    s = re.sub(r"\([^)]*\)?", "", s.replace("”", '"').replace("״", '"'))
    s = re.sub(r'^\s*(מ"מ )?היו"ר\s+', "", s)
    return re.sub(r"\s+", " ", s).strip(" :")


def tidy(s):
    s = re.sub(r"<<[^>]*>>", "", s)
    return re.sub(r"\s+", " ", re.sub(r"(- ){2,}-?", "… ", s)).strip()


def parse(t):
    """The body as a list: ("subj", name) | ("turn", tag, name, [lines]) | ("vote", heading, [lines])"""
    ev, cur, vote = [], None, None
    for line in t.split("\n"):
        if "PAGEREF" in line or "TOC \\" in line:
            continue
        m = TAG.search(line)
        if m and m[1] in SPEAK:
            tag = "יור" if re.match(r'^(מ"מ )?היו["״”]ר ', m[2]) else m[1]   # some protocols tag the chair as a speaker
            cur, vote = ("turn", tag, who(m[2]), []), None
            ev.append(cur)
        elif m and m[1] in SUBJ and line.startswith("<<"):
            ev.append(("subj", re.sub(r"^(\d+|[א-י])[.)] ?", "", tidy(m[2]))))
            cur = vote = None
        elif m and line.startswith("<<"):   # a break, the end, a change of chair
            cur = vote = None
        elif VOTE.match(line) or ROLL.match(line):
            vote = ("vote", line, [])
            ev.append(vote)
            cur = None
        elif vote is not None:
            vote[2].append(tidy(line))
        elif cur is not None:
            cur[3].append(tidy(line))
    return ev


def sentences(s):
    return [x.strip() for x in re.split(r"(?<=[.?!])\s+(?=[^\d\s])", s) if x.strip()]


HELLO = re.compile(r"^(בוקר|צו?הריי?ם|ערב|אחר|שלום|תודה|תודות|ברוכ|ברשותכ|בבקשה|חבריי?|אדוני|גברתי|כבוד|יושב|יושבת|כנסת נכבדה|רבותיי?|טוב|כן|לא|אוקיי|אני מודה|יום טוב|חג)\b")
CALL = re.compile(r"^(((ו?(אדוני|גברתי|כבוד) )?ה?(יושב|יושבת)[- ]ה?ראש( הכנסת)?|ו?כנסת נכבדה|ו?(חבריי?|חברות|חברי וחברות|חברות וחברי) ?(ו?חברי)? ?ה?כנסת|אדוני היו\"ר|כבוד היו\"ר|תודה( רבה)?( לך)?|חברים|רבותיי?), )+")
DATE = re.compile(r"^(היום|יום) .{0,60}(התשפ|20\d\d|השעה)|^השעה ")
BYE = re.compile(r"^(תודה|אני מודה|הישיבה|ישיבה זו|יום טוב|ערב טוב|בהצלחה|שבת|להתראות|בבקשה|אני נועל|אני סוגר|תם |טוב|אוקיי)")


def begin(text, n):
    """The opening of a speech, without its greetings, in whole sentences."""
    S = sentences(text)
    while len(S) > 1 and (len(S[0].split()) < 5 or (HELLO.match(S[0]) and len(S[0].split()) < 12) or DATE.search(S[0])):
        S.pop(0)
    out = []
    for x in S:
        if out and len(" ".join(out)) + len(x) > n:
            break
        out.append(x)
    q = " ".join(out)
    q = CALL.sub("", q).strip()   # "Mr. Speaker, honourable Knesset, ..."
    return q if len(q) <= n * 1.3 else q[:n].rsplit(" ", 1)[0] + "…"


def ending(text, n):
    S = sentences(text)
    while S and (len(S[-1].split()) < 4 or (BYE.match(S[-1]) and len(S[-1].split()) < 12)):
        S.pop()
    out = []
    for x in reversed(S):
        if out and len(" ".join(out)) + len(x) > n:
            break
        out.insert(0, x)
    q = " ".join(out)
    return q if len(q) <= n * 1.3 else "…" + q[-n:].split(" ", 1)[-1]


NEXT = re.compile(r"נמשיך|המשך הדיון|דיון המשך|דיון נוסף|ניפגש|נתראה|נקיים|נקבע|נוציא|תצא הודעה|נפרסם|הדיון הבא|הישיבה הבאה|הישיבה הראשונה|בשבוע הבא|אסכם|לסיכום|נצביע|ההחלטה|אושר|נדחת|נבחר|הוועדה (קוראת|מבקשת|דורשת|פונה)|להגיש")


def closing(turns, n):
    """The chair's last words about what was concluded or what comes next. [(name, text)] -> (name, quotation)"""
    for name, text in reversed(turns):
        S = [x for x in sentences(text) if not (BYE.match(x) and len(x.split()) < 12)]
        i = next((i for i, x in enumerate(S) if NEXT.search(x) and len(x.split()) > 5 and not x.endswith("?")), None)
        if i is None:
            continue
        out = []
        for x in S[i:]:
            if out and len(" ".join(out)) + len(x) > n:
                break
            out.append(x)
        q = " ".join(out)
        if len(q) < 45:
            continue
        return name, q if len(q) <= n * 1.3 else q[:n].rsplit(" ", 1)[0] + "…"
    return None


def num(s):
    s = s.strip(" .,")
    return int(s) if s.isdigit() else NUM.get(s)


def count(word, s):
    """How many voted so, when the chair says it: '63 בעד' or 'בעד – 63' or 'נגד – עשרה'"""
    w, word = "|".join(NUM), f"(?:{word})"
    m = re.search(rf"(?<![\d,–-])(\d+|{w}) {word}\b", s) or re.search(rf"{word}[^\d,.;:]{{0,40}}?[–-] ?(\d+|{w})\b", s) or re.search(rf"{word}\D{{0,14}} (\d+)", s)
    return num(m[1]) if m else None


ASK = re.compile(r"מי בעד|מי נגד|מי נמנע|מי שבעד|מי שנגד|מי שמתנגד|מי שנמנע|ירים את ידו|^הצבעה|^תודה|^חברים,?$|^בבקשה|^\d+ (בעד|נגד)|^(אוקיי|מצוין|יופי|טוב)")


WHAT = re.compile(r"הצעת|פני[יו]|רוויזי|רביזי|הסתייג|הוועדה ה|לבחור|בחירת|כניסת|מועמד|סעיף|לאישור|מינוי|הארכת")


def asked(ev, i):
    """The chair's words before the vote at i: every sentence, the nearest turn last"""
    return [s for x in ev[max(0, i - 4):i] if x[0] == "turn" and x[1] in ("יור", "ור") for s in sentences(" ".join(x[3]))]


def subject(S):
    return next((ending(s, 260) for s in reversed(S) if not ASK.search(s) and not s.endswith("?") and len(s.split()) > 3 and WHAT.search(s)), None)


def votes(ev, kind):
    out, minor = [], [0, 0]
    subj, one = None, True
    for i, e in enumerate(ev):
        if e[0] == "subj":
            # several subjects at the head of the session: the record does not say which one is voted on
            one = not (i and ev[i - 1][0] == "subj" and ev[i - 1][1] != e[1])
            subj = e[1]
        if e[0] != "vote":
            continue
        after = []   # what the chair says next
        for x in ev[i + 1:i + (400 if ROLL.match(e[1]) else 5)]:
            if x[0] != "turn":
                break
            if x[1] in ("יור", "ור") or not ROLL.match(e[1]):
                after.append(" ".join(x[3]))
        v = {"y": None, "n": None, "a": None, "ok": None, "t": None}
        if ROLL.match(e[1]):
            rule = next((s for s in after if re.search(r"אני קובעת? (כי|ש)|להלן תוצאות ההצבעה", s)), None)
            if not rule:
                continue
            rule = rule[max(0, rule.find("תוצאות ההצבעה:")):]
            if len(re.findall(r"הצביעו \d+", rule)) > 1:   # one of several candidates: the ruling says it all
                out = [x for x in out if x["t"] != "?"] + [{"t": re.sub(r"^.*?(?=בעד ההצעה)", "", rule).split(", ואני מזמין")[0].strip(), "roll": True, "ok": True}]
                continue
            v.update(y=count("בעד", rule), n=count("נגד|מתנגדים", rule), a=count("נמנעים|נמנע", rule))
            m = re.search(r"אני קובעת? (?:כי )?(.+?)(?:\.\s|\.$|$)", rule)
            v["t"] = re.sub(r"^ש(?=[א-ת])", "", m[1]) if m else rule.replace("תוצאות ההצבעה:", "").strip()
            v["roll"] = True
            if "הסתייגות" in v["t"][:20]:
                minor[0] += 1
                continue
        else:
            res = []
            for x in e[2]:
                m = re.match(r"^(בעד|נגד|נמנעים|נמנע)\b(.*?)[–-]\s*(\d+|אין|פה אחד|רוב)\.?$", x)
                if m:
                    v[{"בעד": "y", "נגד": "n"}.get(m[1], "a")] = num(m[3]) if num(m[3]) is not None else m[3]
                    if m[1] == "בעד" and len(m[2].split()) > 3:
                        v["for"] = m[2].strip()
                elif len(x) > 3 and not res:
                    res.append(x.strip(" ."))
            r = res[0] if res else ""
            v["ok"] = False if NO.search(r) else True if YES.search(r) else None
            if kind == "p":
                if "הסתייגות" in r or "הסתייגות" in v.get("for", ""):
                    minor[0] += 1
                    minor[1] += v["ok"] is True
                    continue
                # the record's own line for one of the no-confidence motions named the wrong faction, so
                # when the "for" line says what was voted on, it is the one to trust
                v["t"] = v["for"] if len(v.get("for", "")) > 40 else r
                if re.match(r"^סעיף", r):   # one clause of a bill: the vote on the whole bill follows
                    continue
            else:
                S = asked(ev, i)[-9:]
                say = subject(S)
                got = next((s for a in after[:2] for s in sentences(a)[:3] if (NO.search(s) or YES.search(s)) and 1 < len(s.split()) < 26 and not s.endswith("?")), None)
                # a vote to reopen the matter, or on a reservation, is not a vote on the matter itself
                near = " ".join(S[-3:] + e[2] + [say or ""])
                if re.search("רוויזי|רביזי", near) or re.search(r"ה(רוויזי|רביזי)\S*( \S+)? (לא |נדח|נפל|הוסר)", got or ""):
                    v["of"] = "rev"
                elif "הסתייגו" in near or re.match("ה?הסתייגו", got or ""):
                    v["of"] = "res"
                v.update(t=subj if one else None, say=say or (got if got and len(got.split()) > 3 else None))
                if v["ok"] is None and got:
                    v["ok"] = not NO.search(got)
                if v["y"] is None and after:
                    y, n = count("בעד", after[0][:120]), count("נגד|מתנגדים", after[0][:120])
                    if y is not None and n is not None:
                        v["y"], v["n"] = y, n
        v.pop("for", None)
        if kind == "p" and v["t"] and len(v["t"]) < 35:   # "the committee's proposal was accepted": which one?
            v["say"] = subject([s for s in asked(ev, i) if re.search("הצבעה על|נצביע על|להצביע על", s)])
        if v["ok"] is None and v["t"]:
            v["ok"] = False if NO.search(v["t"]) else True if YES.search(v["t"]) else None
        if v["ok"] is not None or v["y"] is not None:
            out.append({k: x for k, x in v.items() if x is not None})
    return out, minor


def minutes(t):
    """How long it was, without the breaks the record states. A sitting may go on for days."""
    a, b = re.search(r"שעה:? ?(\d\d?):(\d\d)", t), re.findall(r"(?:ננעלה|הסתיימה) בשעה (\d\d?):(\d\d)", t)
    if not a or not b:
        return None
    at, m = int(a[1]) * 60 + int(a[2]), 0
    for p in re.findall(r"נפסקה בשעה (\d\d?):(\d\d) ו(?:נתחדשה|התחדשה|חודשה) בשעה (\d\d?):(\d\d)", t):
        h1, m1, h2, m2 = map(int, p)
        m += (h1 * 60 + m1 - at) % 1440
        at = h2 * 60 + m2
    return m + (int(b[-1][0]) * 60 + int(b[-1][1]) - at) % 1440 or None


def digest(d, t, match, reg=None, room=None):
    ev = parse(t)
    if d["kind"] == "c" and not any(e[0] == "turn" and e[1] in ("יור", "ור") for e in ev):
        # nobody is marked as the chair: the list of those present says who it was
        m = re.search(r'^(.{4,40}?) [–-] (?:מ"מ )?היו["״”]ר$', t[:6000], re.M)
        ev = [("turn", "יור", *e[2:]) if m and e[0] == "turn" and e[2] == who(m[1]) else e for e in ev]
    say, order, speech, last, heckle = {}, [], {}, None, 0
    items, item = [], None
    for e in ev:
        if e[0] == "subj":
            if item and not item["sp"] and not item["w"]:   # headings one after the other: debated together
                if e[1] not in item["t"]:
                    item["t"].append(e[1])
            else:
                item = next((x for x in items if e[1] in x["t"]), None)
                if not item:
                    item = {"t": [e[1]], "sp": [], "w": 0}
                    items.append(item)
            last = None
            continue
        if e[0] != "turn":
            continue
        _, tag, n, lines = e
        text = " ".join(x for x in lines if x and x != "…")
        w = len(text.split())
        if tag == "קריאה":
            heckle += 1
            continue
        if not n or re.match(r"^(קריאה|קריאות)", n):
            continue
        k = match(n) or n
        if k not in say:
            say[k] = {"n": n, "w": 0, "c": 0, "best": ""}
            order.append(k)
        r = say[k]
        r["w"] += w
        r["c"] += tag in ("יור", "ור")
        # a speech goes on through interruptions; the chair's words are not a speech
        if tag not in ("יור", "ור"):
            speech[k] = (speech.get(k, "") + " " if tag == "דובר_המשך" else "") + text
            if len(speech[k]) > len(r["best"]):
                r["best"] = speech[k]
            if item:
                item["w"] += w
                if k not in item["sp"] and w >= 25 and isinstance(k, int):
                    item["sp"].append(k)
    tot = sum(r["w"] for r in say.values()) or 1
    G = {re.sub(r"\W+", "", a): b for a, b, _ in guests(t) if b}
    sp = []
    for k in sorted(say, key=lambda k: -say[k]["w"]):
        r = say[k]
        x = {"n": r["n"], "w": round(r["w"] / tot * 100, 1)}
        if isinstance(k, int):
            x["id"] = k
            if len(r["best"].split()) >= 40:
                x["q"] = begin(r["best"], 260)
        else:
            role = G.get(re.sub(r"\W+", "", r["n"]))
            if role:
                x["r"] = role
        if r["c"]:
            x["c"] = 1
        sp.append(x)
    vs, minor = votes(ev, d["kind"])
    out = {"kind": d["kind"], "doc": d["url"], "mins": minutes(t), "nmk": sum("id" in x for x in sp), "nsp": len(sp),
           "sp": [x for x in sp if x["w"] >= .5][:14 if d["kind"] == "c" else 20], "votes": vs}
    if minor[0]:
        out["minor"] = minor
    if heckle >= 10:
        out["heckle"] = heckle
    att = {match(n) for n in (extract_attendees(t) or [])} - {None} if d["kind"] == "c" else set()
    if att:
        out["att"] = len(att)
    if d["kind"] == "c":
        ch = [e for e in ev if e[0] == "turn" and e[1] in ("יור", "ור")]
        a = next((e for e in ch[:8] if len(" ".join(e[3]).split()) >= 20), None)
        if a:
            q = begin(" ".join(a[3]), 420)
            if len(q) > 40:
                out["open"] = {"n": a[2], "q": q}
        z = closing([(e[2], " ".join(e[3])) for e in ch[-6:] if e is not a], 420)
        if z:
            out["close"] = {"n": z[0], "q": z[1]}
        if reg:   # who was there on behalf of somebody else (lobbyists.py)
            out["lob"], out["rep"], _ = in_session(d["id"], t, reg, begin, parse)
    else:
        out["items"] = [{"t": x["t"], "sp": x["sp"][:40], "w": round(x["w"] / tot * 100)} for x in items if not re.search(r"מסמכים שהונחו", x["t"][0])]
    if room:   # who was called to order, warned and sent out, and recesses after a commotion (order.py)
        out["ord"] = kept(order_in(t, d["kind"], ev, *room)[0])
    return out


# ---- all of them

def matcher():
    A = json.load(open(os.path.join(ROOT, "data", "cache", "activity.json"), encoding="utf-8"))
    ids = {p["id"] for p in A["people"]}
    rows = json.load(open(os.path.join(ROOT, "data", "raw", "act_persons.json"), encoding="utf-8"))["rows"].values()
    M = NameMatcher([r for r in rows if r["Id"] in ids], ids)

    def match(n):
        """A member by name, with or without a title before it ('שר האוצר ...')"""
        w = n.split()
        for i in range(max(1, len(w) - 1)):
            m = M.match(" ".join(w[i:]))
            if m:
                return m
        return None
    return match


def main():
    again = "--all" in sys.argv
    C = json.load(open(os.path.join(ROOT, "data", "cache", "committees.json"), encoding="utf-8"))
    A = json.load(open(os.path.join(ROOT, "data", "cache", "activity.json"), encoding="utf-8"))
    kn = max(int(k) for p in A["people"] for k in p["k"])
    held = {s["Id"] for s in C["sessions"] if s["StatusDesc"] == "פעילה"}
    sat = {s["Id"]: s["StartDate"][:16] for s in odata_all("KNS_PlenumSession", f"KnessetNum eq {kn}", "Id,StartDate")}
    have = json.load(open(STATE)) if os.path.exists(STATE) else {}
    docs = [d for d in documents(held, set(sat)) if again or have.get(str(d["id"])) != d["at"]]
    match, reg = matcher(), Registry()
    who_is, members = setup()
    os.makedirs(OUT, exist_ok=True)

    def one(d):
        if have.get(str(d["id"])) not in (None, d["at"]):   # corrected since
            p = os.path.join(RAW, f"{d['id']}.txt")
            if os.path.exists(p):
                os.remove(p)
        try:
            return d, fetch(d)
        except Exception as e:   # one missing file should not stop the others
            print("skip", d["url"], repr(e))
            return d, None

    n = 0
    with ThreadPoolExecutor(3) as ex:
        for d, t in ex.map(one, docs):
            if not t:
                continue
            json.dump(digest(d, t, match, reg, (who_is, members.get(str(kn), []))), open(os.path.join(OUT, f"{d['id']}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            have[str(d["id"])] = d["at"]
            n += 1
    json.dump(dict(sorted(have.items())), open(STATE, "w"), separators=(",", ":"))
    # the plenum's sittings by date, with the subject that took most of the talk: they have no page of their own
    pl = []
    for i in sorted((i for i in sat if str(i) in have), key=lambda i: sat[i], reverse=True):
        J = json.load(open(os.path.join(OUT, f"{i}.json"), encoding="utf-8"))
        top = max(J.get("items") or [], key=lambda x: x["w"], default=None)
        pl.append([i, sat[i], J["mins"], top["t"][0][:140] if top else ""])
    # how many lobbyists were in each session of a committee, for the lists of sessions
    lob = {i: len(J["lob"]) for i in sorted(have) if os.path.exists(p := os.path.join(OUT, f"{i}.json")) and (J := json.load(open(p, encoding="utf-8"))).get("lob")}
    # and how many were sent out of each
    out = {i: gone for i in sorted(have) if os.path.exists(p := os.path.join(OUT, f"{i}.json")) and (gone := sum(e["k"] == "out" for e in json.load(open(p, encoding="utf-8")).get("ord", [])))}
    json.dump({"ids": sorted(map(int, have)), "pl": pl, "lob": lob, "out": out}, open(INDEX, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(n, "sessions read,", len(have), "in all")


if __name__ == "__main__":
    main()

"""Lobbyists: who holds a permit, for whom, and in which committee sessions they were present.

The Knesset publishes the list of permitted lobbyists and their clients (data/lobbyists.json, brought by
lobby_registry.py), and the protocol of every session opens with the list of those invited. Nobody puts the
two together: a lobbyist is often written there as "lawyer, <the client>" with no word about lobbying.

Someone in a protocol is taken for a lobbyist only on one of these grounds, and the site says which:
  label   the protocol itself says so ("שדלן", "לוביסט")
  client  the name is on the Knesset's list, and they came for a client registered to them or to their firm
  firm    the name is on the list, and the protocol names their lobbying firm
  said    the name is on the list, and in their own words they named their firm or their trade
A name alone is never enough: people share names. Those go to data/raw/lobby_doubts.json, for a person to
look at; data/lobby_checked.json holds what was decided: {"yes": [[session, lobbyist's number, why]], "no":
[[session, number, or the name when it is not on the list, why]]}. "yes" is shown as checked by hand.

The list is of today. Someone who is on it now may not have been a lobbyist at an older session, so the
site says "registered today as", never "came as a lobbyist", unless the protocol said it.

Run:  python pipeline/lobbyists.py          site/d/lobbyists.json, from what is already known (no network)
      python pipeline/lobbyists.py --scan   also reads the protocols of the earlier Knesset, from
                                            data/raw/heads.jsonl; the first time it takes about 40 minutes
"""
import html
import json
import os
import re
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
REGISTRY = os.path.join(ROOT, "data", "lobbyists.json")
FIELDS = os.path.join(ROOT, "data", "lobby_fields.json")   # what each client deals in: sorted by hand
CHECKED = os.path.join(ROOT, "data", "lobby_checked.json")
CACHE = os.path.join(ROOT, "data", "cache", "lobby_sessions.json")   # the earlier Knesset: only sessions with a lobbyist
HEADS = os.path.join(ROOT, "data", "raw", "heads.jsonl")             # who was present, as text. Not in git: it names many private people
DOUBTS = os.path.join(ROOT, "data", "raw", "lobby_doubts.json")
SESSIONS = os.path.join(ROOT, "site", "d", "s")
OUT = os.path.join(ROOT, "site", "d", "lobbyists.json")


def load(path, default=None):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(path, obj, **kw):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, **({"separators": (",", ":")} | kw))


# ---- the list of those invited, at the head of a protocol

INVITED = re.compile(r"^(מוזמנים|מוזמנות|מוזמנת|מוזמן|משתתפים|משתתפות|משתתף|משתתפת|נכחו באמצעים)[^\n]{0,45}:$")
# a heading ends with a colon. "יועצת משפטית, חברת גמא" is somebody's role, and the list goes on after it
HEADING = re.compile(r"^(<<|[^\n]{2,48}:$|רישום פרלמנטרי|רשימת הנוכחים|קצרנית)")
DASH = ("–", "-", "—")
ROLE = re.compile(r"משרד|מנכ|מנהל|נציג|יו\"ר|יושב|עו\"ד|סמנכ|ראש|חבר|רכז|רפרנט|ממונה|יועצ|דובר|פעיל|עמות|ארגון|התאחדות|איגוד|לשכ|רשות|פורום|מרכז|"
                  r"חוקר|סגנ|ר' |רמ\"ח|רע\"ן|רח\"ט|רמ\"ט|מייסד|אזרח|קצין|תנוע|מתנדב|צה\"ל|בנק|מכון|הורה|מתמח|מטה|מטפל|מחנך|מוביל|אחרא|מקדמ?|שדלנ?|לוביסט|,")


def plain(s):
    return s.replace("״", '"').replace("”", '"').replace("“", '"').replace("׳", "'").replace("’", "'").replace("''", '"')


def guests(text):
    """[(name, role or '', online)] of those invited. Written as name / – / role, in one line, or name / role."""
    out, on, online, buf = [], False, False, []

    def flush():
        i = 0
        while i < len(buf):
            x, nxt, third = buf[i], buf[i + 1] if i + 1 < len(buf) else "", buf[i + 2] if i + 2 < len(buf) else ""
            if nxt in DASH and third:
                out.append((x, third, online))
                i += 3
            elif re.search(r" [–—-] ", x):
                a, b = re.split(r" [–—-] ", x, maxsplit=1)
                out.append((a.strip(), b.strip(), online))
                i += 1
            elif nxt and nxt not in DASH and third not in DASH and ROLE.search(nxt) and len(x.split()) <= 6:
                out.append((x, nxt, online))
                i += 2
            else:
                if x not in DASH:
                    out.append((x, "", online))
                i += 1
        buf.clear()

    for line in text.split("\n"):
        line = line.strip()
        if INVITED.match(line):
            flush()
            on, online = True, bool(re.search("מקוו|דיגיטל", line))
        elif on and HEADING.match(line):
            flush()
            on = False
            if line.startswith("<<"):
                break
        elif on and line:
            buf.append(plain(line))
    flush()
    return out


# ---- names of people and of bodies, brought to one spelling

TITLES = re.compile(r"(?<![א-ת])(ד\"ר|פרופ'?|עו\"ד|עו\"ס|רו\"ח|הרב|מר|גב'|אל\"מ|סא\"ל|רס\"ן|תא\"ל|אלוף|ניצב|ח\"כ לשעבר|חכ\"ל|אינג'|אדר')(?![א-ת])|\([^)]*\)")


def person(s):
    return [w for w in re.sub(r"[^א-תa-z ]", "", TRADE.sub(" ", TITLES.sub(" ", plain(s))).replace("-", " ").lower()).split() if len(w) > 1]


FINALS = str.maketrans("ךםןףץ", "כמנפצ")


@lru_cache(None)
def bones(w):
    """Without the letters that are written or left out at will: ניזרי, נזרי; סמיה, סמייה"""
    return w[0] + re.sub("[יוא]", "", w[1:]).translate(FINALS)


PARTS = ("בן", "בר", "בני", "אל", "בת")


def same(q, w):
    """2: the same name. 1: the same but for a middle name, a second surname or the spelling.
    .5: one letter apart, which is a slip of the pen or somebody else. 0: another."""
    if len(q) < 2 or len(w) < 2:
        return 0
    if set(q) == set(w) or "".join(q) == "".join(w):   # אל רום, אלרום
        return 2
    a, b = (q, w) if len(q) <= len(w) else (w, q)
    if sum(x not in PARTS for x in a) < 2:   # 'בן אברהם' is half a name
        return 0
    if set(a) < set(b):
        return 1
    A, B = Counter(x if x in PARTS else bones(x) + "|" for x in a), Counter(x if x in PARTS else bones(x) + "|" for x in b)
    if all(len(x) > 2 or x in PARTS for x in A) and not A - B:
        return 1
    # one letter apart in one of two names (בסל, בסן)
    if len(a) == len(b) == 2:
        for i, j in ((0, 1), (1, 0)):
            if a[i] == b[i] and len(a[j]) == len(b[j]) > 2 and (sum(x != y for x, y in zip(a[j], b[j])) == 1 or sorted(a[j]) == sorted(b[j])):
                return .5
    return 0


# words that say what kind of body it is and not which one
KIND = set("""בעמ בע מ עמותת עמותה העמותה חברת חברה החברה קבוצת ארגון הארגון איגוד האיגוד אגוד בישראל ישראל ישראלי הישראלי הישראלית הישראליים של את עם על
 התאחדות ההתאחדות למען המרכז הארצי הארצית הארציות ער חלצ ltd israel group""".split())
SAME_BODY = [("british", "בריטיש"), ("buyme", "buy me"), ("לשאלה", "ליוצאים בשאלה"), ("hot", "הוט"), ("max", "מקס"), ("קקל", "קרן קיימת"), ("להב", "לשכת ארגוני העצמאים"), ("ימס", "יחידת המסתערבים"), ("yes", "די בי אס"), ("איאתאי", "iati")]


@lru_cache(100_000)
def body(s):
    s = re.sub(r"\([^)]*\)", " ", plain(s)).lower()
    s = re.sub(r"[\"'.]", "", s)
    s = re.sub(r"[^\w ]", " ", s)
    return tuple(w for w in s.split() if w not in KIND)


def _has(word, words):
    return word in words or (len(word) > 3 and any(x[1:] == word and x[0] in "הולבמשכ" or word[1:] == x and word[0] == "ה" for x in words))


def names_body(name, role):
    """Does the role name this body? Every word that tells it apart has to be there."""
    want, words = body(name), body(role)
    if not want or not words:
        return False
    if all(_has(w, words) for w in want):
        return True
    low, r = " ".join(want), " ".join(words)
    return any((a in want and b in r) or (b in low and a in words) for a, b in SAME_BODY)


def stem(w):
    return re.sub("(ים|ות|י|ה)$", "", re.sub("^[הו](?=...)", "", w))


TITLE = set("מנכל מנכלית יור יושב יושבת ראש נציג נציגת מייצג מייצגת ת דובר דוברת יועץ יועצת יועמש סמנכל סמנכלית חבר חברת הנהלת מזכל נשיא תנועת אגודת עמותת ארגון חברת".split())


@lru_cache(100_000)
def flat(s):
    s = re.sub(r"[^\w ]", " ", re.sub(r"[\"'.]", "", re.sub(r"\([^)]*\)", " ", plain(s)).lower()))
    return " ".join(w for w in s.split() if w not in ("בישראל", "בעמ", "ער"))


def is_body(name, role):
    """names_body(), for people about whom nothing else is known. When only one word tells the body apart, its
    kind has to be there too: 'רשות החשמל' is not 'חברת החשמל', and 'אמא שכולה' is not 'עמותת אמ"א'"""
    if not names_body(name, role) or len(body(name)) > 1:
        return names_body(name, role)
    if len(flat(name).split()) > 1:
        return f" {flat(name)} " in f" {flat(role)} "
    return len([w for w in flat(role).split() if w not in TITLE]) == 1


def mostly(name, role):
    """The same, less strictly: most of the words, in any form (קבלני, קבלנים). Only for somebody whose own name fits."""
    want, words = body(name), body(role)
    S = {stem(w) for w in words}
    if any(w not in words and any(g in want for g in ("אזורית", "עיריית", "אוניברסיטת")) for w in want):
        return False   # 'מועצה אזורית' is most of the name, and the one word that is missing is the name
    n = sum(stem(w) in S for w in want)
    return names_body(name, role) or (n >= 2 and (n >= .6 * len(want) or n >= .5 * len(want) and stem(want[0]) in S))


AM = re.compile(r"(?:אני|אנחנו|כ)(?:[א-ת\"' ]{0,25} )?-?(?:שדלני?ת?|לוביסטי?ת?|שדלנים|לוביסטים)(?![א-ת])|(?:חברת|משרד) (?:ה?לובינג|קשרי ממשל)")   # "I am a lobbyist"


def told(t):
    """Did they say so of themselves? 'I am not a lobbyist' is also heard"""
    return any(not re.search(r"(?<![א-ת])(לא|אינני|איני|אין|אינו|אינה)(?![א-ת])", m[0]) for m in AM.finditer(t))


# the protocol writes "lobbyist" now and then beside the mother of a wounded soldier. Families are left alone
FAMILY = re.compile(r"(?<![א-ת])(אימא|אמא|אבא|אם|אב|אביו|אביה|אימו|אמו|אימה|הורה|הורי|אחות|אחיו|אחותו|בת זוג|משפחת|אלמנת|אלמן|אלמנה|שכול|שכולה|שכולים|בן משפחה|משפחתו)(?![א-ת])")
FIRM = set("""חב יועצים ייעוץ יעוץ אסטרטגיה ואסטרטגיה אסטרטגי וייעוץ קשרי וקשרי ממשל יחסי ויחסי ציבור לובינג ולובינג משרד עוד עורכי דין ושות תקשורת תקשורות שרותי שירותי ושירותי
 חקיקה פרוייקטים וניהול פרויקטים אחזקות ייזום רגולציה פרופ בעמ קבוצת ישראל""".split())
TRADE = re.compile(r"(?<![א-ת])[והל]?(?:שת?דל\"?(?:ן|נית|נ(?=/))|שלדן|שלדנית|לוביסטי?ת?)(?![א-ת])")   # with a common slip of the pen


def names_firm(firm, role, own=()):
    """'גלעד לובינג' is 'גלעד יחסי ממשל ולובינג'. A firm called by an ordinary word needs its trade beside it."""
    want = [w for w in body(firm) if w not in FIRM and len(w) > 1 and w not in own]   # a firm called after its owner is not named by the owner's name
    words = body(role)
    if not want or not all(_has(w, words) for w in want[:3]):
        return False
    if any(body(p) == tuple(want) for p in role.split(",")):   # the name of the firm and nothing else
        return True
    return len(want) > 1 or bool(re.search("לובינג|ממשל|יועצ|ייעוץ|עורכי|עוד|קבינט|ריפבליק", " ".join(words)))


class Registry:
    def __init__(self, path=REGISTRY):
        J = load(path)
        self.fetched, self.all = J["fetched"], J["lobbyists"]
        self.today = [x for x in self.all if not x.get("left")]
        self.index()
        C = load(CHECKED, {})
        self.yes, self.no = ({tuple(x[:2]) for x in C.get(k, [])} for k in ("yes", "no"))

    def index(self):
        self.names = [(x, person(x["name"])) for x in self.all]
        self.of_firm = {}
        for x in self.today:
            if x["firm"]:
                self.of_firm.setdefault(x["firm"], {}).update({c["name"]: 1 for c in x["clients"]})
        self.clients = {}   # client -> firms, or the independent lobbyist
        for x in self.today:
            for c in x["clients"]:
                self.clients.setdefault(c["name"], {})[x["firm"] or x["name"]] = x["firm"] is None
        # the words by which a body may be recognised, to pass over the rest quickly
        self.near = {c: {f for w in body(c) for f in (w, w[1:], *(p + w for p in "הולבמשכ"))} | {x for a, b in SAME_BODY if a in body(c) or b in " ".join(body(c)) for x in (a, *b.split())} for c in self.clients}

    def look(self, name):
        q = person(name)
        L = [(same(q, w), x) for x, w in self.names]
        return [(s, x) for s, x in sorted(L, key=lambda t: -t[0]) if s]

    def client_in(self, x, role):
        """The client of this lobbyist, or of the firm, that the role names. The one with the longest name wins."""
        role = re.sub(r"(שת?דלני?ת?|לוביסטי?ת?) עצמאית?(?![א-ת])", " ", role)   # how they work, and not 'ישראל עצמאית'
        own = [c["name"] for c in x["clients"]]
        for L in (own, list(self.of_firm.get(x["firm"]) or [])):
            # "איגוד לשכות המסחר-איגוד חברות האשראי": either half will do, if it has two words of its own
            half = lambda c: any(len(body(p)) > 1 and names_body(p, role) for p in c.split("-"))
            hit = [c for c in L if names_body(c, role)] or [c for c in L if mostly(c, role)] or [c for c in L if half(c)]
            if hit:
                return max(hit, key=len)
        return None

    def identify(self, sid, G, words=None):
        """-> (lobbyists found, doubts). words: {name as written: everything they said}, when it is known"""
        found, doubts = [], []
        for name, role, online in G:
            label = TRADE.search(role) or TRADE.search(name)   # "רחל כהן שדלן" stands there as a name too
            said_so = bool(label or "לובינג" in role)
            hit, best = None, self.look(name)
            for near, x in best:
                if (sid, x["id"]) in self.no:
                    continue
                c, f = self.client_in(x, role), bool(x["firm"] and names_firm(x["firm"], role, person(x["name"])))
                if near < 1 and not (said_so and (c or f)) and (sid, x["id"]) not in self.yes:
                    continue   # one letter apart, and nothing says it is the same person
                why = "label" if label else "firm" if f and said_so else "label" if said_so else "client" if c else "firm" if f else "hand" if (sid, x["id"]) in self.yes else None
                t = (words or {}).get(name) or ""
                if not why and t:
                    if told(t[:700]) or (x["firm"] and names_firm(x["firm"], t[:500], person(x["name"]))):
                        why = "said"
                if why:
                    hit = {"n": name, "id": x["id"], "ev": why}
                    if c:
                        hit["c"] = c
                        if c not in {y["name"] for y in x["clients"]}:
                            hit["cf"] = 1   # of the firm, not of this person
                    break
            if not hit and label and "," not in name and len(person(name)) > 1 and not FAMILY.search(role) and (sid, name) not in self.no:
                hit = {"n": name, "ev": "label"}
            if hit:
                if role:
                    hit["r"] = role
                if online:
                    hit["on"] = 1
                found.append(hit)
            elif best and not all((sid, x["id"]) in self.no for _, x in best):
                doubts.append([sid, name, role, [[x["id"], x["name"], x["firm"]] for _, x in best[:2]]])
        return found, doubts

    def represented(self, G, found):
        """Bodies whose own people came, and that also have a registered lobbyist: {client: [people, who represents it]}.
        Their people are not lobbyists. Only a clear name counts (is_body)."""
        skip, out = {x["n"] for x in found}, {}
        for name, role, _ in G:
            if not role or name in skip:
                continue
            last = role.split(",")[-1]
            words = set(body(last))
            hit = [c for c in self.clients if (words & self.near[c]) and is_body(c, last)]
            if hit:
                c = max(hit, key=len)
                out.setdefault(c, [0, self.clients[c]])[0] += 1
        return [{"o": c, "k": n, "by": [[f, 1] if alone else [f] for f, alone in by.items()]} for c, (n, by) in sorted(out.items())]


def speeches(ev):
    """{name as written: [words, [each speech]]} of a protocol that protocols.parse() read, and the words of everybody"""
    say, tot = {}, 0
    for e in ev:
        if e[0] != "turn" or e[1] == "קריאה":
            continue
        t = " ".join(x for x in e[3] if x and x != "…")
        w = len(t.split())
        tot += w
        r = say.setdefault(e[2], [0, []])
        r[0] += w
        if e[1] == "דובר_המשך" and r[1]:   # a speech goes on through interruptions
            r[1][-1] += " " + t
        else:
            r[1].append(t)
    return say, tot or 1


def unlabel(x):
    """'רחל כהן שדלן' in the column of the names: the name, and a sign that the protocol did say it"""
    if TRADE.search(x["n"]):
        x["n"], x["lab"] = " ".join(TRADE.sub(" ", x["n"]).split()), 1
    return x


def in_session(sid, text, reg, begin, parse):
    """The lobbyists of one whole protocol, with how much each said and how their longest speech opens."""
    G = guests(text)
    say, tot = speeches(parse(text))
    key = {re.sub(r"\W+", "", plain(n)): n for n in say}
    of = {name: say[key[k]] for name, _, _ in G if (k := re.sub(r"\W+", "", plain(TITLES.sub("", name)))) in key or (k := re.sub(r"\W+", "", name)) in key}
    found, doubts = reg.identify(sid, G, {n: " ".join(r[1]) for n, r in of.items()})
    for x in found:
        r = of.get(x["n"])
        if not r or not r[0]:
            continue
        x["w"], x["p"] = r[0], round(r[0] / tot * 100, 1)
        best = max(r[1], key=len)
        if len(best.split()) >= 25:
            x["q"] = begin(best, 260)
        if x["ev"] != "label" and told(" ".join(r[1])[:900]):
            x["self"] = 1   # not in the list of those invited, but told the committee
    rep = reg.represented(G, found)
    return [unlabel(x) for x in found], rep, doubts


# ---- the earlier Knesset

def raw_rows(name):
    r = load(os.path.join(ROOT, "data", "raw", name + ".json"))["rows"]
    return list(r.values()) if isinstance(r, dict) else r


def head_of(text):
    """From the list of those present to the first word that is said. -> (text, was the end of the list seen)"""
    a = re.search(r"^(נכחו|חברי הוועדה)", text, re.M)
    if not a:
        return None, False
    t = text[a.start():]
    b = re.search(r"^<< ?(יור|ור|דובר|אורח|קריאה|נושא|הצח)", t, re.M)
    return (t[:b.start()], True) if b else (t[:9000], False)


def read_heads():
    """The head of every protocol of the earlier Knesset, once: only the first 40 KB of each is asked for."""
    from knesset_api import http_get, protocol_head_text
    from protocols import docx_text
    done = {json.loads(x)["id"] for x in open(HEADS, encoding="utf-8")} if os.path.exists(HEADS) else set()
    ses, docs = {s["Id"] for s in raw_rows("att_sessions")}, {}
    for d in raw_rows("att_docs"):
        i = d["CommitteeSessionID"]
        if i in ses and i not in done and (i not in docs or d["LastUpdatedDate"] > docs[i]["LastUpdatedDate"]):
            docs[i] = d
    if not docs:
        return
    print(len(docs), "protocols to look at, about", len(docs) // 240 + 1, "minutes")
    lock, t0 = threading.Lock(), time.time()
    with open(HEADS, "a", encoding="utf-8") as f:
        def one(d):
            u = re.sub(r"(?<!:)//+", "/", d["FilePath"])
            got, whole = None, False
            try:
                for size in (40000, 150000):
                    t = protocol_head_text(u, size)
                    if t:
                        got, whole = head_of("\n".join(x for x in (re.sub(r"\s+", " ", y).strip() for y in html.unescape(t).split("\n")) if x))
                    if whole:
                        break
                if not whole:
                    t = docx_text(http_get(u, headers={"Accept": "*/*"}, tries=2)[1])
                    got, whole = head_of(t) if t else (None, False)
            except Exception as e:   # it is tried again the next time
                print("skip", u, repr(e)[:100])
                return
            with lock:
                f.write(json.dumps({"id": d["CommitteeSessionID"], "u": u, "ok": whole, "h": got}, ensure_ascii=False) + "\n")
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(one, sorted(docs.values(), key=lambda d: -d["CommitteeSessionID"])))
    print(f"read in {time.time() - t0:.0f} seconds")


def topics_of(ids):
    """{session: [[subject, bill id or None]]}"""
    from knesset_api import odata_all
    out = {}
    ids = sorted(ids)
    for i in range(0, len(ids), 20):
        for r in odata_all("KNS_CmtSessionItem", " or ".join(f"CommitteeSessionID eq {x}" for x in ids[i:i + 20])):
            out.setdefault(r["CommitteeSessionID"], []).append((r.get("Ordinal") or 0, " ".join((r["Name"] or "").split()), r["ItemID"] if r["ItemTypeID"] == 2 else None))
    return {k: [[n, b] for _, n, b in sorted(v, key=lambda t: t[0]) if n] for k, v in out.items()}


def scan():
    """data/cache/lobby_sessions.json: every session of the earlier Knesset with a lobbyist in it."""
    from protocols import begin, fetch, parse
    read_heads()
    reg = Registry()
    ses = {s["Id"]: s for s in raw_rows("att_sessions")}
    names = load(os.path.join(ROOT, "data", "cache", "activity.json"))["cm"]
    now = max(s["KnessetNum"] for s in ses.values())
    heads = {}
    for x in map(json.loads, open(HEADS, encoding="utf-8")):
        if x["id"] in ses and ses[x["id"]]["KnessetNum"] < now and x["h"]:
            heads[x["id"]] = x
    look, came = [], {}
    for i, x in heads.items():
        G = guests(x["h"])
        found, doubts = reg.identify(i, G)
        if found or doubts:   # only these are read to the end
            look.append(i)
        for r in reg.represented(G, found):
            came.setdefault(r["o"], []).append(i)

    def one(i):
        try:
            return i, fetch({"id": i, "kind": "c", "url": heads[i]["u"]})
        except Exception as e:
            print("skip", heads[i]["u"], repr(e)[:100])
            return i, None
    out, doubts = {}, []
    with ThreadPoolExecutor(3) as ex:
        for i, t in ex.map(one, sorted(look, reverse=True)):
            found, _, d = in_session(i, t, reg, begin, parse) if t else (*reg.identify(i, guests(heads[i]["h"]))[:1], [], [])
            doubts += d
            if found:
                s = ses[i]
                out[i] = {"k": str(s["KnessetNum"]), "d": s["StartDate"][:16], "ci": s["CommitteeID"], "cn": names.get(str(s["CommitteeID"]), ""), "doc": heads[i]["u"], "lob": found}
    T = topics_of(out)
    for i, x in out.items():
        x["t"] = T.get(i, [])
    per = Counter(str(ses[i]["KnessetNum"]) for i in heads)
    save(CACHE, {"registry": reg.fetched, "read": dict(per), "came": {c: len(set(v)) for c, v in sorted(came.items())}, "sessions": {str(i): out[i] for i in sorted(out)}}, indent=0, separators=(",", ":"))
    save(DOUBTS, doubts, indent=1)
    print(len(heads), "sessions,", len(look), "read whole,", len(out), "with a lobbyist,", len(doubts), "names left in doubt")


# ---- for the site

def compose():
    reg, C = Registry(), load(CACHE, {"read": {}, "came": {}, "sessions": {}})
    ses = {int(i): x for i, x in C["sessions"].items()}
    read, came = Counter(C["read"]), Counter(C["came"])
    CM = load(os.path.join(ROOT, "data", "cache", "committees.json"), {"sessions": [], "items": [], "committees": []})
    A = load(os.path.join(ROOT, "data", "cache", "activity.json"))
    kn = str(max(int(k) for p in A["people"] for k in p["k"]))
    names = {c["Id"]: c["Name"] for c in CM["committees"]}
    items = {}
    for it in sorted(CM["items"], key=lambda i: i.get("Ordinal") or 0):
        items.setdefault(it["CommitteeSessionID"], []).append([" ".join((it["Name"] or "").split()), it["ItemID"] if it["ItemTypeID"] == 2 else None])
    for s in CM["sessions"]:
        J = load(os.path.join(SESSIONS, f"{s['Id']}.json"))
        if not J or "lob" not in J:
            continue
        read[kn] += 1
        for r in J.get("rep", []):
            came[r["o"]] += 1
        if J["lob"]:
            ses[s["Id"]] = {"k": kn, "d": s["StartDate"][:16], "ci": s["CommitteeID"], "cn": names.get(s["CommitteeID"], ""), "doc": J["doc"], "lob": J["lob"], "t": items.get(s["Id"], [])}
    known, others = {x["id"] for x in reg.all}, []
    for x in ses.values():   # the same person in several spellings: one name, the one written most
        for y in x["lob"]:
            if y.get("id") not in known:
                w = person(y["n"])
                g = next((g for g in others if any(same(w, z) >= 1 for z in g[0])), None)
                if not g:
                    others.append(g := ([], []))
                g[0].append(w)
                g[1].append(y)
    for _, Y in others:
        name = Counter(y["n"] for y in Y).most_common(1)[0][0]
        for y in Y:
            if y["n"] != name:
                y["as"] = name
    L = [{"id": x["id"], "n": x["name"], "f": x["firm"], "party": x["party"], "temp": x["permit"] == "זמני" or None, "left": x.get("left"),
          "c": [c["name"] for c in x["clients"]], "ct": [i for i, c in enumerate(x["clients"]) if c.get("temp")] or None} for x in reg.all]
    F = load(FIELDS)
    today = {c["name"] for x in reg.today for c in x["clients"]}
    of = {c: k for k, C in F["of"].items() for c in C}
    fl = [[k, label, sorted(c for c in reg.clients if of.get(c) == k)] for k, label in F["fields"]] + [["other", "אחרים", sorted(c for c in reg.clients if c not in of)]]
    print(sum(c not in of for c in today), "clients of", len(today), "without a field (data/lobby_fields.json)")
    out = {"fl": fl, "fetched": reg.fetched, "source": load(REGISTRY)["source"], "read": dict(read), "came": {c: n for c, n in came.items() if c in reg.clients},
           "l": [{k: v for k, v in x.items() if v is not None} for x in L],
           "s": {str(i): {**x, "lob": [{k: v for k, v in y.items() if k != "id" or v in known} for y in x["lob"]]} for i, x in sorted(ses.items(), key=lambda t: t[1]["d"], reverse=True)}}
    save(OUT, out)
    # the box on a committee's page needs who came to it and how often, and not every session of every committee:
    # {"l": {id: [name, firm]}, "c": {"<knesset>-<committee>": [sessions, [[id or name, times, role], ...]]}}
    by = {}
    for x in out["s"].values():
        c = by.setdefault(f"{x['k']}-{x['ci']}", [0, {}])
        c[0] += 1
        for y in x["lob"]:
            c[1].setdefault(y.get("id") or y.get("as") or y["n"], [0, y.get("r", "")])[0] += 1
    save(os.path.join(os.path.dirname(OUT), "lobby_committees.json"), {
        "l": {str(x["id"]): [x["n"], x.get("f") or ""] for x in out["l"]},
        "c": {k: [n, [[w, t, *([r] if isinstance(w, str) else [])] for w, (t, r) in sorted(P.items(), key=lambda z: -z[1][0])]] for k, (n, P) in by.items()}})
    n = [y for x in ses.values() for y in x["lob"]]
    print(len(reg.today), "lobbyists,", len(ses), "sessions,", len(n), "appearances,", sum(not (y.get("lab") or TRADE.search(y.get("r", "")) or "לובינג" in y.get("r", "")) for y in n), "of them not written as lobbyists")


if __name__ == "__main__":
    if "--scan" in sys.argv:
        scan()
    compose()

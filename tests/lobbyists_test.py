"""Who is taken for a lobbyist, on real lines from protocols. A wrong one is a claim about a real person,
so every rule that keeps somebody out is here with the case it was made for.

Run:  python tests/lobbyists_test.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
from lobbyists import Registry, guests, is_body, names_firm, same, person, told  # noqa: E402

REG = Registry.__new__(Registry)
REG.all = REG.today = [
    {"id": 1, "name": "מאיר אסרף", "firm": 'מאיר אסרף משרד עו"ד', "clients": [{"name": "הסתדרות המורים"}, {"name": 'ארגון עובדי צה"ל'}]},
    {"id": 2, "name": "יהודה כהן", "firm": "י.כ שרותי לובינג ויחסי ציבור", "clients": [{"name": "התאחדות קבלני מערכות כיבוי האש והאינסטלציה"}]},
    {"id": 3, "name": "ניצן בסן", "firm": None, "clients": [{"name": 'ארגון אלמנות ויתומי צה"ל'}]},
    {"id": 4, "name": "רז נזרי", "firm": 'משרד עו"ד מ. פירון ושות\'', "clients": [{"name": "HOT"}]},
    {"id": 5, "name": "רחל בן דוד", "firm": "גלעד יחסי ממשל ולובינג", "clients": [{"name": "נופי דרור בע\"מ"}]},
    {"id": 6, "name": "אור דהן", "firm": 'ריפבליק יועצים בע"מ', "clients": [{"name": "מועצת המכינות הקדם צבאיות"}]},
    {"id": 7, "name": "יעל אבס-גויסקי", "firm": 'עו"ד גויסקי-קשרי ממשל', "clients": [{"name": "לשכת עורכי הדין בישראל"}]},
    {"id": 8, "name": "רנטה רינת בן אברהם", "firm": None, "clients": [{"name": "מועצה אזורית מנשה"}]},
]
REG.index()
REG.yes, REG.no = set(), {(9, "ניצן חן")}

CASES = [   # name, role, what they said, -> (number on the list or None, ground) or nothing
    ("מאיר אסרף", "שדלן, מייצג את הסתדרות המורים", "", (1, "label")),
    ("מאיר אסרף", 'עו"ד, היועץ המשפטי לארגון, ארגון עובדי צה"ל', "", (1, "client")),
    ("יהודה כהן", 'מנכ"ל התאחדות קבלנים מערכות כיבוי אש.', "", (2, "client")),
    ("יהודה כהן", "אביו של החייל החטוף נמרוד כהן", "", None),
    ("יהודה כהן", 'מנכ"ל הרבנות הראשית', "", None),
    ("יהודה כהן", "", "", None),
    ("יהודה כהן", "", "שלום, אני לוביסט ואני מלווה את הארגון", (2, "said")),
    ("יהודה כהן", "", "אני לא לוביסט, באתי כאזרח", None),
    ("ניצן בסל", 'לוביסט, ארגון אלמנות ויתומי צה"ל', "", (3, "label")),
    ("רז ניזרי", 'עו"ד, הוט מערכות תקשורת', "", (4, "client")),
    ("רחל בן דוד", "גלעד לובינג", "", (5, "firm")),
    ("רינה בר לוי", "שתדלנית, חברת תרופות", "", (None, "label")),
    ("רז נזרי שדלן", "נציג איגוד", "", (4, "label")),
    ("רז נזרי", "מערכות הסעה", "", None),
    ("זום", 'עו"ד, שדלנית', "", None),
    ("בני אברהם", 'מנכ"ל מועצה אזורית עמק יזרעאל', "", None),
    ("אור כהן", "מועצת המכינות הקדם צבאיות", "", None),
    ("יעל גויסקי", 'עו"ד, מלווה את המשפחות', 'עו"ד יעל גויסקי, אני מלווה את המשפחות בהתנדבות', None),
    ("יעל גויסקי אבס", "שלדן, יועצת קשרי ממשל, לשכת עורכי הדין", "", (7, "label")),
    ("אופיר פאר", "לוביסט ציבורי, לובי 99", "", (None, "label")),
    ("פלונית אלמונית", "שדלן, אימא לפצוע, עמותת לתת בראש", "", None),
    ("ניצן חן", "שדלן, לשכת העיתונות הממשלתית", "", None),
    ("דנה לוי", "מנהלת השדולה לזכויות הילד", "", None),
]
HEAD = """מוזמנים:
אפרת כהן
–
יועצת משפטית, חברת גמא
דן לוי – מנכ"ל, רשות המים
רון שגב
סמנכ"ל, ארגון הקבלנים
משתתפים (באמצעים מקוונים):
גלית בר
–
משרד האוצר
ייעוץ משפטי:
עידו בן יצחק
"""


def main():
    bad = []
    for name, role, words, want in CASES:
        found, _ = REG.identify(9, [(name, role, False)], {name: words})
        got = (found[0].get("id"), found[0]["ev"]) if found else None
        if got != want:
            bad.append(f"{name} | {role} | {words}: {got}, not {want}")
    G = guests(HEAD)
    if G != [("אפרת כהן", "יועצת משפטית, חברת גמא", False), ("דן לוי", 'מנכ"ל, רשות המים', False), ("רון שגב", 'סמנכ"ל, ארגון הקבלנים', False), ("גלית בר", "משרד האוצר", True)]:
        bad.append(f"the list of those invited: {G}")
    # a body that has a lobbyist: its own people are counted, and are not lobbyists
    heidi = {"id": 9, "name": "היידי מוזס", "firm": None, "clients": [{"name": "ישראל עצמאית"}]}
    if REG.client_in(heidi, "שדלנית עצמאית") or not REG.client_in(heidi, "שדלנית פורום ישראל עצמאית"):
        bad.append("a lobbyist who works alone is taken for a client by the name of 'independent'")
    rep = REG.represented([("א ב", 'יו"ר, הסתדרות המורים', False), ("מאיר אסרף", "שדלן, הסתדרות המורים", False)], [{"n": "מאיר אסרף"}])
    if [(r["o"], r["k"]) for r in rep] != [("הסתדרות המורים", 1)]:
        bad.append(f"bodies with a lobbyist: {rep}")
    for a, b, want in (("ניזרי רז", "רז נזרי", True), ("אמיר ירון", "אמיר ורון", False), ("רוני בונדי", "רון בונדי", True), ("הודיה כהן", "יהודה כהן", False), ("רועי אל רום", "רועי אלרום", True), ("אורלי בוני", "אורלי בן שמאי", False)):
        if (same(person(a), person(b)) >= 1) != want:
            bad.append(f"{a} and {b}: {same(person(a), person(b))}")
    for a, b, want in (("חברת החשמל", "רשות החשמל", False), ("חברת החשמל", 'מנכ"ל חברת החשמל', True), ('עמותת אמ"א', "אמא שכולה", False), ("ערוץ 9", "ערוץ הספורט", False), ("ערוץ 9", "ערוץ 9", True),
                       ("רגבים", "תנועת רגבים", True), ("ישראל עצמאית", "אזרחית עצמאית", False), ("מרכז השלטון המקומי בישראל", "מרכז השלטון המקומי", True), ("MAX", "מקס סטוק", False), ("HOT", "הוט", True)):
        if is_body(a, b) != want:
            bad.append(f"{a} in {b}: {not want}")
    if told("הלוביסטים האלה") or names_firm("ח.ב הקבינט ישראל בע\"מ", "מזכיר הממשלה") or not names_firm("ח.ב הקבינט ישראל בע\"מ", 'מנכ"ל "הקבינט"'):
        bad.append("firms and trades")
    print(len(CASES) + 19, "cases:", "all good" if not bad else f"{len(bad)} wrong")
    for b in bad:
        print("  " + b)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

"""Who was called to order, warned and sent out of a debate, on real lines from protocols. A wrong one is a claim
about a real person, so every rule that keeps somebody out is here with the case it was made for.

Run:  python tests/order_test.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
from collections import Counter  # noqa: E402

from order import Who, for_minutes, hand, kept, read, same_guest  # noqa: E402

PEOPLE = [(1, "מירב בן ארי", 2), (2, "אלמוג כהן", 1), (3, "טלי גוטליב", 2), (4, "יאיא (יאיר) פינק", 1), (5, "בנימין נתניהו", 1), (6, "יצחק פינדרוס", 1), (7, "קארין אלהרר", 2),
          (8, "שמחה רוטמן", 1), (9, "יצחק קרויזר", 1), (10, "חנמאל דורפמן", 1), (11, "אלי כהן", 1), (12, "לימור סון הר מלך", 2), (13, "גלעד קריב", 1), (14, "יבגני סובה", 1), (15, "אחמד טיבי", 1), (16, "שרן מרים השכל", 2), (17, "אושר שקלים", 1)]
NAMES = {n: i for i, n, _ in PEOPLE} | {"יאיא פינק": 4, "אלה כהן": 11}     # the list of members forgives spelling
WHO = Who(lambda n: NAMES.get(n), [(i, n) for i, n, _ in PEOPLE], [("איריס", 2), ("אלה", 2), ("מיכל", 2)])


def go(*lines, guests=(), here=None, plenum=False):
    """lines: 'c|name|words' for the chair, 'h' a heckle, 's' a speaker, 'm' a speaker who goes on, 'g' a guest"""
    tag = {"c": "יור", "h": "קריאה", "s": "דובר", "m": "דובר_המשך", "g": "אורח"}
    ev = [("turn", tag[k], n, [t]) for k, n, t in (x.split("|") for x in lines)]
    return read(ev, guests, here if here is not None else [n for _, n, _ in PEOPLE if n != "אלי כהן"], WHO, PEOPLE, plenum)


def short(E):
    return [(e["k"], e.get("p", e.get("n")), e.get("how")) for e in E]


C = "c|שמחה רוטמן|"
ONE = [   # the words of the chair after Karin Elharrar spoke -> what they are
    ("קארין, קריאה ראשונה.", [("call", 7, "name")]),
    ("קארין, אני קוראת אותך לסדר פעם שנייה.", [("call", 7, "name")]),
    ("קארין, קריאה שלישית, אנא צאי.", [("call", 7, "name"), ("out", 7, "name")]),
    ("קארין, צאי החוצה בבקשה.", [("out", 7, "name")]),
    ("נא להוציא את חברת הכנסת אלהרר מהאולם.", [("out", 7, "name")]),
    ("קארין, אם תמשיכי אני אוציא אותך.", [("warn", 7, "name")]),
    ("קארין, אני לא רוצה להוציא אותך.", [("warn", 7, "name")]),
    # a third call alone is not a removal: the chair may send out, and does not have to
    ("קארין, קריאה שלישית.", [("call", 7, "name")]),
    # the stage of a bill
    ("הצעת החוק אושרה בקריאה ראשונה.", []),
    ("אבל זה לא כרגע בקריאה ראשונה.", []),
    ("אולי עד הקריאה השלישית כבר תהיה החלטה.", []),
    # what was not done, asked, or said about everybody
    ("קארין, עד עכשיו בכל הדיון לא קראתי אותך לסדר.", []),
    ("מי שיפריע, אני אבקש להוציא אותו.", []),
    ("בהערה הבאה של מישהו הוא יוצא.", []),
    ("קארין, מה גרם לך לצאת?", []),
    ("אנחנו יוצאים עכשיו להפסקה, אז כולם לצאת החוצה בבקשה.", []),
    ("אתה יוצא להליך מכרזי, זה מה שאני רוצה להציע.", []),
    ("אתה מוצא את עצמך בלי תשובה.", []),
    ("קארין, אני לא יודע למה אתה מוצא עניין בזה.", []),
    ("קארין, תני לו את הזכות לדבר. אתה אומר דברים של טעם. אני רוצה שתצא בקריאה לחברים שלך.", []),
    ("קארין, אל תתפרצי לדברים שלי כי תצאי החוצה.", [("warn", 7, "name")]),
    ("קארין, עוד התפרצות אחת ואני מוציא אותך החוצה.", [("warn", 7, "name")]),
    ("קארין, עוד שנייה אני מוציא אותך.", [("warn", 7, "name")]),
    ("קארין, צאי החוצה כי את מפריעה.", [("out", 7, "name")]),
    ("קארין, תצאי בבקשה, תבדקי את המספרים ותחזרי.", []),
    ("קארין, את בקריאה שנייה, ועוד מילה אחת אני אבקש ממך לצאת.", [("call", 7, "name"), ("warn", 7, "name")]),
    ("קארין, את בקריאה שנייה, ועוד פעם אני מוציא אותך.", [("call", 7, "name"), ("warn", 7, "name")]),
    ("קארין, את בקריאה שנייה, בעוד שנייה את בחוץ.", [("call", 7, "name"), ("warn", 7, "name")]),
    ("קארין, צאי בבקשה, תחזרי בעוד דקה.", [("out", 7, "name")]),
    ("תודה לך קארין, את יוצאת מפה עוד יותר מודאגת.", []),
    ("קארין, תוציאי אותה לפועל.", []),
    ("צריך להוציא את הסעיף הזה מהנוסח.", []),
    ("אני קורא את עצמי לסדר.", []),
]


def main():
    bad = []

    def same(what, got, want):
        if got != want:
            bad.append(f"{what}\n    got  {got}\n    want {want}")

    for words, want in ONE:
        same(words, short(go("s|קארין אלהרר|אתם צריכים להתבייש לכם.", C + words, "s|יבגני סובה|אפשר להמשיך בדיון, אדוני?")), want)

    # said again to somebody who does not leave: one removal
    same("repeated", short(go("h|אלמוג כהן|תתביישו לכם", C + "אלמוג כהן, נא לצאת.", "h|אלמוג כהן|מה עשיתי?", C + "אלמוג, צא החוצה.")), [("out", 2, "name")])
    # the protocol says who left
    E = go("h|אלמוג כהן|…", C + "תוציאו אותו, בבקשה. (חבר הכנסת אלמוג כהן יוצא מאולם הוועדה)")
    same("recorded", (short(E), E and E[0].get("seen")), ([("out", 2, "name")], 1))
    # left by themself
    same("walked out", short(go("s|אלמוג כהן|אני לא מוכן לשמוע את זה. (חבר הכנסת אלמוג כהן יוצא מאולם הוועדה)", C + "תודה. נמשיך.")), [])
    same("walked out after a third call", [x for x in short(go("s|קארין אלהרר|תתביישו", C + "קארין, קריאה שלישית.", "s|קארין אלהרר|אני קמה ויוצאת. זו בושה. (חברת הכנסת קארין אלהרר יוצאת מאולם הוועדה)")) if x[0] == "out"], [])
    same("taken back", short(go("h|קארין אלהרר|כל אחד בזמנו", C + "קארין, תצאי החוצה לשתות מים.", "h|קארין אלהרר|למה?", C + "אני מכבד אותך, לא מוציא אותך.")), [])
    same("somebody else", [x for x in short(go("s|מירב בן ארי|היא מפריעה כל הדיון.", C + "מירב, קריאה שנייה. אל תובילי אותי לקריאה שלישית. אני מוציא אותה החוצה.", "s|מירב בן ארי|שתצא מפה.")) if x[0] == "out" and x[1] == 1], [])
    same("good, take her out", short(go("g|קריאה|אני יוצאת, נמאס", C + "טוב, תוציאו אותה.", "g|קריאה|הרגתם אותנו", guests=[("חנה לב טוב", "אימא")])), [("out", None, None)])
    # no name was said: known from the order of the speakers, and marked so
    same("by turn", short(go("g|איריס שפירא|זה לא דיון מעמיק.", C + "תצאי בבקשה.", "g|איריס שפירא|אין זכות דיבור לאזרחים.", guests=[("איריס שפירא", "החזית הפרלמנטרית")])), [("out", "איריס שפירא", "turn")])
    # somebody defends the one who was sent out, and is not the one
    same("defender", short(go("h|קריאה|בושה!", C + "תוציאו אותו בבקשה.", "s|גלעד קריב|למה להוציא אותו? הוא לא עשה כלום.")), [("out", None, None)])
    # the chair names the heckler, and the speaker goes on
    same("the speaker stays", short(go("h|יאיא פינק|מתי אתה מפטר אותם?", "s|בנימין נתניהו|אתה תשמע.", "c|יצחק פינדרוס|חבר הכנסת יאיא פינק, תודה רבה. אתה נקרא לסדר פעם שלישית. נא לצאת.", "m|בנימין נתניהו|אתה תשמע.", plenum=True)),
         [("call", 4, "name"), ("out", 4, "name")])
    # "out!" and a name of whoever is given the floor
    same("the next speaker", [x for x in short(go("s|יצחק קרויזר|תני לקולות האלה להישמע", "c|מירב בן ארי|החוצה. חנמאל. הוא לא ידבר אליי ככה.", "s|יצחק קרויזר|למה אני?")) if x[1] == 10], [])
    # two at once
    same("two", [x for x in short(go("h|לימור סון הר מלך|די כבר", "h|יצחק קרויזר|…", "c|מירב בן ארי|סון הר מלך, קריאה שלישית. קרויזר, קריאה שלישית. נא להוציא אותם מהאולם.", plenum=True)) if x[0] == "out"],
         [("out", 12, "name"), ("out", 9, "name")])
    # a guest is not the member with nearly the same name
    same("a guest", short(go("g|אלה כהן|תקשיבו לנו", C + "אלה, צאי החוצה בבקשה.", guests=[("אלה כהן", "עמותת הורים")], here=["קארין אלהרר"])), [("out", "אלה כהן", "name")])

    # a recess because of a commotion, and one that is not
    row = ["s|יבגני סובה|ההחלטה הזאת היא פגיעה קשה בציבור שלם, ואתם יודעים את זה היטב ובכל זאת ממשיכים להצביע בעדה כל פעם מחדש"] + \
          ["h|טלי גוטליב|שקרן, אתה לא תגיד את זה כאן", "m|יבגני סובה|תנו לי לסיים"] * 5
    E = go(*row, C + "אני עושה הפסקה של שתי דקות כדי שהרוחות יירגעו.")
    same("recess", short(E), [("halt", 3, "count")])
    same("recess: who spoke, who cut in", E and (E[0].get("on"), E[0].get("cut"), E[0].get("said"), E[0].get("m")), (14, [[3, 5]], 1, 2))
    same("recess: lunch", short(go(*row, C + "תודה. אנחנו יוצאים להפסקת צהריים של שעה.")), [])
    same("recess: a wording", short(go("s|יבגני סובה|זה לא ברור.", C + "חמש דקות הפסקה, תגמרו את הניסוח.")), [])
    same("recess: a threat", short(go(*row, C + "עוד פעם אחת אתם מפריעים ואני עוצר את הדיון.")), [])

    # a recess after an argument of the chair with one person, and after a shout of somebody else
    row = ["h|קארין אלהרר|זו דוגמה נוראית", C + "קארין, מספיק.", "h|קארין אלהרר|לא, זו דוגמה", C + "אבל קארין, מספיק.", "h|קארין אלהרר|בשבילך"]
    same("recess: one person", [(x, e.get("cx", [[0]])[-1][0]) for e in go(*row, C + "חמש דקות הפסקה.") if e["k"] == "halt" for x in short([e])], [(("halt", 7, "name"), 7)])
    E = go(C + "קארין, אני לא מוכן להתפרצויות האלה.", "s|יבגני סובה|איך אתה מדבר?", C + "אנחנו נצא להפסקה של חמש דקות.")
    same("recess: nobody in particular", short([e for e in E if e["k"] == "halt"]), [("halt", None, None)])
    E = go("s|יבגני סובה|הסכום הוא מאה מיליון.", C + "טלי, קריאה ראשונה.", "s|יבגני סובה|והוא יתחלק כך.", C + "כן.", "s|יבגני סובה|בין כולם.", C + "אני עוצר את הדיון. מי שמפריע עכשיו ייצא.")
    same("recess: the one who answers", short([e for e in E if e["k"] == "halt"]), [("halt", None, None)])
    same("recess: for the translation", short(go("h|קארין אלהרר|די כבר", C + "קארין, די. יש כאן תרגום. אנחנו ניקח כל כמה שניות הפסקה.")), [])
    # the protocol has nothing of what she did: it says so, with what there is around it
    E = [e for e in go("g|נגה לוי|לא ניתנה לנו אפשרות להתייחס.", *["s|יבגני סובה|סעיף ועוד סעיף.", C + "כן."] * 7, "s|יבגני סובה|אני ממשיך לקרוא.", C + "נגה, צאי לחמש דקות.", "s|קארין אלהרר|מה היא אמרה?", C + "אף אחד לא מפריע.", "s|יבגני סובה|סעיף שש.") if e["k"] == "out"]
    same("nothing was recorded", [(e["n"], e.get("nr"), e.get("pv"), [w for w, _, _ in e["nx"]]) for e in E], [("נגה לוי", 1, "לא ניתנה לנו אפשרות להתייחס.", [7, 8])])
    # a name that has a word of the rules in it: גלעד has עד, and אושר is also "approved"
    same("the name Gilad", [(e["k"], e.get("p"), e.get("c")) for e in go("h|גלעד קריב|בושה!", C + "גלעד קריב, אתה בקריאה שנייה ועוד רגע בקריאה שלישית.", C + "תודה.", C + "חבר הכנסת גלעד קריב, קריאה שלישית. בבקשה החוצה.")], [("call", 13, 2), ("call", 13, 3), ("out", 13, None)])
    same("in a moment the third", [e.get("c") for e in go("h|גלעד קריב|בושה!", C + "גלעד קריב, אתה בקריאה שנייה ועוד רגע בקריאה שלישית.")], [2])
    same("the name Osher", short(go("h|אושר שקלים|בושה!", C + "אושר, קריאה ראשונה.")), [("call", 17, "name")])
    same("several shouted", [e.get("sh") for e in go("h|גלעד קריב|בושה!", "h|קריאות|- - -", C + "די.", "h|קריאות|- - -", C + "קריב, צא החוצה.") if e["k"] == "out"], [2])
    # words that look like an order and are not one, or are to somebody else. Found by reading every guest who was sent out once
    for w in ("דבורה, אתה רץ החוצה. מי יכולה להיפגש איתה?", "זה הבנתי. תוציאי את זה, דבורה. אני שואלת שאלות פשוטות.", "לא, דבורה, זה בדיוק להוציא אנשים החוצה.",
              "דבורה, חמש דקות הפסקה. תחשבי על זה ספציפית ותחזרי אלינו עם תשובה."):
        same("not out: " + w, [x for x in short(go("g|דבורה לוי|המספרים אצלנו.", C + w)) if x[0] == "out"], [])
    same("out: a surname like a thing", short(go("h|שרן מרים השכל|בושה!", C + "להוציא החוצה את השכל, בבקשה."))[-1:], [("out", 16, "name")])
    same("out: please, and the name", [x[::2] for x in short(go("h|קארין אלהרר|בושה!", C + "בבקשה, קארין. בבקשה, להוציא אותה."))], [("out", "name")])
    same("still a warning", [x[0] for x in short(go("h|קארין אלהרר|די כבר", C + "קארין, את יוצאת החוצה. עוד רגע."))], ["warn"])
    E = go("g|פנחס גורט|אני רוצה להסביר.", "h|קארין אלהרר|שקר!", C + "תפסיקו לצעוק. כן, פנחס. את מוזמנת לצאת. קריאה שלישית.", "h|קארין אלהרר|על מה?", C + "כי את מפריעה לפנחס לדבר. החוצה. תודה רבה.")
    same("the one who was interrupted was not sent out", [e for e in E if "פנחס" in str(e.get("n"))], [])
    # the exchange before a removal: who spoke, who cut in, and how many calls there were
    E = [e for e in go("s|יבגני סובה|אני רוצה להסביר את הסעיף.", "h|קארין אלהרר|שקר!", C + "קארין, קריאה ראשונה.", "h|קארין אלהרר|…", "s|יבגני סובה|אז הסעיף אומר כך.",
                       "h|קארין אלהרר|תתבייש לך", C + "קארין, קריאה שלישית. צאי בבקשה.", "h|קארין אלהרר|אני יוצאת, תתביישו") if e["k"] == "out"]
    same("exchange", [(e["cx"][0][1], [x[2] for x in e["cx"]], e["bf"], e["af"]) for e in E], [("אני רוצה להסביר את הסעיף.", [0, 2, 1, 0, 2], [2, 0], "אני יוצאת, תתביישו")])
    # the chairs: only who is far above the mean
    from build import heavy_hand
    same("heavy hand", [heavy_hand(z) for z in (-1, 0, 1, 1.5, 7)], [0, 0, 0, 15, 30])
    L = hand(Counter({i: 20 for i in range(1, 11)}), Counter({1: 100}))
    same("the chairs compared", (L["l"][0][:4], L["l"][0][4] > 1, L["l"][1][4] < 0, hand(Counter({1: 50}), Counter())), ([1, 20, 100, 5.0], True, True, None))
    # a break for one person, and not for the debate
    for words in ("קארין אלהרר, את בקריאה שלישית. חמש דקות הפסקה.", "אלהרר, קריאה שלישית, חמש דקות הפסקה.", "קארין, 5 דקות הפסקה ותחזרי. תודה."):
        E = [e for e in go("h|קארין אלהרר|תתביישו לכם", C + words, "s|יבגני סובה|אפשר להמשיך?") if e["k"] in ("out", "halt")]
        same(words, [(*x, e.get("m")) for x, e in zip(short(E), E)], [("out", 7, "name", 5)])

    for s, m in (("צא החוצה ל-10 דקות", 10), ("צאי לחמש דקות", 5), ("תצא לרבע שעה", 15), ("נא לצאת", None)):
        same(s, for_minutes(s), m)
    same("kept", kept([{"k": "call", "p": 1, "q": "x", "i": 3}, {"k": "out", "p": 1, "q": "x", "i": 4}]), [{"k": "call", "p": 1}, {"k": "out", "p": 1, "q": "x"}])
    # one guest in two spellings, and two people
    same("one guest", same_guest({"n": "אסף גרינבאום", "r": "איגוד הבמאים"}, {"n": "אסף גרינבוים", "r": "נציג, איגוד הבמאים"}), True)
    same("two guests", same_guest({"n": "מיכל לביא", "r": "תושבת הנגב"}, {"n": "מיכל פליישר", "r": "איגוד התסריטאים"}), False)
    # the chair stops one person by name, and the order is for another
    for name, words in (("איציק בונצל", "רגע איציק. נא לצאת מן הוועדה."), ("יהודה כהן", "יהודה, בבקשה לא לעזור לי. נא לצאת בבקשה.")):
        E = go(f"g|{name}|אל תעני לי.", C + words, "g|דלית כסלו ספקטור|זה בדיוק מה שאתם עושים.")
        same(words, [e.get("n") for e in E if e["k"] == "out" and e.get("how") == "name"], [])
    same("a call after it is theirs", short(go("s|קארין אלהרר|תספיקי.", C + "רגע, קארין. את בקריאה שנייה.")), [("call", 7, "name")])
    same("one more and you are out", short(go("g|מרב סבירסקי|תתנצל.", C + "מרב, התפרצות נוספת ואת תצאי. אני מתנצל.")), [("warn", "מרב סבירסקי", "name")])
    # one guest whom the protocol spells in two ways
    G = [("שפרה שחר", "מנכ\"לית"), ("מצליח שבתאי", "נהגי המוניות"), ("אילה מצגר", "")]
    same("a surname misspelled", short(go("g|שפרה שחם|עשיתם את זה?", C + "די, שפרה, תצאי החוצה.", guests=G)), [("out", "שפרה שחר", "name")])
    same("the note misspells", short(go("g|אילה מצגר|איפה החוק?", C + "סדרנים, תוציאו אותה.", "g|אילה מצגר|ביי. (איליה מצגר יוצאת מאולם הוועדה)", guests=G)), [("out", "אילה מצגר", "name")])
    same("the note turns the name round", short(go("g|מצליח שבתאי|הייתה ועדה.", C + "צא החוצה לחמש דקות.", "g|מצליח שבתאי|בסדר. (שבתאי מצליח יוצא מאולם הוועדה)", guests=G)), [("out", "מצליח שבתאי", "name")])
    same("two people, not one", len({e["n"] for e in go("g|דנה לוי|לא.", C + "דנה לוי, צאי החוצה.", "g|דני לוי|למה?", C + "דני לוי, צא החוצה.", guests=[("דני לוי", "א")])}), 2)
    # said twice, and one removal: nobody saw them leave and they went on talking, or they came in only to vote
    outs = lambda *T, **kw: sum(e["k"] == "out" for e in go(*T, **kw))
    OUT, MORE, REST = C + "קארין, קריאה שלישית, צאי החוצה.", "s|קארין אלהרר|אני לא יוצאת.", "s|יבגני סובה|אני ממשיך."
    LEAVES = "s|קארין אלהרר|בושה. (חברת הכנסת קארין אלהרר יוצאת מאולם הוועדה)"
    same("never left", outs(OUT, *[MORE, REST] * 20, OUT), 1)
    same("quiet for long, and sent out again", outs(OUT, MORE, *[REST] * 40, MORE, OUT), 2)
    same("left, came back, and sent out again", outs(OUT, LEAVES, *[MORE, REST] * 20, OUT), 2)
    same("only to vote", outs(OUT, LEAVES, *[REST] * 20, C + "נא להכניס את קארין אלהרר להצבעה.", "s|קארין אלהרר|נגד.", C + "נא להוציא את קארין אלהרר."), 1)
    same("another one came to vote", outs(OUT, LEAVES, *[REST] * 20, C + "נא להכניס את מירב בן ארי להצבעה.", MORE, C + "נא להוציא את קארין אלהרר."), 2)
    for words in ("אל תפריעי לי, את תצאי החוצה.", "אני אקרא אותך שלוש קריאות ואת תצאי."):
        same(words, outs("s|קארין אלהרר|בריון.", C + words), 0)
    # a break because of a gag order is not a commotion
    same("gag order", [e["k"] for e in go("s|קארין אלהרר|הוא העסיק אותו.", C + "קארין, די.", "s|קארין אלהרר|מדברים עליו.", C + "קארין, די. אני מוציא את הישיבה להפסקה.", C + "שבנו. היועץ המשפטי יאמר כמה דברים על צו איסור הפרסום.")], [])

    print("\n".join(bad) or "order: all as they should be")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()

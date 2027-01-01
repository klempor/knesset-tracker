"""Order in the debates: whom the chair called to order, warned, and sent out, in the chair's own words.

Read from the official protocols, like everything in protocols.py: no model, only fixed rules, and every
event keeps the quotation it was read from. Four kinds:

  call   the chair called somebody to order ("אני קורא אותך לסדר פעם שנייה", "יוראי, קריאה ראשונה")
  warn   the chair said that the next step is out ("אם תמשיך אני אוציא אותך")
  out    the chair told somebody to leave, or had them taken out ("צא החוצה", "נא להוציא אותו"), or the
         protocol itself says that they were taken out ("מוצא מאולם הוועדה")
  halt   the chair stopped the debate for a while because of a commotion. Most recesses are not that (lunch, a
         vote, a wording to agree on), so one counts only when the chair says so ("שתי דקות הפסקה כדי שהרוחות
         יירגעו"), or when it comes right on top of a removal, calls to order or a storm of interruptions and no
         other reason is given. Kept with it: who was speaking and what they said before the first interruption,
         who interrupted and how many times. Whether the reaction was in proportion is for the reader to judge

What is NOT a removal: a third call to order alone (by section 42 of the Rules the chair MAY then remove, and
often does not), a walkout ("יוצא מאולם הוועדה" with no order before it), a question ("you want me to take you
out?"), or a request to everybody to leave. Repeating the order to somebody who does not leave is one removal.

Whom it was said to, and how we know ("how"):
  name   the chair said the name, or the protocol wrote who left
  turn   no name was said, and the order came right after this person's words, and nobody else's fit
  count  only for a recess: one person interrupted at least four times before it, and twice as often as
         anybody else or as much as all the others together
Otherwise the event is kept without a person: a wrong name is worse than a missing one.

Run:  python pipeline/order.py          site/d/order.json and site/d/o/*, from what is already known (no network)
      python pipeline/order.py --scan   also reads every protocol of the earlier Knesset, once. The documents
                                        are kept in data/raw/protocols_old; downloading them takes about 40 minutes
"""
import gzip
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CHAIR = ("יור", "ור")

# ---- words

_E = r"(?![א-ת\"'])"          # the end of a word
_B = r"(?<![א-ת\"'])"         # the start of one
ORD = {"ראשונה": 1, "שנייה": 2, "שניה": 2, "שלישית": 3, "רביעית": 4}
_N = r"(ראשונה|שנייה|שניה|שלישית|רביעית)"
_MIN = r"(?:חמש|עשר|\d+|רבע|חצי|כמה|שעה|שעתיים|דקה|דקות|דקותיים|שתי|שלוש|שבע|עשרים|סוף|סיבוב|נשום|להירגע|תירגע|לשתות|תשתה)"
_PLACE = r"(?:ה?אולם|ה?חדר|ה?וועדה|ה?דיון|כאן|פה|ה?מליאה|ה?ישיבה)"
_OUT = rf"(?:החוצה{_E}|בבקשה|מייד|מיד{_E}|עכשיו|נא{_E}|כבר|מ{_PLACE}|מן ה|את ה(?:אולם|חדר)|ל-?{_MIN}|{_MIN} דקות)"

# the order itself, said to one person
GO = re.compile(rf"{_B}(?:צא|צאי){_E}(?=[ ,]*(?:{_OUT}|[.!,…]|$))"
                rf"|{_B}(?:תצא|תצאי){_E}(?= (?:{_OUT}))|{_B}(?:תצא|תצאי)[.!]?$"
                rf"|{_B}(?:נא|מבקשת? ממך|מבקשת?|אבקש ממך|אבקש|מתבקשת?|בבקשה,?) לצאת{_E}(?=[ ,]*(?:{_OUT}|[.!,]|$))|^(?:[^ ]+, |אז |חבר הכנסת [^ ]+ |חברת הכנסת [^ ]+ ){{0,3}}לצאת (?:{_OUT})"
                rf"|(?:רוצה|מבקשת?|אבקש) ש(?:תצא|תצאי){_E}(?=[ ,]*(?:{_OUT}|[.!,]|$))")
OUTSIDE = re.compile(rf"{_B}החוצה{_E}")
THROW = re.compile(rf"(?:^|[ ,])(?:נא ל|בבקשה ל|מבקשת? ל|אבקש ל|ל)?(?:הוציא|הרחיק){_E}|{_B}(?:תוציאו|הוציאו|תוציא|תוציאי|הרחיקו|תרחיקו|שיוציאו|תלוו){_E}")
NOW = re.compile(rf"{_B}(?:אני )?(?:מוציאה?|מרחיקה?) (?:אותך|אותו|אותה){_E}|{_B}(?:אתה|את) (?:מורחקת?|מוצאת?(?= (?:מ(?:ה|מנ)|החוצה|בזאת)|[.!,]|$)|יוצאת? (?:החוצה|מה(?:אולם|חדר|וועדה|דיון)|עכשיו|מפה|מכאן)(?! (?:עוד )?יותר)|בחוץ)")
OBJ = re.compile(rf"{_B}(?:אותך|אותו|אותה|את){_E}")
WILL = re.compile(rf"{_B}ש?(?:אוציא|נוציא|ארחיק|יוציאו) אותך{_E}|{_B}(?:אתה|את) (?:תצא|תצאי|תהיה בחוץ|תהיי בחוץ)|{_B}להוציא אותך|{_B}(?:להרחיק אותך)|שאוציא אותך")
NOT = re.compile(rf"{_B}ו?(?:לא|אל|בלי|אין|מבלי|שלא)(?: [א-ת]+)? (?:[א-ת]?להוציא|מוציאה?|אוציא|תצאי?|לצאת|צאי?|להרחיק|הוצאתי|יוצאת?|נוציא|תוציאו?|יוציאו|החוצה|קוראת?|קראתי|אקרא)")
IF = re.compile(rf"{_B}(?:ו?אם|בפעם הבאה|הפעם הבאה|פעם הבאה|ב?עוד (?:שנייה|שניה|רגע|דקה) (?:אתה|את|אני)|אם היית|ו?עוד (?:פעם|הערה|מילה|קריאה|משפט|צעקה|דקה|שנייה|שניה|רגע|התפרצות|הפרעה|[א-ת]+ אח[תד])|כי (?:אתה |את )?תצאי?|או ש|אחרת|איאלץ|אאלץ|אצטרך|אהיה חייבת?|ייאלץ|תיכף|תכף|עוד מעט|עומדת?|כל מי|כל אחד|כאשר|אילו|לו){_E}"
                rf"|{_B}(?:מי ש|לפני ש|כש[א-ת]|במקום ש|או ש|ח\"כ ש|עד ש)|{_B}(?:ב[א-ת]+|[א-ת]+|ה[א-ת]+) הבאה{_E}|{_B}על כל {_E}|{_B}כל (?:הערה|הפרעה|מילה)|{_B}[א-ת]+ נוספת,? ו?(?:את|אתה|אני){_E}"
                rf"|{_B}(?:שלוש|שלושה) קריאות,? ו(?:את|אתה|אז){_E}|^אל תפריעי? לי, (?:את|אתה) תצאי?{_E}")
# somebody who was sent out is brought in to vote, by the chair or by the secretary who reads the names
CALL_IN = re.compile(r"(?:להכניס|לקרוא|לאפשר)(?: גם)? (?:את |ל)|\(קור(?:א|את) בשם ")
WISH = re.compile(rf"{_B}(?:רוצה לצאת|לא רוצה|לא הייתי רוצה|חבל ש|אל תגרמ|אל תאלצ|אתה רוצה ש|את רוצה ש|רוצה ש(?:אני )?(?:אוציא|יוציאו)|מחפשת?|מבקשת? שיוציאו)")
ERRAND = re.compile(r"(?:^|[ ,])ו?(?:דברו?|תדברי?|תבררי?|תבדקי?|תבדוק|תתקשרי?|תתייעצי?|תביאי?|תחשבי?|תחשוב)(?![א-ת])|להיפגש אית|ל?פגוש אות")     # sent out to do something
LATER = re.compile(r"^(?:עוד רגע|עוד שנייה|עוד שניה|פעם אחרונה|אזהרה אחרונה|זו אזהרה)")      # right after the order: it is still a warning
YOU_F = re.compile(rf"{_B}את (?!ה|חברת|זאת)[א-ת]+[הת]{_E}|{_B}(?:תפסיקי|תפריעי|תצאי|צאי|גברתי){_E}")
YOU_M = re.compile(rf"{_B}(?:אתה|אדוני|תפסיק|תפריע|תצא|צא){_E}")
# a name that stops somebody who is not the one sent out: "רגע, איציק. נא לצאת", "יהודה, לא לעזור לי. נא לצאת"
ASIDE = re.compile(rf"^(?:רק )?(?:רגע|שנייה|שניה),? [^ ]+(?: [^ ]+)?[.!,]?$|{_B}(?:לא|אל|בלי) (?:לעזור|תעזור|תעזרי|עזרה){_E}")
GAG = re.compile(r"איסור ה?פרסום|איסורי ה?פרסום|חיסיון|חסוי")     # a break because of what may not be said in public, not a commotion
PAST = re.compile(rf"{_B}(?:הוצאתי|הוצאנו|הרחקתי|יצא|יצאת|הוצאת){_E}")
PLURAL = re.compile(rf"{_B}(?:צאו|תצאו|אתכם|אותם|אותן|כולכם|כולם|שניכם|חברים|רבותיי?|אנשים|הם|משפחות|האורחים){_E}")

# a call to order. "קריאה ראשונה" is also a stage of a bill, so the bare words count only in a short sentence
SEDER = re.compile(rf"{_B}(?:אתה|את) נקראת? לסדר{_E}|(?:קוראת?|קראתי|אקרא|נקרא) (?:אותך |אותו |אותה |לך |לו |לה |ל[^.,]{{2,40}}? |את [^.,]{{2,40}}? |ה?חברת? הכנסת [^.,]{{2,30}}? |פעם [א-ת]+ )?(?:בקריאה [א-ת]+ )?לסדר{_E}|{_B}קריאה{_E}(?: [א-ת]+)? לסדר{_E}")
ORDINAL = re.compile(rf"(?<![א-ת])(?:ב?קריאה|ב?פעם|ב?פעם ה|וזו קריאה|זו קריאה) ?ה?{_N}{_E}")
READING = re.compile(rf"(?<![א-ת])ב?ה?קריאה ה?{_N}{_E}")
CALLS = re.compile(rf"קוראת? (?:לך|אותך|ל[א-ת]+) ב?ל?קריאה ה?{_N}|{_B}(?:אתה|את) בקריאה {_N}{_E}")
BILL = re.compile(r"הצעת|הצעות|החוק|לחוק|חוקים|הכנה|בהכנה|מליאה|נוסח|עבר[הו]?\b|אושר(?! שקלים|,? (?:ב?קריאה|אתה))|לאשר|הצבע|להצביע|נצביע|מצביע|שנייה ושלישית|שניה ושלישית|שנייה והשלישית|טרומית|רוויזי|הסתייג|לקראת|סעיף|דיון ב|בין ה?קריאה|לקרי|שאני|שאנחנו|מאז|בפעם הקודמת|בשלב")
SPOKE = re.compile(r"הייתי|היית|היינו|בכנסת הקודמת|פעם קודמת|בוועדה אחרת|אתמול|כבר הייתה?|כמו שקראתי|למה (?:אתה|את|לא)|נקראתי|סיפר|אמרתי")

TITLE = r"(?:ה?חברת? ה?כנסת|חה\"כ|ח\"כ|השר(?:ה)?|סג(?:ן|נית) השר(?:ה)?|אדוני|גברתי|גבירתי|מר|גברת|גב'|הגברת|עו\"ד|עורכת? הדין|ד\"ר|פרופ'|הרב|היו\"ר|ידידי|חברי|חברתי)"
TITLED = re.compile(rf"^{TITLE}$")
# first names and surnames that are also everyday words: taken for a name only when the chair turns to them
WEAK = {"שלי", "גם", "די", "בר", "טוב", "אור", "גל", "חן", "שיר", "שחר", "אבי", "בן", "רון", "עדי", "ניר", "רם", "עוז", "נועם", "שי", "דור", "טל", "לי", "אורי", "ישר", "חי", "כהן", "לוי",
        "מור", "יפה", "ברק", "צור", "סער", "פרץ", "גלעד", "תמיר", "עמית", "מתן", "יאיר", "אמיר", "אלון", "שלום", "רז", "נאור", "הדר", "חזן", "דוד", "בוסו", "סבן"}
NEVER = {"את", "אתה", "לא", "כן", "די", "גם", "אני", "הוא", "היא", "מה", "זה", "זו", "תודה", "בבקשה", "עוד", "על", "של", "או", "אם", "כל", "טוב", "יש", "אין", "עם", "בן", "אל", "אבו", "בת", "חבר", "חברת", "הכנסת", "השר", "השרה", "היושב", "ראש", "קריאה", "קריאות", "הדובר", "הדוברת", "יושב", "יושבת", "רב", "ועדת", "משרד", "שר", "שרת", "סגן", "סגנית", "מר", "לי", "לו", "לה"}
# words after which a name at the start of a sentence is somebody the chair turns to
TURNS = re.compile(r"^(?:ראשונה|שנייה|שניה|שלישית|צאי?|תצאי?|לצאת|החוצה|קריאה|בקריאה|אני|די|את|אתה|פעם|בפעם|נא|מספיק|בבקשה|יוצאת?|לא|עכשיו|חמש|עשר|חמישה)$")

# a second sentence that goes on with the order ("צא בבקשה. יוראי, צא"), or a name and nothing more
ALSO = re.compile(rf"^(?!.*(?:תמשיכ|המשיכ|רשות|לא צריך|בבקשה,? [א-ת]+ [א-ת]+[.]?$))(?![^ ]+(?: [^ ]+)?,? (?:בבקשה|כן)[.!]?$)"
                  rf"(?:.*{_B}(?:צאי?|תצאי?|לצאת|להוציא|תוציאו|הוציאו|החוצה|קריאה|לסדר|די|מספיק|מפריעה?|להפריע){_E}.*|[^ ,]+(?: [^ ,]+)?[.!]?)$")
# what the person themself says around the order, and what somebody who defends them says
ME = re.compile(rf"(?:להוציא|מוציאה?|תוציאי?|הוצאת|תוציאו|שתוציאי?|מרחיקה?|יוציאו|שיוציאו) אותי{_E}|{_B}אני (?:אצא|יוצאת?|לא יוצאת?|לא אצא|כבר יוצאת?)|{_B}יצאתי{_E}|{_B}(?:למה|על מה) (?:אני|אותי|לי){_E}|מה עשיתי")
DEFEND = re.compile(rf"{_B}(?:הוא|היא) (?:עשה|עשתה|עושה|לא|בסדר|צודקת?|רק|חברת?|נציגת?)|{_B}(?:עזוב|עזבי|תעזוב|תשאיר|תן ל|תני ל|למה) ?(?:אותו|אותה|לו|לה){_E}|{_B}למה (?:הוא|היא|להוציא אות[וה])|(?:מוציאה?|להוציא|הוצאת) (?:אותו|אותה)")
ABOUT = re.compile(rf"לשמוע (?:אותו|אותה)|{_B}(?:הוא|היא) (?:כל הזמן )?(?:מפריעה?|הפריעה?|לא יכולה?)|לא (?:יכולה? )?להפריע ל|מפריעה? ל(?!י{_E}|נו{_E})[א-ת]")
LEFT = re.compile(r"\(([^()]{3,140}?)\s(יוצאת?|יוצאים|מוצאת?|מוצאים|הוצאה?|הוצאו|הורחקה?|מורחקת?)(?:\s+(?:מ[^()]{2,40}|את ה[^()]{2,30}|החוצה[^()]{0,30}))\)")
TOOK = re.compile(r"^(?:מוצאת?|מוצאים|הוצאה?|הוצאו|הורחקה?|מורחקת?)$")
MANY = re.compile(r"^(?:יוצאים|מוצאים|הוצאו)$")

# ---- a recess

_NUM = r"(?:\d+|חמש|עשר|שלוש|שתי|שבע|רבע|חצי|כמה|עשרים|דקה|דקותיים|קצרה|קצרצרה)"
HALT = re.compile(rf"{_B}(?:יוצאים|נצא|אצא|יוצאת?|יצאה|מכריזה? על|עושה|נעשה|עושים|לוקחים|ניקח|לוקחת?|נעצור ל|עוצרים ל)(?: [^ .]+){{0,3}} ?ל?ה?הפסק[הת]{_E}|^(?:[^ ]+ ){{0,3}}{_NUM}(?: דקות)? הפסקה{_E}"
                  rf"|{_B}הפסקה (?:של |ל-?){_NUM}|^(?:רבותיי?,? |חברים,? |טוב,? |אוקיי,? )?הפסקה[.!]?$|{_B}אני (?:מפסיקה?|עוצרת?) (?:כרגע |עכשיו |כאן |רגע )?את (?:הישיבה|הדיון)"
                  rf"|{_B}מוציאה? את (?:כל )?(?:הישיבה|הדיון|הוועדה) להפסקה|{_B}סוגרת? את (?:הישיבה|הדיון) ל")
# the chair turns to one person before the recess
STOP = re.compile(rf"{_B}(?:מספיק|וזהו|די|תפסיקי?|להפסיק|שקט|מפריעה?|להפריע|תפריעי?|להתפרצויות|התפרצויות|תתפרצי?|לצעוק|צועקת?|תצעקי?|תירגעי?|לסדר|בקריאה|קריאה (?:ראשונה|שנייה|שניה|שלישית)){_E}")
HALT_ALL = re.compile(rf"{_B}(?:יוצאים|נצא|אצא|יוצאת?|עושה|נעשה|עושים|לוקחים|ניקח|מכריזה?|נעצור|רבותיי?|חברים|אנחנו|אני){_E}")
NO_HALT = re.compile(rf"{_B}(?:לא|בלי|אין|אחרי|לאחר|לפני|תהיה|הייתה|היתה|אם|עד ש|אפשר|בהפסקה|מההפסקה|(?!כשיירגע|כשיהיו)כש[א-ת]+|ואז|אחר כך|אולי|תכף|תיכף|עוד מעט|עוד פעם|עוד הערה|מבקשת?|נתתי|קח|קחו|בשעה|ביקש[הו]?){_E}|{_B}עד ש|{_B}ב-\d+:\d+ נצא")
RIOT = re.compile(rf"{_B}[ובהלשכמ]*(?:צעקות|צועקים|צועקת?|לצעוק|תצעקו?|תצעקי|צורחים|צורחת?|יירגעו|תירגעו?|תירגעי|להירגע|רגיעה|מהומה|בלגן|בלאגן|באלגן|קרקס|תתקררו|להתקרר|הרוחות|התפרצויות|ההפרעות|מפריעים|ביזיון){_E}"
                  rf"|אי אפשר (?:לנהל|ככה|כך|להמשיך|לקיים)|[כב](?:כה|ך) אי אפשר|בקצב הזה|(?:לדבר|מדברים|מתנהל|להמשיך|דיון) ככה|מי שמפריע|הערות ביניים|לא (?:מוכן|מוכנה|יכולה?) ל(?:התפרצויות|קבל פיצוץ|נהל)|כשיהיו סדרנים|לא (?:מוציאה?|אוציא) חברי כנסת")
MOVED = re.compile(r"נוגע ללב|מרגש|כואב|קשות|לא נמצא איתנו|תרגום|כל כמה")      # a break because of what was told, or nobody to go on with
OTHER = re.compile(r"התייעצות|נחכה|אפשרות לצאת|הודעה|מזכירות|סדר.היום|הנחיה|הישמעו|כבר חוזר|איזה עניין|לאחר מכן|הבאה|לסכם|תועבר|שיחה|שיח של|להתייעץ|נוסח|ניסוח|תנסחו|הצבע|נצביע|להצביע|רוויזי|צהריים|תפילה|מנחה|מליאה|חדר הוועדה|המסדרת|לוועדה|הקולות|לדיון הבא|דיון הבא|להתרענ|התרעננ|קפה|לאכול|אוכל|סיגריה|האוצר|תחשבו|תשבו|פתרון|תגיע|יגיע|שעתיים|שעה וחצי|חצי שעה|שעה{_E}".replace("{_E}", _E))

LONG = {"חמש": 5, "חמישה": 5, "עשר": 10, "עשרים": 20, "שלוש": 3, "שתי": 2, "שבע": 7, "רבע": 15, "חצי": 30, "דקה": 1, "דקותיים": 2, "שעתיים": 120, "שלושים": 30, "חמש-עשרה": 15}


def for_minutes(s):
    """'צא החוצה ל-10 דקות' -> 10"""
    m = re.search(r"(?:ל-?|ל- |^|[ ,])(\d{1,2}) ?(?:דקות|דק')", s)
    if m:
        return int(m[1])
    if re.search(r"(?:ל|ה)?רבע שעה", s):
        return 15
    if re.search(r"(?:ל|ה)?חצי שעה", s):
        return 30
    if re.search(r"לשעתיים", s):
        return 120
    if re.search(r"(?<![א-ת])לשעה(?![א-ת])", s):
        return 60
    m = re.search(r"(?<![א-ת])ל?(חמש|עשר|עשרים|שלוש|שתי|שבע) דקות", s)
    return LONG[m[1]] if m else None


def plain(s):
    return s.replace("״", '"').replace("”", '"').replace("“", '"').replace("׳", "'").replace("’", "'").replace("''", '"')


def one_off(a, b):
    """Two words that differ by one letter: another, one more or one less"""
    if len(a) > len(b):
        a, b = b, a
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return a != b and len(b) - len(a) < 2 and a[i + (len(a) == len(b)):] == b[i + 1:]


def split(s):
    """Sentences, and with them what the protocol put in brackets, which is not the chair's words"""
    s = re.sub(r"\([^()]{0,160}\)", " ", s)
    return [x.strip(" –-") for x in re.split(r"(?<=[.?!…])\s+", s) if x.strip(" –-.…")]


def key_of(name):
    return re.sub(r"[^א-תa-zA-Z ]", "", plain(name).replace("-", " ")).strip()


# ---- who is in the room

class Who:
    """Names as they are written in protocols -> members. protocols.matcher() forgives spelling, which is right
    for the list of members, but would take a guest called אלה כהן for the member אלי כהן. So a name outside
    that list must be the member's own name, and a guest whose role is known and is not a member's stays a guest."""

    def __init__(self, match, people, persons=()):
        self.match, self.name = match, {p[0]: set(key_of(p[1]).split()) for p in people}
        self.sex = {}                     # by first name, where the Knesset's own table of persons agrees on it
        for first, g in persons:
            for w in key_of(first or "").split()[:1]:
                self.sex[w] = g if self.sex.get(w, g) == g else None

    def of(self, name, roles, members, plenum):
        k = self.match(name)
        if not k and (m := re.match(r"(?:סג(?:ן|נית) )?ה?שר[הת]? .* ([^ ]+ [^ ]+(?: שטה| שאטה)?)$", plain(name))):     # a minister, by the office
            k = self.match(m[1])
            if k and len(set(key_of(m[1]).split()) & self.name.get(k, set())) >= 2:
                return k
            k = None
        if not k or plenum or k in members:
            return k
        r = roles.get(key_of(name))
        if r and not re.match(r"ה?שר[הת]? |סג(?:ן|נית) ", plain(name)) and not re.search(r"ח\"כ|חברת? ה?כנסת|^ה?שר[הת]? |^סג(?:ן|נית) ה?שר|^ה?שרה?$", plain(r)):
            return None
        w = set(key_of(re.sub(rf"^(?:{TITLE} )+", "", plain(name))).split())
        have = self.name.get(k, set())
        return k if len(w & have) >= 2 else None


class Room:
    """The people of one session, and the ways the chair may call each of them."""

    def __init__(self, names, match, members=(), first=None):
        self.keys, self.by, self.show, self.sex = {}, {}, {}, {}
        for n in names:
            self.add(n, match(n))
        self.here = set(self.show)
        for k, n in self.show.items():
            w = key_of(re.sub(rf"^(?:{TITLE} )+", "", plain(n))).split()
            if w and first and first.get(w[0]):
                self.sex[k] = first[w[0]]
        for pid, n, sex in members:       # members who are not in the list may still be called by full name
            self.sex[pid] = sex
            if pid not in self.show:
                self.add(n, pid, False)

    def add(self, name, pid, short=True):
        w = key_of(re.sub(rf"^(?:{TITLE} )+", "", plain(name))).split()
        if not w or name in self.keys:
            return
        k = pid or ("g:" + " ".join(w))
        self.keys[name] = k
        self.show.setdefault(k, name)
        alias = {" ".join(w)}
        if len(w) > 1:
            alias |= {" ".join(w[1:]), " ".join(w[-2:]), " ".join(w[:2])}
            if short:
                alias |= {w[0], w[-1]} | ({w[1]} if len(w) > 2 else set())
            elif len(w[-1]) > 2:
                alias.add("=" + w[-1])   # a surname alone, good only after a title
        for a in alias:
            if a not in NEVER and len(a) > 1:
                self.by.setdefault(a, set()).add(k)

    def find(self, s, after_call=False):
        """[(position, keys, strong)] of every name in a sentence that the chair may be turning to"""
        T = [(m.start(), m[0]) for m in re.finditer(r"[א-תa-zA-Z\"'-]+", s)]
        W = [plain(t).strip("'\"") if not TITLED.match(plain(t)) else plain(t) for _, t in T]
        out, i = [], 0
        while i < len(W):
            # a title may be two words: חבר הכנסת
            two = i > 1 and re.match(r"^(?:ל|ול)?ה?חברת?$", W[i - 2]) and W[i - 1] in ("הכנסת", "כנסת")
            one = i > 0 and TITLED.match(W[i - 1])
            title = bool(two or one)
            hit = None
            for n in (4, 3, 2, 1):
                if i + n > len(W):
                    continue
                a = key_of(" ".join(W[i:i + n]))
                forms = [(a, False)] + ([(a[1:], True)] if a[:1] in "לו" and len(a) > 3 else [])
                for f, pre in forms:
                    K = self.by.get(f) or (self.by.get("=" + f) if title else None)
                    if not K:
                        continue
                    end = T[i + n - 1][0] + len(T[i + n - 1][1])
                    nxt, prv = s[end:end + 1], s[:T[i][0]].rstrip()[-1:] if T[i][0] else ""
                    last = not re.search(r"[א-ת]", s[end:])
                    first = i == 0
                    if n == 1 and not title:
                        word = W[i + 1] if i + 1 < len(W) else ""
                        turned = (first and (nxt in ",.!…-–" or not nxt or TURNS.match(word))) or (prv == "," and (nxt in ",.!…?" or last or TURNS.match(word))) or (last and prv != "" and (f not in WEAK or (i and TURNS.match(W[i - 1]))))
                        obj = i > 0 and W[i - 1] == "את" and not pre
                        called = pre and re.search(rf"(?:קריאה(?: {_N})?|קוראת?|לסדר) ?$", s[:T[i][0]])
                        if not (turned or obj or called) or (pre and not called):
                            continue
                    elif pre and not re.search(r"קריאה|קוראת?|לסדר", s[:T[i][0]]):
                        continue
                    hit = (T[i][0], K, n > 1 or title)
                    break
                if hit:
                    i += n
                    break
            if hit:
                out.append(hit)
            else:
                i += 1
        return out


def sex_of(s):
    """What the chair's grammar says: 1 a man, 2 a woman, None when it does not say"""
    f = re.search(rf"{_B}(?:צאי|תצאי|גברתי|גבירתי|גברת|חברת הכנסת|אותה|לחברת|לה|את (?:מפריעה|מורחקת|מוצאת|יוצאת|לא|בקריאה|תצאי)|היא|תפסיקי|תפריעי){_E}", s)
    m = re.search(rf"{_B}(?:צא|אדוני|אתה|חבר הכנסת|אותו|לחבר|לו|הוא|תפסיק|תפריע){_E}", s)
    return 2 if f and not m else 1 if m and not f else None


# ---- reading one protocol

LINE = re.compile(r"^((?:היו\"ר |מ\"מ היו\"ר )?[א-ת][א-ת'\"\- ]{2,40}?)( \([^()]{2,40}\))?: ?(.*)$")


def unmix(ev):
    """In some protocols the speakers were not marked, and a whole debate is one turn of the chair, with
    "מיקי לוי (יש עתיד):" inside it. Only names that are marked elsewhere, or come with a faction, count."""
    known = {e[2] for e in ev if e[0] == "turn"}
    heads = {e[2] for e in ev if e[0] == "turn" and e[1] in CHAIR}
    out = []
    for e in ev:
        if e[0] != "turn" or len(e[3]) < 2:
            out.append(e)
            continue
        cur = (e[0], e[1], e[2], [])
        out.append(cur)
        for x in e[3]:
            m = LINE.match(plain(x))
            n = re.sub(r"^(?:מ\"מ )?היו\"ר ", "", m[1]).strip() if m else None
            if m and len(n.split()) > 1 and (n in known or m[2] or m[1] != n):
                cur = ("turn", "יור" if m[1] != n or n in heads else "דובר", n, [m[3]] if m[3] else [])
                out.append(cur)
            else:
                cur[3].append(x)
    return out


def read(ev, guests, listed, who_is, members=(), plenum=False):
    """The events of a protocol that protocols.parse() read.
    guests: [(name, role)] of those invited. listed: the members in the list of those present.
    who_is: a Who. members: [(id, name, sex)] who served at the time.
    -> [{"k", "p": id | "n": name | neither, "how", "by", "q", ...}] in the order they happened"""
    ev = unmix(ev)
    roles = {key_of(n): r for n, r in guests if r}
    there = {m for m in map(who_is.match, listed) if m}
    memo = {}

    def match(n):
        if n not in memo:
            memo[n] = who_is.of(n, roles, there, plenum)
        return memo[n]

    # one guest whom the protocol writes in two ways: the list has "שפרה שחר", and over some of her words "שפרה שחם"
    invited = [n for n in dict.fromkeys([*listed, *(n for n, _ in guests if len(n) < 40)]) if not match(n)]

    def twin(n, among, first=False):
        """The name in the list that this is another spelling of: the same words in another order, or one letter more,
        less or other in the surname (first: or in the first name)"""
        w = key_of(re.sub(rf"^(?:{TITLE} )+", "", plain(n))).split()
        if len(w) < 2 or match(n):
            return None
        K = {}
        for m in among:
            v = key_of(re.sub(rf"^(?:{TITLE} )+", "", plain(m))).split()
            if v == w:
                return None
            off = [z for z in zip(v, w) if z[0] != z[1]]
            if sorted(v) == sorted(w) or len(v) == len(w) and len(off) == 1 and (first or v[0] == w[0]) and min(map(len, off[0])) > 2 and one_off(*off[0]):
                K["g:" + " ".join(v)] = m
        return next(iter(K.items())) if len(K) == 1 else None

    def key_in(n):
        t = match(n) or twin(n, invited)
        return t[0] if isinstance(t, tuple) else t

    R = Room([e[2] for e in ev if e[0] == "turn" and e[2] and not re.match(r"^קריא(?:ה|ות)", e[2])] + list(listed) + [n for n, _ in guests if len(n) < 40], key_in, members, who_is.sex)
    for n in invited:       # shown as the list has it
        if R.keys.get(n) in R.show:
            R.show[R.keys[n]] = n
    turns = [e for e in ev if e[0] == "turn"]
    who = [R.keys.get(e[2]) for e in turns]
    chair = [e[1] in CHAIR for e in turns]
    chairs = {w for w, c in zip(who, chair) if c}
    out, seen_at = [], {}

    def recent(K, i, back=40):
        """Of several people with the name, the one who spoke last before this"""
        K = [k for k in K if k != who[i]]
        if len(K) < 2:
            return K[0] if K else None
        spoke = [k for k in K if k in R.here]
        if len(spoke) == 1:
            return spoke[0]
        for j in range(i - 1, max(-1, i - back), -1):
            if who[j] in K:
                return who[j]
        for j in range(i + 1, min(len(turns), i + 4)):
            if who[j] in K:
                return who[j]
        return None

    def fits(k, sex):
        g = R.sex.get(k)
        return not (sex and g and g != sex)

    def named(s, i, sex, after=None):
        """The person whose name is in this sentence"""
        L = R.find(s)
        if after is not None:   # several calls in one sentence: the name nearest to this one
            L = sorted(L, key=lambda x: abs(x[0] - after))
        for _, K, _ in L:
            k = recent({x for x in K if fits(x, sex)}, i)
            if k:
                return k
        return None

    def before(S, n, i, sex, kind="call"):
        """The name in the short sentences that led to this one: "יאיא פינק, תודה רבה. אתה נקרא לסדר. נא לצאת." """
        for x in reversed(S[max(0, n - 4):n]):
            if len(x.split()) > 9 or x.endswith("?") or re.search(r"תמשיכ|המשיכ|רשות הדיבור", x):
                return None
            if kind == "out" and ASIDE.search(x):
                return None
            if re.match(r"כן, [^ ]+(?: [^ ]+)?[.!]?$", x):
                return None                      # somebody is given the floor
            k = named(x, i, sex)
            if k:
                return k
            sex = sex or you(x)
        return None

    def you(s):
        """The sex of the one the chair speaks to, in a sentence beside the order"""
        f, m = YOU_F.search(s), YOU_M.search(s)
        return 2 if f and not m else 1 if m and not f else None

    def context(i, sex):
        """Nobody was named. The one the chair answers, when the words around make it clear"""
        said = plain(" ".join(turns[i][3]))
        nx = next((j for j in range(i + 1, min(len(turns), i + 3)) if chair[j]), None)
        about = said + " " + (plain(" ".join(turns[nx][3])) if nx else "")
        spoken_of = {k for _, K, _ in R.find(said) for k in K}   # a name was said, and it did not fit
        back = [j for j in range(i - 1, max(-1, i - 6), -1) if not chair[j]][:3]
        ahead = [j for j in range(i + 1, min(len(turns), i + 5)) if not chair[j]][:2]
        ok = lambda j: who[j] is not None and who[j] not in chairs and fits(who[j], sex)
        words = lambda j: plain(" ".join(turns[j][3]))
        if re.search(rf"{_B}(?:אותו|אותה){_E}", said) and not re.search(rf"{_B}(?:אתה|אותך|צאי?|תצאי?){_E}", said) and back and turns[back[0]][1] == "דובר_המשך":
            return None                          # "take him out", and the last to speak was the one on the stand
        # "you cannot take me out", "fine, I am leaving": they say it themselves
        for j in ahead[:2] + back[:2]:
            if ok(j) and not spoken_of and ME.search(words(j)):
                return who[j]
        if not back or who[back[0]] is None or len(said.split()) > 40 or spoken_of:
            return None                          # somebody unnamed shouted, or the order is inside a long answer
        a, b = back[0], ahead[0] if ahead else None
        if b is not None and DEFEND.search(words(b)) or ABOUT.search(about):
            return None                          # a member stands up for whoever was sent out
        if b is not None and ok(b) and who[b] == who[a]:
            if turns[b][1] != "דובר_המשך" or not any(turns[j][1] == "קריאה" for j in back) and max(len(words(a).split()), len(words(b).split())) <= 20:
                return who[b]                    # they answer the chair: "why?"
            return None
        if ok(a) and (turns[a][1] == "קריאה" or (b is not None and turns[b][1] == "דובר_המשך" and who[b] != who[a])):
            return who[a]                        # a heckler, and the speaker goes on
        return None

    def same_time(key, i):
        """The last removal of this person, when an order at turn i is not a new one but the same one going on: they were
        not seen leaving and went on talking all along, or they were called in only to vote"""
        x = next((x for x in reversed(out) if x["key"] == key and x["k"] == "out"), None)
        if not x or any(y["k"] == "halt" and y["i"] > x["last"] for y in out):
            return None
        if not x.get("seen"):
            own = [x["last"], *(j for j in range(x["last"] + 1, i) if who[j] == key), i]
            if len(own) > 2 and max(b - a for a, b in zip(own, own[1:])) <= (8 if x.get("m") else 15):
                return x
        for j in range(max(x["last"] + 1, i - 12), i):
            t = " ".join(turns[j][3])
            m = CALL_IN.search(t)
            if m and any(key in K for _, K, _ in R.find(plain(t[m.start():])[:90])):
                return x
        return None

    def add(k, i, s, key, how, **kw):
        if key:    # said again to the same person; after they left, a new order is a new removal
            prev = next((x for x in reversed(out) if x["key"] == key and x["k"] == k and i - x["last"] <= (6 if k != "out" or x.get("seen") else 30)), None)
            if not prev and k == "out" and out and out[-1]["k"] == k and not out[-1]["key"] and i - out[-1]["last"] <= 3:
                prev = out[-1]
            if not prev and k == "out":
                prev = same_time(key, i)
        else:
            prev = next((x for x in reversed(out) if x["k"] == k and i - x["last"] <= 3), None)
        if prev and (k != "call" or not kw.get("n") or not prev.get("n") or kw["n"] == prev["n"]):
            prev["last"] = i
            if key and not prev["key"]:
                prev["key"], prev["how"] = key, how
            for a, v in kw.items():
                prev.setdefault(a, v) if v else None
            if how == "name" and prev["how"] != "name":
                prev["how"] = how
            return prev
        x = {"k": k, "i": i, "last": i, "key": key, "how": how if key else None, "by": who[i] if chair[i] else None, "s": s, **{a: v for a, v in kw.items() if v}}
        out.append(x)
        return x

    for i, e in enumerate(turns):
        text = plain(" ".join(x for x in e[3] if x))
        if chair[i] and text:
            S = split(text)
            long = len(text.split()) > 130
            for n, s in enumerate(S):
                words = len(s.split())
                kind, num, at = None, None, None
                neg = NOT.search(s)
                ask = s.endswith("?")
                near = " ".join(S[max(0, n - 1):n + 2])
                # --- a call to order
                calls = []
                if not neg and not ask and not SPOKE.search(s):
                    m = SEDER.search(s)
                    if m and not IF.search(s) and not re.search(r"אקרא|(?<!אתה )(?<!את )נקרא|אתכם|אותם|לכולם|את כולם|סדר היום|סדר-היום|עצמי|עצמנו|להגיד ש|כבר קראתי", s):
                        o = ORDINAL.search(s[m.start():]) or ORDINAL.search(s)
                        calls = [(ORD[o[1]] if o else None, m.start())]
                    elif not BILL.search(s) and (words <= 11 or CALLS.search(s)):
                        L = list(READING.finditer(s))
                        # "קריאה ראשונה" on its own, or beside a name, or "אתה בקריאה שנייה"
                        rest = re.sub(r"[^א-ת ]", " ", READING.sub(" ", s)).split()
                        if L and (len(rest) <= 7 or CALLS.search(s)) and not long:
                            if not re.search(r"(?:על|של|את ה|אחרי|ב?תום|עוד) ?ה?קריאה|(?:זה|זאת|זו)(?: עדיין| רק)? (?:ב?קריאה)|לא רוצה|לקרוא|שקוראים|כולכם|לכולם|עצמי|(?<![א-ת])עד |אולי|הקריאה ה|כרגע בקריאה", s):
                                calls = [(ORD[x[1]], x.start()) for x in L]
                        elif words <= 7 and not long:
                            o = re.search(rf"(?<![א-ת])פעם {_N}[.!]?$", s)
                            if o and (R.find(s) or re.search(r"לסדר|קריאה", " ".join(S[max(0, n - 1):n]))) and not re.search(r"זו|זאת|זה|עוד", s):
                                calls = [(ORD[o[1]], o.start())]
                for num, at in calls:
                    if re.search(r"עוד (?:רגע|שנייה|שניה|מעט|דקה),? (?:אתה |את )?$", s[:at]):
                        continue     # "you are on the second call, and in a moment on the third"
                    if IF.search(s) and re.search(r"תהיה|תהיי|תקבל|יקבל", s):
                        continue
                    sex = sex_of(s)
                    key, how = named(s, i, sex, at if len(calls) > 1 else None), "name"
                    if not key:
                        key = before(S, n, i, sex)
                    if not key and n + 1 < len(S) and ALSO.search(S[n + 1]) and len(S[n + 1].split()) <= 6:
                        key = named(S[n + 1], i, sex)
                    if not key:
                        key, how = context(i, sex), "turn"
                    if num and key and re.search(rf"{_B}(?:אתה|את|הוא|היא|נמצאת?|היית) (?:כבר |עכשיו |גם |עדיין )*ב?קריאה", s) and any(x["key"] == key and x["k"] == "call" and (x.get("n") or 0) >= num for x in out):
                        continue     # "you are on your second call" says where things stand
                    add("call", i, near if words < 5 else s, key, how, n=num)
                # --- out, or a warning of it
                t = re.sub(r"[\"'][^\"']{3,60}[\"']", " ", s)   # the chair quotes somebody
                go, side, throw, now, will = GO.search(t), OUTSIDE.search(t), THROW.search(t), NOW.search(t), WILL.search(t)
                # "Biton, third call, five minutes' break": out for five minutes, and not a recess of the debate
                rest = re.match(rf"^(?:[^ ]+ ){{0,7}}?{_NUM} דקות הפסקה(?: ותחזור| ותחזרי)?(?: חברת? הכנסת [^ .]+(?: [^ .]+)?)?(?:,? (?:בבקשה|תודה))?[.!]?$", s)
                if rest and not neg and not ask and not HALT_ALL.search(s) and not ERRAND.search(" ".join(S[n + 1:n + 2])) and (named(s, i, None) or calls or re.search(r"קריאה שלישית", " ".join(S[max(0, n - 1):n]))):
                    key = named(s, i, None) or before(S, n, i, None) or next((x["key"] for x in reversed(out) if x["k"] == "call" and x["last"] == i and x["how"] == "name"), None)
                    how = "name" if key else "turn"
                    add("out", i, near if words < 5 else s, key or context(i, None), how, m=for_minutes(s))
                    continue
                if not (go or side or throw or now or will) or PAST.search(t):
                    continue
                cond, wish = IF.search(t), WISH.search(t)
                if throw and not (neg or cond or wish or ask) and re.search(rf"{_B}(?:אותם|שניהם){_E}", t[throw.start():]):
                    # "X, third call. Y, third call. Take them out": one removal for each
                    for k in [x["key"] for x in out if x["k"] == "call" and x["last"] == i and x["key"] and x["how"] == "name" and x.get("n", 0) >= 3]:
                        add("out", i, near, k, "name")
                    continue
                if will and not go and (not neg or wish) and not (ask and not wish) and not re.search(r"(?:אותו|אותה) (?:מה|ל(?!חמש|עשר|-))", t):
                    kind = "warn"
                elif wish or (ask and not (go and re.match(r"(?:צא|תצא)", go[0].strip()))):
                    kind = "warn" if wish and (will or now or throw) and re.search(r"אותך", t) else None
                elif neg and not re.search(r"לא (?:רוצה לשמוע|מעניין)", t):
                    kind = None
                elif cond:
                    kind = "warn" if (go or now or (side and re.search(r"תצאי?|יוצאת?|אותך", t))) and not re.search(r"מי(?!לה)|כל|כש|כאשר|לפני|עד|ח\"כ", cond[0]) else None
                elif go:
                    kind = "out"
                elif now and not re.match("ככה ", t) and words <= (14 if not re.search(r"(?:אותו|אותה)", now[0]) else 6):
                    kind = "out"
                elif throw and re.search(rf"{_B}את (?:זה|זאת|זו|אלה|כל){_E}", t[throw.start():]) and not re.search(rf"{_B}(?:אותו|אותה|אותך){_E}", t):
                    kind = None      # "take this out, Dvora": words of a clause, or a thing
                elif throw and OBJ.search(t) and re.search(rf"{_B}(?:אותו|אותה|אותך|את (?:חברת? הכנסת|הגברת|האדון|השר|ה?אדם|ה?איש|ה?פרובוקטור))|{_B}את [א-ת]+", t[throw.start():]) and words <= 16:
                    # to take a person out, not a clause: a pronoun in a short sentence, or a name
                    if re.search(rf"{_B}(?:נא|בבקשה|סדרן|סדרנים|סדרנית|הסדרן|הסדרנים|משמר|מבקשת?|אבקש|תוציאו|הוציאו|החוצה|מהאולם|מהחדר|מהוועדה|מהדיון|מחוץ)", t) or words <= 4:
                        if re.search(rf"{_B}(?:אותו|אותה|אותך){_E}", t[throw.start():]) or R.find(t[throw.start():]) or re.search("חברת? הכנסת|הגברת|האדון|השר|האיש", t):
                            if not re.search(r"לפועל|סעיף|נוסח|מילה|מילים|הצעה|מהחוק|מהנוסח|מהסעיף|הגדרה|משפט|פסקה|מהשולחן|כדור|שלט|דגל|חולצה|תמונה|מהארץ|מהכלא|מעזה", near):
                                kind = "out"
                elif side and words <= 7 and (R.find(t) or words <= 3 or for_minutes(t)) and not re.search(r"לצאת|אוציא החוצה|להוציא אנשים|זה בדיוק|(?:רץ|רצה) החוצה|יוצאים|ללכת|מפה החוצה|כלפי|מבפנים|יצא|שולח|נשלח", t):
                    kind = "out"
                if kind == "out" and throw and not go and not R.find(t) and i and re.search(r"את ה(?:כדור|שלט|שלטים|דגל|תמונה|חולצה)", plain(" ".join(" ".join(turns[j][3]) for j in range(max(0, i - 3), i) if chair[j]))):
                    kind = None    # an object is to be taken out
                if kind == "out" and go and ERRAND.search(" ".join(S[n:n + 1]) + " " + t[go.end():]):
                    kind = None
                if kind == "out" and go and re.search(r"להיפגש אית|ל?פגוש אות", " ".join(S[n + 1:n + 2])):
                    kind = None
                if kind == "out" and n + 1 < len(S) and LATER.search(S[n + 1]) and (now or will or go) and not for_minutes(s):
                    kind = "warn"
                if not kind or (long and words > 14) or (len(text.split()) > 60 and not R.find(s) and n > 2 and n < len(S) - 3):
                    continue
                if PLURAL.search(t) and not R.find(t) and not re.search(rf"{_B}(?:צאי?|תצאי?|אותך|אתה){_E}", t):
                    continue   # everybody is asked to leave: a closed session, a break
                sex = sex_of(s)
                key, how = named(s, i, sex), "name"
                # "out!" alone: a name beside it may be the next speaker, who is being given the floor
                bare = kind == "out" and not (go or throw or now)
                other = re.search(r"מוציאה? (?:אותו|אותה)", t)     # "Merav, second call. I am taking her out": somebody else
                if not key and not other and not (bare and not re.search("שלישית", " ".join(S[max(0, n - 2):n]))):
                    key = before(S, n, i, sex, kind)
                if not key and not bare and n + 1 < len(S) and ALSO.search(S[n + 1]) and len(S[n + 1].split()) <= 7:
                    key = named(S[n + 1], i, sex)
                if not key and not sex and n and len(S[n - 1].split()) <= 9:
                    sex = you(S[n - 1])
                if not key and kind == "out":     # the same order again, or the one who has just had a third call
                    p = next((x for x in reversed(out) if x["key"] and i - x["last"] <= 4 and (x["k"] == "out" or x.get("n", 0) >= 3) and fits(x["key"], sex)), None)
                    if p:
                        key, how = p["key"], p["how"]
                if not key:
                    key, how = context(i, sex), "turn"
                if not key and words > 14 and not go:
                    continue     # a long sentence about sending out, to nobody we can name: more likely an explanation
                add(kind, i, near if words < 5 else s, key, how, m=for_minutes(near) if kind == "out" else None)
            if re.search(rf"{_B}(?:לא|ולא) (?:מוציאה?|הוצאתי) אותך{_E}", text):      # "go out for some water. No, I am not sending you out"
                x = next((x for x in reversed(out) if x["k"] == "out" and 0 < i - x["last"] <= 3 and x["i"] == x["last"] and not x.get("seen")), None)
                if x:
                    out.remove(x)
        # --- what the protocol itself wrote: (חבר הכנסת ... יוצא מאולם הוועדה)
        for m in LEFT.finditer(" " + text):
            took = TOOK.match(m[2])
            K = []
            for part in re.split(r",| ו(?=[א-ת]+ )", m[1]) if MANY.match(m[2]) else [m[1]]:
                k = match(re.sub(rf"^(?:{TITLE} )+", "", part.strip())) or next(iter([recent(K_, i) for _, K_, strong in R.find(part) if strong]), None)
                if not k:    # "איליה מצגר" who left is "אילה מצגר" who was speaking
                    k = (twin(part.strip(), {turns[j][2] for j in range(max(0, i - 30), i + 1) if turns[j][2] and not match(turns[j][2])}, True) or [None])[0]
                    k = next((R.keys[n] for n in R.keys if "g:" + key_of(re.sub(rf"^(?:{TITLE} )+", "", plain(n))) == k), k) if k else None
                K.append(k or ("g:" + key_of(re.sub(rf"^(?:{TITLE} )+", "", part)) if len(key_of(part).split()) > 1 and not re.search("^יש |^מי |האורחים|הדובר|^(?:חברי|חברות) |רבים|נוספים", part.strip()) else None))
            for k in K:
                if not k:
                    continue
                x = next((x for x in reversed(out) if x["key"] == k and i - x["last"] <= 12 and x["k"] == "out"), None)
                if not x:     # an order to somebody we could not name, just before
                    x = next((x for x in reversed(out) if x["k"] == "out" and i - x["last"] <= 4 and x["how"] != "name"), None)
                    if x:
                        x["key"] = k
                    else:     # no order was written, but it was the third call
                        x = next((x for x in reversed(out) if x["key"] == k and i - x["last"] <= 12 and x.get("n", 0) >= 3), None)
                y = out[-1] if out else None      # an order without a name, and this is who it was: one removal
                if y and x and y is not x and y["k"] == "out" and not y["key"] and i - y["last"] <= 1 and x["k"] == "out":
                    out.remove(y)
                if x and x["k"] == "out":
                    x["how"], x["seen"], x["last"] = "name", 1, i
                elif x and not took and any(who[j] == k and re.search(rf"אני (?:קמה? ו|כבר |פשוט )?(?:יוצאת?|עוזבת?|הולכת?){_E}", plain(" ".join(turns[j][3]))) for j in range(max(0, i - 3), i + 1)):
                    continue      # a third call, and they said that they are leaving by themselves
                elif x or took:   # a third call and then they left, or taken out with no words of the chair
                    y = add("out", i, x["s"] if x else m[0].strip(" ()"), k, "name", seen=1)
                    if x:
                        y["by"] = x["by"]
                    elif not y["by"]:
                        y["by"] = next((who[j] for j in range(i, -1, -1) if chair[j]), None)
                R.show.setdefault(k, m[1] if len(K) == 1 else "")

    # --- a recess because of a commotion
    who_of = lambda j: who[j] or (turns[j][2] if turns[j][2] and not re.match(r"^(?:קריא(?:ה|ות)|מזכיר)", turns[j][2]) else None)
    short = lambda j: len(" ".join(turns[j][3]).split()) <= 30
    for i in range(1, len(turns)):
        if not chair[i] or not turns[i][3]:
            continue
        S = split(plain(" ".join(x for x in turns[i][3] if x)))
        n = next((n for n, s in enumerate(S) if len(s.split()) < 26 and not s.endswith("?") and HALT.search(s) and not NO_HALT.search(s)), None)
        if n is None or any(x["k"] == "halt" and i - x["i"] < 15 or x["k"] == "out" and x["i"] <= i <= x["last"] + 6 and re.search(r"דקות הפסקה", S[n]) and not HALT_ALL.search(S[n]) for x in out):
            continue
        near = " ".join(S[max(0, n - 2):n + 3])
        said = bool(RIOT.search(near)) and not re.search(r"הצעת חוק", near)
        cut = [j for j in range(max(0, i - 12), i) if not chair[j] and (turns[j][1] == "קריאה" or any(re.match(r"\(קריא", x or "") for x in turns[j][3]))]
        orders = [x for x in out if x["k"] in ("call", "warn", "out") and i - 12 <= x["last"] <= i]
        # the chair's own words until here: in this turn, and in the turns just before it
        said_at = {j: split(plain(" ".join(x for x in turns[j][3] if x)))[-4:] for j in range(max(0, i - 6), i) if chair[j]}
        stop = lambda L: next((k for s in reversed(L) if STOP.search(s) and not s.endswith("?") for k in [named(s, i, None)] if k), None)
        told = stop(S[max(0, n - 4):n + 2])
        alone = lambda k, j: all(chair[z] or who_of(z) in (k, None) for z in range(j + 1, i))     # nobody else spoke since
        told = told or next((k for j in reversed(said_at) for k in [stop(said_at[j])] if k and alone(k, j)), None)
        if GAG.search(" ".join(x or "" for j in range(max(0, i - 6), min(len(turns), i + 3)) if chair[j] for x in turns[j][3])):
            continue
        if MOVED.search(" ".join(S[max(0, n - 3):n + 3] + said_at.get(i - 1, []) + said_at.get(i - 2, []))):
            continue
        said = said or any(RIOT.search(" ".join(L)) for j, L in said_at.items() if i - j <= 4 and len(" ".join(turns[j][3]).split()) <= 40) and not OTHER.search(near)
        # an argument of the chair with one person, up to the recess
        spoke = Counter(who_of(j) for j in range(max(0, i - 7), i) if not chair[j] and who_of(j))
        pair = next((k for k, c in spoke.most_common(1) if c >= 3 and c >= .7 * sum(spoke.values())), None)
        # somebody who only answers questions is not in an argument: the chair asked them to stop, and nobody else
        hard = [s for L in said_at.values() for s in L if STOP.search(s) or RIOT.search(s)]
        if pair and not (any(x["key"] == pair for x in orders) or hard and all(named(s, i, None) in (pair, None) for s in hard)):
            pair = None
        riot = bool(told) or (len(cut) >= 8 and i - cut[-1] <= 4) or any((x["k"] == "out" or x.get("n", 0) >= 3) and i - x["last"] <= 5 for x in orders) or sum(i - x["last"] <= 8 for x in orders) >= 2
        if not said and (not riot or OTHER.search(" ".join(S[max(0, n - 2):])) or n > 6 or (for_minutes(S[n]) or 0) >= 30 or re.search(r"\b[3-9]\d דקות", S[n])):
            continue
        # where it began: back from the recess, while no more than six turns pass without an interruption
        a, floor = i, None
        for j in range(i - 1, max(-1, i - 60), -1):
            if not chair[j] and (turns[j][1] == "קריאה" or (short(j) and 0 < j < i - 1 and who_of(j) and who_of(j - 1) == who_of(j + 1) != who_of(j) and not chair[j - 1])):
                a = j
            elif a - j > 6:
                break
        W = Counter()
        for j in range(max(0, a - 4), i):
            if not chair[j] and who_of(j) and turns[j][1] != "קריאה":
                W[who_of(j)] += len(" ".join(turns[j][3]).split())
        if W and W.most_common(1)[0][1] >= 15:
            floor = W.most_common(1)[0][0]
        N = Counter(who_of(j) or "" for j in range(a, i) if not chair[j] and who_of(j) != floor and (turns[j][1] == "קריאה" or (short(j) and floor and floor in (who_of(j - 1), who_of(min(j + 1, i - 1))))))
        for x in orders:
            if x["key"] == floor and x["how"] == "name":    # the one on the stand was called to order too
                N[floor] += 0
        total = sum(N.values())
        top = next(iter([(k, c) for k, c in N.most_common() if k]), (None, 0))
        key, how = None, None
        called = Counter()
        for x in orders:
            if x["key"]:
                called[x["key"]] += 3 if x["k"] == "out" else 1
        ids = [c for k, c in N.most_common() if k]
        if told or pair:
            key, how = told or pair, "name"
        elif called and (max(called.values()) >= 2 or any(i - x["last"] <= 3 for x in orders)) and len(called) == 1:
            key = max(called, key=lambda k: (called[k], N.get(k, 0)))
            how = "name" if any(x["key"] == key and x["how"] == "name" for x in orders) else "turn"
        elif top[1] >= 4 and (top[1] * 2 >= total or len(ids) < 2 or top[1] >= 2 * ids[1]):
            key, how = top[0], "count"
        x = {"k": "halt", "i": i, "last": i, "key": key, "how": how, "by": who[i], "s": " ".join(S[max(0, n - 1):n + 2]), "m": for_minutes(S[n]) , "said": said, "total": total, "N": [(k, c) for k, c in N.most_common(5) if k and c]}
        if floor:
            x["floor"] = floor
        if key and any(z["k"] == "out" and z["key"] == key and z["last"] >= i - 12 for z in orders):
            x["gone"] = 1     # sent out just before: that is a removal, and not counted again as a recess
        out.append(x)
    out.sort(key=lambda x: x["i"])

    # the exchange that led to it, in the words of the protocol
    def words_of(j):
        t = re.sub(r"\s+", " ", re.sub(r"\([^()]*\)", " ", " ".join(z for z in turns[j][3] if z and z != "…"))).strip()
        return t if re.search(r"[א-ת]{2}", t) else ""

    def lead(i, key):
        """[[who, words, 1 the chair | 2 from their seat]] of the turns before i: at least six, back to the second last
        time that this person spoke, to what was said before it and to somebody else's words, but no more than twelve"""
        L, mine, other = [], [], 0
        for j in range(i - 1, max(-1, i - 40), -1):
            t = words_of(j)
            if not t:
                continue
            if L and turns[L[-1][0]][2] == turns[j][2] and (who_of(j) or chair[j]):     # one speaker, over an empty interruption
                L[-1][0], L[-1][1] = j, t + " " + L[-1][1]
            else:
                L.append([j, t])
            if key and who_of(j) == key and (not mine or mine[-1] != len(L)):
                mine.append(len(L))
            if not other and not chair[j] and (not key or who_of(j) != key):
                other = len(L)
            if len(L) >= 12 or len(L) >= 6 and len(mine) >= 2 and len(L) > mine[1] and other or i - j > 24 and len(L) >= 6:
                break
        far = mine[min(1, len(mine) - 1)] + 1 if mine else 0
        L = L[:max(6, far, other)]
        # several people shouting at once: the protocol has "קריאות: - - -" and nothing more
        crowd = sum(not chair[j] and re.match(r"^קריאות", turns[j][2] or "") is not None and not words_of(j) for j in range(L[-1][0] if L else i, i))
        return crowd, [[name_of(who_of(j)) or 0, clip(t, 320 if key and who_of(j) == key else 200, True), 1 if chair[j] else 2 if turns[j][1] == "קריאה" else 0]
                for j, t in reversed(L)]

    name_of = lambda k: k if isinstance(k, int) or not k else re.sub(r"\s+", " ", R.show.get(k) or k.removeprefix("g:"))
    for x in out:
        if x["k"] not in ("out", "halt"):
            continue
        x["sh"], x["cx"] = lead(x["i"], x["key"])
        if x["k"] == "out" and x["key"]:
            had = [z for z in out if z["key"] == x["key"] and z["i"] <= x["i"]]
            x["bf"] = [sum(z["k"] == k for z in had) for k in ("call", "warn")]
            # they spoke, and the protocol has only dots for it
            x["un"] = int(not any(w == name_of(x["key"]) for w, _, _ in x["cx"]) and any(who[j] == x["key"] for j in range(max(0, x["i"] - 8), x["i"])))
            j = next((j for j in range(x["i"] + 1, min(len(turns), x["i"] + 4)) if who[j] == x["key"] and len(words_of(j).split()) > 1), None)
            if j is not None:
                x["af"] = clip(words_of(j), 200)
            if not any(w == name_of(x["key"]) for w, _, _ in x["cx"]):
                # The protocol does not have what they said ("נגה, צאי לחמש דקות", in the middle of somebody else's
                # words). It is told to the reader, with what there is: their last words before that, and what was
                # said right after the order, up to the chair's next words
                x["nr"] = int(not x["un"])
                j = next((j for j in range(x["i"] - 1, -1, -1) if who[j] == x["key"] and len(words_of(j).split()) > 1), None)
                if j is not None:
                    x["pv"] = clip(words_of(j), 200)
                x["nx"] = []
                for j in range(x["i"] + 1, min(len(turns), x["i"] + 4)):
                    if who[j] == x["key"]:
                        break
                    if words_of(j):
                        x["nx"].append([name_of(who_of(j)) or 0, clip(words_of(j), 200), 1 if chair[j] else 2 if turns[j][1] == "קריאה" else 0])
                    if chair[j]:
                        break
    res = []
    for x in out:
        y = {"k": x["k"]}
        if isinstance(x["key"], int):
            y["p"] = x["key"]
        elif x["key"]:
            y["n"] = re.sub(rf"^(?:{TITLE} )+", "", plain(re.sub(r"\s+", " ", R.show.get(x["key"]) or x["key"][2:])))
        if x["key"]:
            y["how"] = x["how"]
        b = x["by"]
        if b:
            y["by"] = b if isinstance(b, int) else R.show[b]
        for a, f in (("n", "c"), ("m", "m"), ("seen", "seen")):
            if x.get(a):
                y[f] = x[a]
        y["q"] = clip(x["s"], 220)
        if x["k"] == "halt":
            y["said"], y["total"], y["cut"] = int(x["said"]), x["total"], [[name_of(k), c] for k, c in x["N"]]
            if x.get("floor"):
                y["on"] = name_of(x["floor"])
            if x.get("gone"):
                y["gone"] = 1
        for a in ("cx", "bf", "un", "nr", "pv", "nx", "af", "sh"):
            if x.get(a) and x[a] != [0, 0]:
                y[a] = x[a]
        y["i"] = x["i"]
        res.append(y)
    return res


def clip(s, n, tail=False):
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= n:
        return s
    return "…" + s[-n:].split(" ", 1)[-1] if tail else s[:n].rsplit(" ", 1)[0] + "…"


# ---- from a whole protocol

def setup(ids=None):
    """What read() needs to know about the members: (Who, {knesset: [(id, name, sex)]})"""
    from protocols import matcher
    sex = {250: 2, 251: 1}
    A = load("data/cache/activity.json")["people"]
    members = {}
    for p in A:
        for k in p["k"]:
            members.setdefault(k, []).append((p["id"], p["n"], sex.get(p["g"])))
    rows = load("data/raw/act_persons.json")["rows"].values()
    return Who(matcher(), [(p["id"], p["n"]) for p in A], [(r["FirstName"], sex.get(r["GenderID"])) for r in rows]), members


def in_session(text, kind, ev, who_is, members):
    """(the events of a protocol, who chaired most of it)"""
    from knesset_api import extract_attendees
    from lobbyists import guests
    G = [(n, r) for n, r, _ in guests(text)] if kind == "c" else []
    E = read(ev, G, (extract_attendees(text) or []) if kind == "c" else [], who_is, members, kind == "p")
    roles = {key_of(n): r for n, r in G if r}
    for e in E:
        r = roles.get(key_of(e["n"])) if "n" in e else None
        if r:
            e["r"] = clip(r, 110)
    W = Counter()
    for e in ev:
        if e[0] == "turn" and e[1] in CHAIR:
            W[e[2]] += len(" ".join(e[3]).split())
    top = W.most_common(1)
    return E, (who_is.match(top[0][0]) or None) if top else None


# ---- the earlier Knesset

CACHE = "data/cache/order_sessions.json"     # sessions of the earlier Knesset in which something happened
OLD = os.path.join(ROOT, "data", "raw", "protocols_old")     # whole protocols, packed. Not in git


def load(path, default=None):
    p = os.path.join(ROOT, path)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def save(path, obj, **kw):
    p = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, **({"separators": (",", ":")} | kw))


def text_of(d, get=True):
    """A whole protocol: from this folder, from the one of the sitting Knesset, or from the Knesset"""
    from protocols import RAW, docx_text
    from knesset_api import http_get
    a, b = os.path.join(OLD, f"{d['id']}.txt.gz"), os.path.join(RAW, f"{d['id']}.txt")
    if os.path.exists(a):
        return gzip.open(a, "rt", encoding="utf-8").read()
    if os.path.exists(b):
        return open(b, encoding="utf-8").read()
    t = docx_text(http_get(d["url"], headers={"Accept": "*/*"}, tries=3)[1]) if get else None
    if t:
        os.makedirs(OLD, exist_ok=True)
        with gzip.open(a + ".tmp", "wt", encoding="utf-8") as f:
            f.write(t)
        os.replace(a + ".tmp", a)
    return t


def old_documents(kn):
    """Every protocol of an earlier Knesset: [{id, kind, url, d, ci}]"""
    from protocols import documents
    rows = lambda n: load(f"data/raw/{n}.json")["rows"].values()
    pl = {r["Id"]: r for r in rows("plenum_sessions") if r["KnessetNum"] == kn}
    cm = {r["Id"]: r for r in rows("att_sessions") if r["KnessetNum"] == kn}
    docs = {}
    for r in rows("att_docs"):
        i = r["CommitteeSessionID"]
        if i in cm and (i not in docs or r["LastUpdatedDate"] > docs[i]["LastUpdatedDate"]):
            docs[i] = r
    out = [{"id": i, "kind": "c", "url": re.sub(r"(?<!:)//+", "/", r["FilePath"]), "d": cm[i]["StartDate"][:16], "ci": cm[i]["CommitteeID"]} for i, r in docs.items()]
    return out + [{"id": d["id"], "kind": "p", "url": d["url"], "d": pl[d["id"]]["StartDate"][:16]} for d in documents(set(), set(pl))]


def kept(E):
    """What is kept of the events: of a removal and a recess everything, of a call or a warning who and by whom"""
    return [{a: v for a, v in e.items() if a != "i" and (e["k"] in ("out", "halt") or a != "q")} for e in E]


_S = {}


def _one(d):
    from protocols import parse
    if not _S:
        _S["who"], _S["members"] = setup()
    t = text_of(d, False)
    if not t:
        return d, None, None
    return (d, *in_session(t, d["kind"], parse(t), _S["who"], _S["members"][d["k"]]))


def scan():
    from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
    from lobbyists import topics_of
    kn = max(r["KnessetNum"] for r in load("data/raw/att_sessions.json")["rows"].values()) - 1
    D = [{**d, "k": str(kn)} for d in old_documents(kn)]

    def fetch(d):
        try:
            text_of(d) if not os.path.exists(os.path.join(OLD, f"{d['id']}.txt.gz")) else None
        except Exception as e:     # it is tried again the next time
            print("skip", d["url"], repr(e)[:100])
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(fetch, D))
    names = load("data/cache/activity.json")["cm"]
    n, chaired, cm, out = Counter(), Counter(), Counter(), {}
    with ProcessPoolExecutor(min(6, max(1, (os.cpu_count() or 2) - 2))) as ex:
        for d, E, ch in ex.map(_one, D, chunksize=16):
            if E is None:
                continue
            n[d["kind"]] += 1
            chaired[ch] += 1
            cm[ch] += d["kind"] == "c"
            if E:
                out[d["id"]] = {"k": str(kn), "kind": d["kind"], "d": d["d"], "doc": d["url"],
                                **({"ci": d["ci"], "cn": names.get(str(d["ci"]), "")} if d["kind"] == "c" else {}),
                                **({"ch": ch} if ch else {}), "ev": kept(E)}
    T = topics_of([i for i, x in out.items() if x["kind"] == "c" and any(e["k"] in ("out", "halt") for e in x["ev"])])
    for i, t in T.items():
        out[i]["t"] = clip(t[0][0], 140) if t else ""
    tell = lambda C: {str(kn): {str(p): c for p, c in sorted(C.items(), key=lambda x: -x[1]) if p and c}}
    save(CACHE, {"read": {str(kn): dict(n)}, "chaired": tell(chaired), "cm": tell(cm),
                 "sessions": {str(i): out[i] for i in sorted(out)}}, indent=0)
    print(sum(n.values()), "protocols,", len(out), "with a call to order, a warning or a removal")


# ---- the site's file

OUT = "site/d/order.json"
PER = "site/d/o"        # <knesset>-<member>.json and <knesset>-g.json: each removal with its quotation


def same_guest(a, b):
    """Two spellings of one guest: by the rules of lobbyists.py, or the same first name, nearly the same surname
    and the same body"""
    from difflib import SequenceMatcher
    from lobbyists import person, same
    p, q = person(a["n"]), person(b["n"])
    if same(p, q) >= 1:
        return True
    words = lambda r: {w for w in re.findall(r"[א-ת]{4,}", r or "")} - {"נציג", "נציגת", "מנהל", "מנהלת", "ארגון", "יועץ", "יועצת", "חברת", "עמותת"}
    return len(p) > 1 and len(q) > 1 and p[0] == q[0] and SequenceMatcher(None, p[-1], q[-1]).ratio() >= .8 and (not a.get("r") or not b.get("r") or bool(words(a["r"]) & words(b["r"])))


PACK = 10            # guests in one file
MIN_LED = 20         # committee sessions somebody led, to be compared with the other chairs


def hand(led, sent):
    """How often each chair of committees sends people out: removals per session that they led, beside the mean of
    all who led 20 or more. z: how many standard deviations above it. build.py takes points off for more than one"""
    L = [(p, n, sent[p], sent[p] / n) for p, n in led.items() if p and n >= MIN_LED]
    if len(L) < 8:
        return None
    mean = sum(x[3] for x in L) / len(L)
    sd = (sum((x[3] - mean) ** 2 for x in L) / len(L)) ** .5
    return {"mean": round(mean, 3), "sd": round(sd, 3), "min": MIN_LED,
            "l": [[p, n, o, round(r, 3), round((r - mean) / sd, 2) if sd else 0] for p, n, o, r in sorted(L, key=lambda x: (-x[3], x[0]))]}


def compose():
    C = load(CACHE, {"read": {}, "chaired": {}, "cm": {}, "sessions": {}})
    ses = dict(C["sessions"])
    read, chaired = {k: Counter(v) for k, v in C["read"].items()}, {k: Counter({int(p): n for p, n in v.items()}) for k, v in C["chaired"].items()}
    cm = {k: Counter({int(p): n for p, n in v.items()}) for k, v in C["cm"].items()}
    CM = load("data/cache/committees.json", {"sessions": [], "items": [], "committees": []})
    kn = str(max(int(k) for p in load("data/cache/activity.json")["people"] for k in p["k"]))
    names = {c["Id"]: c["Name"] for c in CM["committees"]}
    topic = {}
    for it in sorted(CM["items"], key=lambda i: i.get("Ordinal") or 0):
        topic.setdefault(it["CommitteeSessionID"], " ".join((it["Name"] or "").split()))
    read[kn], chaired[kn], cm[kn] = Counter(), Counter(), Counter()
    X = load("site/d/s/index.json", {"ids": [], "pl": []})
    held = {s["Id"]: s for s in CM["sessions"]}
    sat = {x[0]: x[1] for x in X["pl"]}
    for i in X["ids"]:
        J = load(f"site/d/s/{i}.json")
        if not J or "ord" not in J or not (i in sat or i in held):
            continue
        read[kn][J["kind"]] += 1
        ch = max((x for x in J["sp"] if x.get("c") and x.get("id")), key=lambda x: x["w"], default=None)
        if ch:
            chaired[kn][ch["id"]] += 1
            cm[kn][ch["id"]] += J["kind"] == "c"
        if J["ord"]:
            s = held.get(i)
            ses[str(i)] = {"k": kn, "kind": J["kind"], "d": s["StartDate"][:16] if s else sat[i], "doc": J["doc"], "ev": J["ord"], **({"ch": ch["id"]} if ch else {}),
                           **({"ci": s["CommitteeID"], "cn": names.get(s["CommitteeID"], ""), "t": clip(topic.get(i, ""), 140)} if s else {})}
    out, files = {}, {}
    for k in sorted(read):
        T, by, mk, G, seen, sent = Counter(), {}, {}, [], set(), Counter()
        S = sorted(((int(i), x) for i, x in ses.items() if x["k"] == k), key=lambda t: (t[1]["d"], t[0]))
        for i, x in S:
            # committees that sat together publish one protocol under two sessions
            same = ("" if any(e["k"] == "out" for e in x["ev"]) else x["d"][:10], json.dumps([[e.get(a) for a in ("k", "p", "n", "q", "by")] for e in x["ev"]], ensure_ascii=False))
            if len(x["ev"]) > 0 and same in seen:
                continue
            seen.add(same)
            at = {"s": i, "d": x["d"][:10], "doc": x["doc"], **{a: x[a] for a in ("ci", "cn", "t") if x.get(a)}}
            T["ses"] += any(e["k"] == "out" for e in x["ev"])
            if x["kind"] == "c" and x.get("ch"):
                sent[x["ch"]] += sum(e["k"] == "out" and e.get("by") == x["ch"] for e in x["ev"])
            # a third call lets the chair remove. Did it end so?
            for p in {e["p"] for e in x["ev"] if e["k"] == "call" and e.get("c", 0) >= 3 and e.get("how") == "name" and "p" in e}:
                m = mk.setdefault(p, {"c": Counter(), "s": set(), "l": []})
                m["c"]["third"] += 1
                m["c"]["went"] += any(e["k"] == "out" and e.get("p") == p for e in x["ev"])
            for e in x["ev"]:
                T[e["k"]] += 1
                halt = e["k"] == "halt"
                if halt and (e.get("gone") or e.get("how") == "turn"):
                    continue
                if not halt and isinstance(e.get("by"), int):
                    b = by.setdefault(e["by"], Counter())
                    b[e["k"]] += 1
                if e["k"] == "out":
                    T["mk" if "p" in e else "guest" if "n" in e else "none"] += 1
                if e.get("how") != "name" and not (halt and e.get("how")):
                    continue     # the tables count only what was said by name
                row = {**at, **{a: v for a, v in e.items() if a not in ("k", "p", "n", "r", "how")}, **({"h": 1, "how": e["how"]} if halt else {})}
                if "p" in e:
                    m = mk.setdefault(e["p"], {"c": Counter(), "s": set(), "l": []})
                else:
                    m = next((g for g in G if any(same_guest(e, z) for z in g["as"])), None)
                    if not m:
                        G.append(m := {"as": [], "c": Counter(), "s": set(), "l": []})
                    m["as"].append({"n": e["n"], "r": e.get("r", "")})
                m["c"][e["k"]] += 1
                if e["k"] == "out":
                    m["s"].add(i)
                if halt or e["k"] == "out":
                    m["l"].append(row)
        rank = lambda c: (-c["out"], -(c["call"] + c["warn"]))
        M = sorted(mk.items(), key=lambda t: (*rank(t[1]["c"]), t[0]))
        for p, m in M:
            if m["l"]:
                files[f"{k}-{p}"] = m["l"][::-1]
        # every guest who was sent out, whoever they are: nobody is left out because of their role
        g = [x for x in G if x["s"]]
        g.sort(key=lambda x: (*rank(x["c"]), x["as"][0]["n"]))
        for n in range(0, len(g), PACK):
            files[f"{k}-g{n // PACK}"] = [x["l"][::-1] for x in g[n:n + PACK]]
        three = lambda c: [c["out"], c["call"], c["warn"]]
        out[k] = {"read": dict(read[k]), "tot": dict(T),
                  "mk": [[p, *three(m["c"]), len(m["s"]), m["c"]["halt"], m["c"]["third"], m["c"]["went"]] for p, m in M],
                  "g": [[Counter(z["n"] for z in x["as"]).most_common(1)[0][0], next((z["r"] for z in reversed(x["as"]) if z["r"]), ""), *three(x["c"]), len(x["s"]), x["c"]["halt"]] for x in g],
                  "by": [[p, *three(c), chaired[k][p]] for p, c in sorted(by.items(), key=lambda t: (*rank(t[1]), t[0])) if c["out"] or c["call"] > 2],
                  "cm": hand(cm[k], sent)}
    save(OUT, out)
    folder = os.path.join(ROOT, PER)
    os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):
        if f[:-5] not in files:
            os.remove(os.path.join(folder, f))
    for f, x in files.items():
        save(f"{PER}/{f}.json", x)
    for k, x in out.items():
        print(k, x["read"], x["tot"], len(x["mk"]), "members,", len(x["g"]), "guests")


if __name__ == "__main__":
    if "--scan" in sys.argv:
        scan()
    compose()

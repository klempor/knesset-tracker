"""Static share pages: one small HTML page and one 1200x630 preview image per person.

The site itself is a single page that routes by #hash, and the crawlers of WhatsApp, Facebook,
X and Telegram do not run JavaScript or read the hash. So for every person this writes
site/p/<id>.html with their own og:title / og:description / og:image, and site/og/<id>.jpg,
a share card with photo, role, party logo and numbers. A person who opens the link is sent
straight on to the real profile, site/#mk-<id>.

Social networks need absolute URLs for og:image. Set the site's address in SITE_URL (the
daily workflow does this for GitHub Pages) or in data/site.json as {"url": "https://..."}.
Without it the pages still work, but previews show no image.

Run after build.py:  python pipeline/build_pages.py
"""
import html
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
FONTS = os.path.join(ROOT, "pipeline", "fonts")
NAME = "בית הנבחרים"
LINE = "מעקב עצמאי אחרי נבחרי ציבור"   # beside the name wherever it is seen outside the site: the name alone is also the US House's in Hebrew
W, H = 1200, 630
NAVY, NAVY2, GOLD, GOLD2, MUTE = (11, 24, 40), (20, 44, 72), (201, 164, 92), (233, 207, 148), (170, 184, 203)


def site_url():
    u = os.environ.get("SITE_URL", "").strip()
    if not u:
        try:
            u = json.load(open(os.path.join(ROOT, "data", "site.json"))).get("url", "").strip()
        except (OSError, ValueError):
            u = ""
    return (u.rstrip("/") + "/") if u else ""


def font(name, size, weight):
    f = ImageFont.truetype(os.path.join(FONTS, name), size, layout_engine=ImageFont.Layout.RAQM)
    f.set_variation_by_name(weight)
    return f


def serif(size, weight="ExtraBold"):   # headings: the site has one family, Heebo
    return font("Heebo[wght].ttf", size, "ExtraBold")


def sans(size, weight="Medium"):
    return font("Heebo[wght].ttf", size, weight)


def rtl(d, xy, text, f, fill, anchor="ra"):
    """Right-aligned Hebrew text; raqm handles the bidi of numbers and Latin inside it."""
    d.text(xy, text, font=f, fill=fill, anchor=anchor, direction="rtl", language="he")


def fit_text(d, text, maker, size, min_size, width):
    while size > min_size and d.textlength(text, font=maker(size), direction="rtl") > width:
        size -= 2
    f = maker(size)
    while d.textlength(text, font=f, direction="rtl") > width and len(text) > 4:
        text = text[:-2].rstrip() + "…"
    return text, f


def hexrgb(c, default=NAVY2):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", c or "")
    return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)) if m else default


def background(color):
    img = Image.new("RGB", (W, H), NAVY)
    glow = Image.new("RGB", (W, H), NAVY)
    g = ImageDraw.Draw(glow)
    g.ellipse((-260, -320, 760, 620), fill=tuple(int(a * .55 + b * .45) for a, b in zip(color, NAVY2)))
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    img = Image.blend(img, glow, .85)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 7), fill=GOLD)
    return img, d


def paste_round(img, im, box, radius):
    x, y, w, h = box
    im = im.convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS).crop((0, 0, w, h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    img.paste(im, (x, y), mask)


def logo_plate(img, path, x_right, y, h=58):
    """The party logo on a white plate (most logos are drawn for a light background)."""
    try:
        lg = Image.open(path).convert("RGBA")
    except OSError:
        return x_right
    s = min((h - 14) / lg.height, 150 / lg.width)
    lg = lg.resize((max(1, round(lg.width * s)), max(1, round(lg.height * s))), Image.LANCZOS)
    pw = lg.width + 22
    plate = Image.new("RGBA", (pw, h), (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle((0, 0, pw - 1, h - 1), 12, fill=(255, 255, 255, 255))
    plate.alpha_composite(lg, ((pw - lg.width) // 2, (h - lg.height) // 2))
    img.paste(plate, (x_right - pw, y), plate)
    return x_right - pw - 16


def footer(d, generated, line=""):
    d.line((60, H - 78, W - 60, H - 78), fill=(255, 255, 255, 40), width=1)
    rtl(d, (W - 60, H - 40), NAME, serif(34), GOLD2, "rm")
    if line:
        rtl(d, (W - 60 - d.textlength(NAME, font=serif(34), direction="rtl") - 18, H - 38), line, sans(23), (219, 228, 240), "rm")
    d.text((60, H - 40), f"לפי הנתונים הרשמיים של הכנסת · {generated}", font=sans(21), fill=MUTE,
           anchor="lm", direction="rtl", language="he")


def card(p, info, generated, out):
    color = hexrgb(info["color"])
    img, d = background(color)
    # the photo, at the right edge (the start of a Hebrew line)
    ph = os.path.join(SITE, "img", "p", f"{p['id']}.webp")
    px, pw, phh = W - 60 - 300, 300, 400
    if os.path.exists(ph):
        d.rounded_rectangle((px - 6, 54, px + pw + 6, 54 + phh + 12), 26, fill=color)
        paste_round(img, Image.open(ph), (px, 60, pw, phh), 22)
    else:
        px = W - 60
    right = px - 44
    width = right - 60
    t, f = fit_text(d, p["name"], serif, 84, 54, width)
    rtl(d, (right, 84), t, f, (255, 255, 255))
    y = 84 + f.size + 24
    if info["role"]:
        t, f = fit_text(d, info["role"], lambda s: sans(s, "Bold"), 32, 24, width)
        rtl(d, (right, y), t, f, GOLD2)
        y += f.size + 18
    x = right
    if info["logo"]:
        x = logo_plate(img, os.path.join(SITE, info["logo"]), right, y)
    t, f = fit_text(d, info["line"], sans, 28, 20, x - 60)
    rtl(d, (x, y + 29), t, f, (219, 228, 240), "rm")
    y += 58 + 34
    # up to three numbers
    stats = info["stats"][:3]
    if stats:
        gap, tw = 16, (width - 16 * (len(stats) - 1)) / len(stats) if len(stats) > 1 else min(width, 300)
        tw = min(tw, 250)
        for i, (big, small, good) in enumerate(stats):
            x1 = right - i * (tw + gap)
            d.rounded_rectangle((x1 - tw, y, x1, y + 130), 18, fill=(255, 255, 255, 18) if False else (27, 46, 70))
            rtl(d, (x1 - 20, y + 18), big, serif(54), good or (255, 255, 255))
            t, f = fit_text(d, small, sans, 21, 16, tw - 36)
            rtl(d, (x1 - 20, y + 92), t, f, MUTE)
    footer(d, generated)
    img.save(out, "JPEG", quality=86, optimize=True, progressive=True)


def site_card(D, out):
    img, d = background((26, 58, 94))
    faces = [f for f in D.get("photos", [])][:60]
    # a wall of faces on the left, fading into the background
    cols, size = 6, 92
    wall = Image.new("RGB", (cols * size, 6 * size), NAVY)
    for i, pid in enumerate(faces[:cols * 6]):
        try:
            fc = Image.open(os.path.join(SITE, "img", "f", f"{pid}.webp")).convert("RGB").resize((size - 6, size - 6))
        except OSError:
            continue
        m = Image.new("L", fc.size, 0)
        ImageDraw.Draw(m).ellipse((0, 0, fc.width - 1, fc.height - 1), fill=255)
        wall.paste(fc, ((i % cols) * size + 3, (i // cols) * size + 3), m)
    fade = Image.linear_gradient("L").rotate(-90).resize(wall.size)
    img.paste(wall, (-40, 40), fade.point(lambda v: int(v * .75)))
    rtl(d, (W - 70, 120), "120 נבחרים.", serif(92), (255, 255, 255))
    rtl(d, (W - 70, 230), "מה הם עושים בשבילך?", serif(64), GOLD2)
    rtl(d, (W - 70, 340), "בואו לראות מי באמת עובד,", sans(32), (219, 228, 240))
    rtl(d, (W - 70, 384), "ומי בעיקר עושה רעש.", sans(32), (219, 228, 240))
    footer(d, he_date(D["generated"][:10]), LINE)
    img.save(out, "JPEG", quality=86, optimize=True, progressive=True)


def he_date(s):
    return f"{s[8:10]}.{s[5:7]}.{s[:4]}" if s and len(s) >= 10 else ""


def person_info(p, D):
    N = D["now"]
    K = str(N["knesset"])
    nm = {m["pid"]: m for m in N["members"]}
    gov = {g["pid"]: g for g in N["government"]}
    colors = {f["name"]: f.get("color") for f in N["factions"]}
    for party in D.get("parties", []):
        colors.setdefault(party.get("name"), party.get("color"))
    logos = N.get("logos", {})
    ks = sorted(p["k"], key=int)
    fem = p.get("female")
    g = gov.get(p["id"])
    m = nm.get(p["id"])
    faction = (m or {}).get("faction") or (g or {}).get("faction") or (p["k"][ks[-1]]["faction"] if ks else "")
    role = g["roles"] if g else ""
    if m:
        line = f"{faction} · {'חברת' if fem else 'חבר'} הכנסת ה-{K}"
    elif g:
        line = f"{faction + ' · ' if faction else ''}{'אינה חברת' if fem else 'אינו חבר'} כנסת"
    elif ks:
        line = f"{faction} · {'כיהנה' if fem else 'כיהן'} בכנסת ה-{ks[-1]}"
    else:
        line = faction or ""
    stats, desc = [], []
    if role:
        desc.append(role)
    cur = p["k"].get(K)
    if cur and cur.get("votesHeld"):
        stats.append((f"{round(cur['voteRate'])}%", f"השתתפות בהצבעות בכנסת ה-{K}", None))
        desc.append(f"{'השתתפה' if fem else 'השתתף'} ב-{round(cur['voteRate'])}% מההצבעות במליאה בכנסת ה-{K}")
    # the latest full score; the interim score of a new Knesset only when there is no full one
    scored = [k for k in ks if p["k"][k].get("score") is not None]
    full = [k for k in scored if not p["k"][k].get("interim")]
    initiated = "הצעות חוק שיזמה" if fem else "הצעות חוק שיזם"
    if scored:
        k = (full or scored)[-1]
        e = p["k"][k]
        sc = round(e["score"])
        kind = "ציון ביניים" if e.get("interim") else "ציון פעילות"
        good = (17, 160, 110) if sc >= 67 else (236, 106, 85) if sc < 34 else (233, 190, 90)
        stats.append((str(sc), f"{kind}, הכנסת ה-{k}", good))
        if e["track"] == "mk" and e.get("blocOf"):
            side = "חברי הקואליציה" if e.get("bloc") == "co" else "חברי האופוזיציה"
            desc.append(f"{kind} {sc} בכנסת ה-{k}: מקום {e['blocRank']} מתוך {e['blocOf']} {side}")
        else:
            desc.append(f"ציון {sc} {'כשרה' if fem else 'כשר'} בכנסת ה-{k}")
        if e["track"] == "mk":
            b = e["bills"]["lead"]
            stats.append((str(b), f"{initiated}, הכנסת ה-{k}", None))
    elif cur and cur.get("bills"):
        stats.append((str(cur["bills"]["lead"]), f"{initiated}, הכנסת ה-{K}", None))
    title = f"{p['name']}{' · ' + role.split(',')[0] if role else ''}"
    description = (". ".join(desc) + ". " if desc else "") + "נוכחות, הצבעות, חקיקה, פיקוח והוצאות, לפי הנתונים הרשמיים של הכנסת."
    return {"title": title, "description": description, "role": role.replace(", ", " · "), "line": line,
            "logo": logos.get(faction), "color": colors.get(faction), "stats": stats}


PAGE = """<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {site}</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="profile">
<meta property="og:locale" content="he_IL">
<meta property="og:site_name" content="{site}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{name}: כרטיס נתונים">
{url_meta}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{img}">
<meta http-equiv="refresh" content="0; url={target}">
<script>location.replace({target_js} + location.search)</script>
<style>body{{font:18px/1.5 system-ui,sans-serif;background:#0b1828;color:#fff;display:grid;place-items:center;min-height:100vh;margin:0;padding:20px;text-align:center}}a{{color:#e9cf94}}img{{max-width:100%;height:auto;border-radius:14px}}</style>
</head>
<body>
<main>
<img src="../og/{id}.jpg" width="600" height="315" alt="">
<h1>{name}</h1>
<p>{desc}</p>
<p><a href="{target}">לדף המלא של {name} ←</a></p>
</main>
</body>
</html>
"""


def main():
    D = json.load(open(os.path.join(SITE, "data.json")))
    base = site_url()
    os.makedirs(os.path.join(SITE, "p"), exist_ok=True)
    os.makedirs(os.path.join(SITE, "og"), exist_ok=True)
    generated = he_date(D["generated"][:10])
    people = list(D["people"])
    known = {p["id"] for p in people}
    # ministers who are not MKs and have no record in the Knesset data still get a page
    for g in D["now"]["government"]:
        if g["pid"] not in known:
            people.append({"id": g["pid"], "name": g["name"], "female": False, "k": {}})
    only = {int(a) for a in sys.argv[1:] if a.isdigit()}
    ids = []
    for p in people:
        ids.append(p["id"])
        if only and p["id"] not in only:
            continue
        info = person_info(p, D)
        card(p, info, generated, os.path.join(SITE, "og", f"{p['id']}.jpg"))
        e = html.escape
        page_url = f"{base}p/{p['id']}.html" if base else ""
        img = f"{base}og/{p['id']}.jpg" if base else f"../og/{p['id']}.jpg"
        target = f"../#mk-{p['id']}" if p["k"] else "../#government"
        url_meta = (f'<meta property="og:url" content="{e(page_url)}">\n<link rel="canonical" href="{e(page_url)}">\n'
                    if page_url else "")
        with open(os.path.join(SITE, "p", f"{p['id']}.html"), "w", encoding="utf-8") as fh:
            fh.write(PAGE.format(title=e(info["title"]), site=e(NAME), desc=e(info["description"]), img=e(img),
                                 url_meta=url_meta, target=e(target), target_js=json.dumps(target), id=p["id"],
                                 name=e(p["name"])))
    site_card(D, os.path.join(SITE, "og", "site.jpg"))
    # point the home page's own preview at the site card
    idx = os.path.join(SITE, "index.html")
    s = open(idx, encoding="utf-8").read()
    s = re.sub(r'\n<meta property="og:(image|url)"[^>]*>|\n<meta name="twitter:image"[^>]*>|\n<link rel="canonical"[^>]*>', "", s)
    extra = f'\n<meta property="og:image" content="{base}og/site.jpg">\n<meta name="twitter:image" content="{base}og/site.jpg">'
    if base:
        extra += f'\n<meta property="og:url" content="{base}">\n<link rel="canonical" href="{base}">'
    s = s.replace('\n<meta name="twitter:card" content="summary_large_image">',
                  extra + '\n<meta name="twitter:card" content="summary_large_image">', 1)
    open(idx, "w", encoding="utf-8").write(s)
    # tell the app the pages exist, so share links use them
    D["pages"] = True
    json.dump(D, open(os.path.join(SITE, "data.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    if base:
        urls = [base] + [f"{base}p/{i}.html" for i in ids]
        with open(os.path.join(SITE, "sitemap.xml"), "w", encoding="utf-8") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
            fh.writelines(f"  <url><loc>{html.escape(u)}</loc></url>\n" for u in urls)
            fh.write("</urlset>\n")
    with open(os.path.join(SITE, "robots.txt"), "w", encoding="utf-8") as fh:
        fh.write("User-agent: *\nAllow: /\n" + (f"Sitemap: {base}sitemap.xml\n" if base else ""))
    print(f"{len(ids)} share pages{' for ' + base if base else ' (no SITE_URL: previews will have no image)'}")
    from split_data import split
    split()
    # the pages ask for the current script and stylesheet, never a cached older one
    from stamp_assets import stamp
    stamp()


if __name__ == "__main__":
    main()

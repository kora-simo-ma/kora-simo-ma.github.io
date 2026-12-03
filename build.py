#!/usr/bin/env python3
"""Kora static site generator (v15).

Usage:   python3 build.py            ->  writes the finished site to ./dist
Needs:   Python 3.8+ only (no packages).

Everything the site shows comes from:
  data/kora.json      leagues, teams, standings, matches (MOCK data today)
  src/pages/*.html    section and article bodies
  src/partials/*      header, footer, notice
  src/assets/*        CSS, JS, logos
Edit the two switches below, run the script, upload ./dist.
"""
import json, os, re, shutil, sys, unicodedata, html as H
from datetime import datetime, timedelta, timezone

# ============================ SETTINGS ============================
BASE_URL = os.environ.get("KORA_BASE_URL", "https://www.example.com")  # 1) your real domain, no trailing slash
NOINDEX  = os.environ.get("KORA_NOINDEX", "1") != "0"                  # 2) True = hidden from Google. Set to False ONLY when the data is real.
SITE     = "Kora | كورة"
REAL     = os.environ.get("KORA_REAL", "0") == "1"                   # 3) 1 = use data/kora_real.json (real results; run real_data.py first)
# ==================================================================

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC, OUT = os.path.join(ROOT, "src"), os.path.join(ROOT, "dist")
BASE_URL = BASE_URL.rstrip("/")
TZ = timezone(timedelta(0))                       # Morocco: GMT (UTC+0) since 2026-09-20
NOW = datetime.now(TZ)
if os.environ.get("KORA_DATE"):
    NOW = datetime.strptime(os.environ["KORA_DATE"], "%Y-%m-%d").replace(tzinfo=TZ, hour=12)
TODAY = NOW.date()
BUILD_ISO = TODAY.isoformat()

def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f: return f.read()
def esc(s): return H.escape(str(s), quote=True)
def slug(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", x).strip("-")

DATA = json.loads(rd("data/kora_real.json" if REAL else "data/kora.json"))
LEAGUES, MATCHES = DATA["leagues"], DATA["matches"]
LOGOS = sorted(os.listdir(os.path.join(SRC, "assets/logos")), key=lambda f: int(f.split(".")[0]) if f[0].isdigit() else 999)
LOGO_FILE = {int(f.split(".")[0]): f for f in LOGOS if f[0].isdigit()}

# ---------------- URLs ----------------
def u_league(i): return "/league/%s/" % slug(LEAGUES[i]["en"])
def u_team(t):   return "/team/%s/" % t["slug"]
def u_match(m):  return "/match/%d/%s-vs-%s/" % (m["id"], slug(TEAMS[m["home"]]["n"]), slug(TEAMS[m["away"]]["n"]))
def u_news(n):   return "/news/%d/" % n
def abs_url(p):  return BASE_URL + p

# ---------------- teams ----------------
TEAMS = {}                      # arabic name -> team dict
for gi, g in enumerate(LEAGUES):
    for c in g["teams"]:
        t = dict(a=c["a"], n=c["n"], b=c["b"], i=c["i"], c=c.get("c"), league=gi, slug=slug(c["n"]))
        TEAMS[c["a"]] = t
# matches: logo index per side, league
MATCH_LOGO = {}
for m in MATCHES:
    MATCH_LOGO[m["home"]] = m["hl"]; MATCH_LOGO[m["away"]] = m["al"]
for m in MATCHES:                                       # teams only seen in matches
    for k in ("home", "away"):
        if m[k] not in TEAMS:
            print("WARNING team not in data:", m[k]); sys.exit(1)
for a, t in TEAMS.items():
    if t["i"] is None and a in MATCH_LOGO: t["i"] = MATCH_LOGO[a]
ph_written = {}
REMOTE_LOGOS = set()
def logo(t):
    """URL of a team's logo; teams without one get a generated badge file."""
    if t["i"] is not None and t["i"] in LOGO_FILE: return "/assets/logos/" + LOGO_FILE[t["i"]]
    if t.get("c"): fn = "t%d.png" % t["c"]; REMOTE_LOGOS.add(fn); return "/assets/logos/" + fn
    fn = "badge-%s.svg" % slug(t["b"]); ph_written[fn] = t["b"]; return "/assets/logos/" + fn
def badge_svg(b):
    fs = 11 if len(b) > 2 else 12
    return ("<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48'><circle cx='24' cy='24' r='21' fill='#091c3e' "
            "stroke='#ffffff' stroke-width='4'/><text x='24' y='29' font-family='Arial,sans-serif' font-size='%d' font-weight='bold' "
            "fill='#ffffff' text-anchor='middle'>%s</text></svg>" % (fs, esc(b)))
def league_logo(i): return "/assets/logos/" + LOGO_FILE[LEAGUES[i]["logo"]]
def norm(x):
    x = (x or "").lower()
    x = re.sub(r"[\u064B-\u0652\u0640]", "", x); x = re.sub(r"[أإآٱ]", "ا", x)
    x = x.replace("ة", "ه").replace("ى", "ي")
    x = re.sub(r"[^a-z0-9\u0600-\u06FF ]", "", x)
    return re.sub(r"\s+", " ", x).strip()

# ---------------- dates / helpers ----------------
WD = ["الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت","الأحد"]
MO = ["يناير","فبراير","مارس","أبريل","ماي","يونيو","يوليوز","غشت","شتنبر","أكتوبر","نونبر","دجنبر"]
def dstr(d): return "%s %d %s %d" % (WD[d.weekday()], d.day, MO[d.month-1], d.year)
for m in MATCHES:
    m["date"] = TODAY + timedelta(days=m["day"])
    m["iso"] = "%sT%s:00+00:00" % (m["date"].isoformat(), m["time"])
    m["url"] = None   # filled below

for m in MATCHES: m["url"] = u_match(m)
def ldjson(o): return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

# ---------------- link rewriting for fragments ----------------
STATIC = ["home","news","competitions","teams","players","matches","now","today","tomorrow","yesterday","live","tennis","photos","favorites"]
def fix(h):
    h = re.sub(r'href="#/article/(\d+)"', lambda m: 'href="%s"' % u_news(int(m.group(1))), h)
    h = h.replace('href="#/home"', 'href="/"')
    h = re.sub(r'href="#/(%s)"' % "|".join(STATIC), r'href="/\1/"', h)
    h = re.sub(r'<img data-u="(\d+)" alt="">', lambda m: '<img src="/assets/logos/%s" alt="" width="46" height="46" loading="lazy">' % LOGO_FILE[int(m.group(1))], h)
    h = re.sub(r'<a ((?:[^>]*?) ?)href="#"', lambda m: "<a " + m.group(1).strip() if m.group(1).strip() else "<a", h)
    return h

# ---------------- page shell ----------------
HEADER = rd("src/partials/header.html").replace('<div class="logo" dir="ltr" aria-label="Kora">', '<a class="logo" href="/" dir="ltr" aria-label="Kora">')
HEADER = HEADER.replace("<small>كورة</small></div>", "<small>كورة</small></a>").replace('<input placeholder="جميع الدول">', '<input placeholder="جميع الدول" aria-label="جميع الدول">')
NOTE, FOOTER = rd("src/partials/note.html"), rd("src/partials/footer.html")

# Adsterra ad units (gentle formats only: 320x50 + 300x250 banners, Social Bar / In-Page Push).
AD_B320 = ('<div class="ads"><script>atOptions={\'key\':\'4716a246038c618eff938dea29922e64\',\'format\':\'iframe\',\'height\':50,\'width\':320,\'params\':{}};</script>'
           '<script data-cfasync="false" src="https://bauval.org/22/4716a246038c618eff938dea29922e64"></script></div>\n')
AD_B300 = ('<div class="ads"><script>atOptions={\'key\':\'cf1cc04fc01a55804fdaff2615052906\',\'format\':\'iframe\',\'height\':250,\'width\':300,\'params\':{}};</script>'
           '<script data-cfasync="false" src="https://bauval.org/22/cf1cc04fc01a55804fdaff2615052906"></script></div>\n')
AD_SOCIAL = '<script data-cfasync="false" src="https://bauval.org/14/472f9082eda078394e2ccf8ef88d0612"></script>\n'
if REAL:
    NOTE = ""
    FOOTER = '<footer><a class="dl" href="/app/">حمل التطبيق</a> · <a class="dl" href="/privacy/">الخصوصية</a> · <span class="upd">آخر تحديث للبيانات: %s (توقيت المغرب)</span></footer>\n' % DATA.get("generated", "")[:16].replace("T", " ")
DEMO_PHRASES = ["(بيانات تجريبية)", " · بيانات وهمية", "موسم تجريبي", "(نموذج)"]
REAL_PREFIX = ("/match/", "/league/", "/team/", "/matches/", "/today/", "/tomorrow/", "/yesterday/", "/now/", "/competitions/", "/teams/", "/")
NAV = [("/", "الرئيسية", "home"), ("/news/", "أخبار", "news"), ("/competitions/", "مسابقات", "competitions"), ("/teams/", "فرق", "teams"),
       ("/players/", "لاعبون", "players"), ("/matches/", "مباريات", "matches"), ("/now/", "الآن", "now"), ("/today/", "اليوم", "today"),
       ("/tomorrow/", "غدا", "tomorrow"), ("/yesterday/", "أمس", "yesterday"), ("/live/", "أحداث حية", "live"), ("/tennis/", "تنس", "tennis"),
       ("/photos/", "صور", "photos"), ("/favorites/", "مفضلتي", "favorites")]
FAVICON = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='15' fill='%23ff8a00'/%3E%3Ctext x='16' y='22' font-size='18' font-weight='bold' text-anchor='middle' fill='%230b1f3a' font-family='Arial'%3EK%3C/text%3E%3C/svg%3E"
PAGES = []     # (path, indexable)
CSS_V = ""

def page(path, title, desc, body, active=None, ld=None, typ="website", index=True, h1=None):
    """Write one complete HTML file for URL `path` ('/news/' -> dist/news/index.html)."""
    if REAL and (path == "/" or (path.startswith(REAL_PREFIX) and not path.startswith(("/news/",)))):
        for ph in DEMO_PHRASES:
            title, desc, body = title.replace(ph, ""), desc.replace(ph, ""), body.replace(ph, "")
        body = body.replace("<small></small>", "").replace("قوائم تجريبية (نموذج). ", "")
        if ld: ld = json.loads(json.dumps(ld, ensure_ascii=False).replace("(بيانات تجريبية)", ""))
    robots = "noindex,nofollow" if (NOINDEX or not index) else "index,follow,max-image-preview:large"
    nav = "".join('<a href="%s"%s>%s</a>' % (u, ' class="on" aria-current="page"' if k == active else "", n) for u, n, k in NAV)
    url = abs_url(path)
    head = (
        '<!DOCTYPE html>\n<html lang="ar" dir="rtl">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>%s</title>\n<meta name="description" content="%s">\n<meta name="theme-color" content="#0b1f3a">\n'
        '<meta name="robots" content="%s">\n<link rel="icon" href="%s">\n<link rel="manifest" href="/manifest.webmanifest">\n<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">\n<link rel="canonical" href="%s">\n'
        '<meta property="og:site_name" content="%s">\n<meta property="og:type" content="%s">\n<meta property="og:locale" content="ar_AR">\n'
        '<meta property="og:title" content="%s">\n<meta property="og:description" content="%s">\n<meta property="og:url" content="%s">\n'
        '<meta property="og:image" content="%s/assets/img/og.png">\n<meta name="twitter:card" content="summary_large_image">\n'
        '<link rel="stylesheet" href="/assets/style.css?v=%s">\n'
        % (esc(title), esc(desc), robots, FAVICON, esc(url), esc(SITE), typ, esc(title), esc(desc), esc(url), BASE_URL, CSS_V))
    if ld: head += '<script type="application/ld+json">%s</script>\n' % ldjson(ld)
    head += '<script data-goatcounter="https://korasimo.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>\n'
    head += "</head>\n<body>\n<div class=\"wrap\">\n"
    out = (head + HEADER + '\n<nav aria-label="التنقل الرئيسي">' + nav + "</nav>\n" + NOTE + (AD_B320 if REAL else '<div class="ads">مساحة إعلان (نموذج)</div>\n')
           + '<main class="view on">\n' + body + "\n</main>\n" + (AD_B300 if REAL else '') + FOOTER + '</div>\n'
           + (AD_SOCIAL if REAL else '') + '<script src="/assets/app.js?v=%s" defer></script>\n</body>\n</html>\n' % CSS_V)
    fn = os.path.join(OUT, path.strip("/"), "index.html") if path != "/" else os.path.join(OUT, "index.html")
    os.makedirs(os.path.dirname(fn), exist_ok=True)
    with open(fn, "w", encoding="utf-8") as f: f.write(out)
    PAGES.append((path, index))

def crumbs(items):
    """items: [(href|None, label)] -> html + JSON-LD list."""
    h = " › ".join(('<a href="%s">%s</a>' % (a, esc(b))) if a else esc(b) for a, b in items)
    l = [{"@type": "ListItem", "position": i + 1, "name": b, **({"item": abs_url(a)} if a else {})} for i, (a, b) in enumerate(items)]
    return '<div class="crumb">%s</div>' % h, {"@type": "BreadcrumbList", "itemListElement": l}
def graph(*nodes): return {"@context": "https://schema.org", "@graph": [n for n in nodes if n]}
WEBSITE = {"@type": "WebSite", "name": SITE, "url": abs_url("/"), "inLanguage": "ar"}

# ---------------- match list html ----------------
WD = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
def daylabel(d):
    if d == 0: return "اليوم"
    if d == 1: return "غدا"
    x = TODAY + timedelta(days=d)
    return "%s %s" % (WD[x.weekday()], x.strftime("%d/%m"))
def pill(m):
    if m["status"] == "live":
        return '<div class="pill live"><i>%s</i><i>-</i><i>%s</i><small>مباشر %d\'</small></div>' % (m["score"][0], m["score"][1], m["minute"])
    if m["status"] == "done":
        return '<div class="pill"><i>%s</i><i>-</i><i>%s</i><small>%s</small></div>' % (m["score"][0], m["score"][1], "أمس · انتهت" if m["day"] == -1 else ("انتهت" if m["day"] == 0 else "انتهت · " + (TODAY + timedelta(days=m["day"])).strftime("%d/%m")))
    return '<div class="pill">%s<small>%s</small></div>' % (m["time"], daylabel(m["day"]))
def row(m):
    h, a = TEAMS[m["home"]], TEAMS[m["away"]]
    return ('<div class="m" data-s="%s" data-k="%d" data-id="%d">\n'
            '  <a class="team home" href="%s"><span>%s</span><img class="crest" alt="" src="%s" width="26" height="26" loading="lazy"></a>\n'
            '  <div>%s<div class="ch">%s</div><a class="ml" href="%s" aria-label="تفاصيل مباراة %s و%s">تفاصيل المباراة ›</a></div>\n'
            '  <a class="team away" href="%s"><img class="crest" alt="" src="%s" width="26" height="26" loading="lazy"><span>%s</span></a>\n</div>\n'
            % (m["status"], m["league"], m["id"], u_team(h), esc(m["home"]), logo(h), pill(m), esc(m["channel"]), m["url"], esc(m["home"]), esc(m["away"]),
               u_team(a), logo(a), esc(m["away"])))
def match_rows(ms, head_links=True):
    out = ""
    for gi in sorted({m["league"] for m in ms}):
        out += '<div class="sub" data-k="%d"><img class="lg" alt="" src="%s" width="20" height="20" loading="lazy"><a href="%s">%s</a></div>\n' % (gi, league_logo(gi), u_league(gi), esc(LEAGUES[gi]["ar"]))
        out += "".join(row(m) for m in ms if m["league"] == gi)
    return out
def matches_section(ms, title, active_day=None, chips=True, tag="h2", controls=True):
    days = "".join('<a href="/%s/"%s>%s</a>' % (k, ' class="on"' if k == active_day else "", n) for k, n in (("yesterday", "أمس"), ("today", "اليوم"), ("tomorrow", "غدا")))
    sel = "".join('<option value="%d">%s</option>' % (gi, esc(LEAGUES[gi]["ar"])) for gi in sorted({m["league"] for m in ms}))
    ctl = ('<div class="ctl"><div class="days" id="days">%s</div><div class="row2">%s<select id="lg" aria-label="الدوري"><option value="">كل الدوريات</option>%s</select></div></div>\n'
           % (days, '<div class="chips" id="st"><span class="on" data-f="all">كل الحالات</span><span data-f="live">مباشر</span><span data-f="done">انتهت</span><span data-f="soon">لم تبدأ</span></div>' if chips else "", sel))
    emp = '<div class="empty" id="empty"%s>لا توجد مباريات بهذا الاختيار (بيانات تجريبية)</div>\n' % ("" if not ms else " hidden")
    if not controls: return '<section class="matches">\n<%s>%s</%s>\n%s%s</section>' % (tag, title, tag, emp, match_rows(ms))
    return '<section class="matches" data-filter>\n<%s>%s</%s>\n%s%s%s</section>' % (tag, title, tag, ctl, emp, match_rows(ms))

def ev_ld(m):
    d = {"@type": "SportsEvent", "name": "%s ضد %s" % (m["home"], m["away"]), "startDate": m["iso"], "sport": "Association football", "inLanguage": "ar",
         "url": abs_url(m["url"]), "description": "%s: %s ضد %s (بيانات تجريبية)" % (LEAGUES[m["league"]]["ar"], m["home"], m["away"]),
         "homeTeam": team_ld(m["home"]), "awayTeam": team_ld(m["away"]), "superEvent": {"@type": "SportsEvent", "name": LEAGUES[m["league"]]["ar"], "url": abs_url(u_league(m["league"]))}}
    if m["status"] == "soon": d["eventStatus"] = "https://schema.org/EventScheduled"
    return d
def team_ld(a):
    t = TEAMS[a]; return {"@type": "SportsTeam", "name": t["a"], "alternateName": t["n"], "sport": "Association football", "url": abs_url(u_team(t))}
def items_ld(ms): return {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": ev_ld(m)} for i, m in enumerate(ms[:20])]}

# ---------------- mock events + line-ups (same logic as v14) ----------------
def rnd(seed):
    x = [seed * 9301 + 49297]
    def r():
        x[0] = (x[0] * 9301 + 49297) % 233280; return x[0] / 233280
    return r
def events(m):
    if REAL: return m.get("ev", [])
    R = rnd(m["id"] * 7 + 3); out = []
    if m["status"] == "soon": return out
    mx = m["minute"]
    def tm(lo, hi):
        hi = min(hi, mx)
        if hi < lo: hi = lo
        return lo + int(R() * (hi - lo + 1))
    def team(): return m["home"] if R() < .5 else m["away"]
    for _ in range(1 + int(R() * 3)):
        mi = tm(8, mx)
        if mi <= mx: out.append(dict(m=mi, k="y", t=team(), n=2 + int(R() * 10)))
    if m["id"] % 3 == 0 and mx >= 30: out.append(dict(m=tm(25, mx), k="r", t=team(), n=2 + int(R() * 10)))
    if mx >= 46:
        for _ in range(1 + int(R() * 2)):
            mi2 = tm(46, mx); out.append(dict(m=mi2, k="s", t=team(), o=2 + int(R() * 10), n=12 + int(R() * 5)))
    out.sort(key=lambda e: e["m"]); return out
POS = ["حارس مرمى","مدافع","مدافع","مدافع","مدافع","وسط","وسط","وسط","مهاجم","مهاجم","مهاجم"]
def lineup(team, probable):
    h = '<div><h3>%s</h3>%s<ol>' % (esc(team), '<small style="color:#66788f">التشكيلة المتوقعة</small>' if probable else "")
    for i in range(1, 12): h += '<li><b>%d</b>لاعب %d<small>%s</small></li>' % (i, i, POS[i - 1])
    h += '</ol><h4>الاحتياط</h4><ol class="bn">'
    for i in range(12, 17): h += '<li><b>%d</b>لاعب %d</li>' % (i, i)
    return h + "</ol></div>"

def lu_title(m):
    if not REAL: return "التشكيلة المتوقعة (نموذج)" if m["status"] == "soon" else "التشكيلة (نموذج)"
    lu = m.get("lu")
    return "التشكيلة" if lu and lu["home"].get("confirmed") else "التشكيلة المتوقعة (غير مؤكدة)"
def lu_html(m):
    if not REAL: return lineup(m["home"], m["status"] == "soon") + lineup(m["away"], m["status"] == "soon")
    lu = m.get("lu")
    if not lu: return '<div style="color:#66788f">التشكيلة غير متوفرة بعد.</div>'
    out = ""
    for key, team in (("home", m["home"]), ("away", m["away"])):
        t = lu[key]
        out += '<div><h3>%s</h3><small style="color:#66788f">%s</small><ol>' % (esc(team), esc(t.get("formation") or ""))
        out += "".join("<li>%s</li>" % esc(p) for p in t["start"])
        out += "</ol>"
        if t.get("bench"): out += '<h4>الاحتياط</h4><ol class="bn">' + "".join("<li>%s</li>" % esc(p) for p in t["bench"]) + "</ol>"
        out += "</div>"
    return out
def build_match(m):
    h, a, lg = TEAMS[m["home"]], TEAMS[m["away"]], LEAGUES[m["league"]]
    stt = "● مباشر %d'" % m["minute"] if m["status"] == "live" else ("انتهت" if m["status"] == "done" else "لم تبدأ بعد")
    sc = " - ".join(m["score"]) if m["score"] else "vs"
    crumb, bl = crumbs([("/", "الرئيسية"), ("/matches/", "مباريات"), (u_league(m["league"]), lg["ar"]), (None, "%s - %s" % (m["home"], m["away"]))])
    score = ('<div class="lscore"><div><img alt="" src="%s" width="52" height="52"><a href="%s">%s</a></div><div><div class="sc" style="direction:rtl;unicode-bidi:isolate">%s</div><div class="mn">%s</div></div>'
             '<div><img alt="" src="%s" width="52" height="52"><a href="%s">%s</a></div></div>' % (logo(h), u_team(h), esc(m["home"]), esc(sc), stt, logo(a), u_team(a), esc(m["away"])))
    info = ('<div class="mi"><div><small>التاريخ</small>%s</div><div><small>الموعد (بتوقيتك)</small>%s</div><div><small>%s</small>%s</div></div>'
            % (dstr(m["date"]), m["time"], ("القناة الناقلة (مثال)" if not REAL else {"listed": "القناة الناقلة (في المغرب)", "usual": "القناة المعتادة (غير مؤكدة)"}.get(m.get("channel_kind"), "القناة الناقلة")), esc(m["channel"])))
    ev = events(m)
    if m["status"] == "soon": evh = '<div style="display:block;color:#66788f">لم تبدأ المباراة بعد. ستظهر البطاقات والتبديلات هنا أثناء اللعب.</div>'
    elif not ev: evh = '<div style="display:block;color:#66788f">لا توجد بطاقات أو تبديلات حتى الآن.</div>'
    else: evh = ""
    for x in ev:
        if REAL:
            ic = {"s": '<i class="sb" aria-label="تبديل">⇄</i>', "g": '<i class="sb" aria-label="هدف">⚽</i>'}.get(x["k"]) or '<i class="cd %s" aria-label="%s"></i>' % (x["k"], "بطاقة صفراء" if x["k"] == "y" else "بطاقة حمراء")
            tx = {"s": "%s: تبديل (%s ↔ %s)" % (x["t"], x["p"], x["o"]), "g": "%s: هدف (%s)" % (x["t"], x["p"]), "y": "%s: بطاقة صفراء (%s)" % (x["t"], x["p"]), "r": "%s: بطاقة حمراء (%s)" % (x["t"], x["p"])}[x["k"]]
            evh += "<div><b>%d'</b><span>%s</span><span>%s</span></div>" % (x["m"], ic, esc(tx)); continue
        ic = '<i class="sb" aria-label="تبديل">⇄</i>' if x["k"] == "s" else '<i class="cd %s" aria-label="%s"></i>' % (x["k"], "بطاقة صفراء" if x["k"] == "y" else "بطاقة حمراء")
        tx = ("%s: تبديل (خروج لاعب %d، دخول لاعب %d)" % (x["t"], x["o"], x["n"])) if x["k"] == "s" else "%s: %s (لاعب %d)" % (x["t"], "بطاقة صفراء" if x["k"] == "y" else "بطاقة حمراء", x["n"])
        evh += "<div><b>%d'</b><span>%s</span><span>%s</span></div>" % (x["m"], ic, esc(tx))
    same = [o for o in MATCHES if o["league"] == m["league"] and o["id"] != m["id"]]
    rel = '<a href="%s">%s</a><a href="%s">%s</a><a href="%s">%s</a>' % (u_team(h), esc(m["home"]), u_team(a), esc(m["away"]), u_league(m["league"]), esc(lg["ar"]))
    rel += "".join('<a href="%s">%s ضد %s</a>' % (o["url"], esc(o["home"]), esc(o["away"])) for o in same)
    body = (crumb + '\n<div class="box"><h1>%s ضد %s | %s</h1>\n%s\n%s\n<div class="mnote">%s لا يوجد بث للمباراة في هذا الموقع.</div></div>\n'
            % (esc(m["home"]), esc(m["away"]), esc(lg["ar"]), score, info, ("بيانات تجريبية: التشكيلات والأحداث والقناة أمثلة وهمية." if not REAL else "النتائج والأحداث والتشكيلات من مصادر غير رسمية وقد تتأخر. القناة تظهر في المغرب حين تتوفر قائمة البث، وإلا نذكر القناة المعتادة للمسابقة."))
            + '<div class="box"><h2 class="t">الأحداث: البطاقات والتبديلات</h2><div class="tl">%s</div></div>\n' % evh
            + '<div class="box"><h2 class="t">%s</h2><div class="lu">%s</div></div>\n' % (lu_title(m), lu_html(m))
            + '<div class="box"><h2 class="t">روابط ذات صلة</h2><div class="rel">%s</div></div>' % rel)
    if REAL: body = re.sub(r'<div class="mnote">.*?</div>', "", body, flags=re.S)
    t = "%s ضد %s | %s | الموعد والقناة والتشكيلة | Kora" % (m["home"], m["away"], lg["ar"])
    d = "%s ضد %s في %s: الموعد %s، القناة الناقلة، التشكيلة والبطاقات والتبديلات (بيانات تجريبية)." % (m["home"], m["away"], lg["ar"], m["time"])
    page(m["url"], t, d, body, active="matches", ld=graph(ev_ld(m), bl), typ="article")

# ---------------- build ----------------
def teams_of(a): return [m for m in MATCHES if a in (m["home"], m["away"])]
def table(i):
    rows = LEAGUES[i].get("rows") if REAL else None
    if rows:
        top = 8 if LEAGUES[i]["en"] == "Champions League" else 4
        h = "<tr><th>#</th><th>الفريق</th><th>لعب</th><th>فاز</th><th>تعادل</th><th>خسر</th><th>له-عليه</th><th>نقاط</th></tr>"
        for r in rows:
            tm = TEAMS.get(r["t"])
            nm_ = ('<img src="%s" alt="" width="46" height="46" loading="lazy"><a href="%s">%s</a>' % (logo(tm), u_team(tm), esc(r["t"]))) if tm else esc(r["t"])
            h += '<tr%s><td>%d</td><td class="n">%s</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d-%d</td><td class="pts">%d</td></tr>' % (
                ' class="top4"' if r["pos"] <= top else "", r["pos"], nm_, r["p"], r["w"], r["d"], r["l"], r["gf"], r["ga"], r["pts"])
        return '<table class="st" data-i="%d">%s</table>' % (i, h)
    t = LEAGUES[i].get("standings")
    if not t: return ""
    def link(mm):
        n = mm.group(2).strip(); tm = TEAMS.get(n)
        return '<td class="n"><img data-u="%s" alt="">%s</td>' % (mm.group(1), '<a href="%s">%s</a>' % (u_team(tm), n) if tm else n)
    t = re.sub(r'<td class="n"><img data-u="(\d+)" alt="">([^<]*)</td>', link, t)
    return fix('<table class="st" data-i="%d">%s</table>' % (i, t))

# ---------------- original news generated from match data (REAL mode) ----------------
_STORIES = None
def stories():
    global _STORIES
    if _STORIES is None:
        from news_gen import build_stories
        _STORIES = sorted(build_stories(MATCHES, LEAGUES, lambda m: m["url"], u_league), key=lambda s: s["order"], reverse=True)
        for s in _STORIES: s["url"] = "/news/%s/" % s["key"]
    return _STORIES
def build_real_news():
    S = stories()
    def item(s, lead=False):
        return ('<a class="%s" href="%s" data-cat="%s"><div class="tx"><span class="tag">%s</span><%s>%s</%s><p>%s</p><div class="meta">%s</div></div></a>'
                % ("lead" if lead else "it", s["url"], esc(s["tag"]), esc(s["tag"]), "h2" if lead else "h3", esc(s["title"]), "h2" if lead else "h3", esc(s["P"][0]), esc(s["meta"])))
    tags = ["الكل"] + list(dict.fromkeys(s["tag"] for s in S))
    tabs = "".join('<button class="%s" data-c="%s">%s</button>' % ("on" if i == 0 else "", "" if i == 0 else esc(t), esc(t)) for i, t in enumerate(tags))
    body = ('<div class="crumb"><a href="/">الرئيسية</a> › أخبار</div><div class="two"><div class="box"><h1>أخبار كورة</h1>'
            '<p class="meta">أخبار قصيرة نكتبها تلقائيا من نتائج وبيانات المباريات. المصدر: 365Scores (غير رسمي).</p>'
            '<div class="tabs" id="nt">%s</div>%s<div id="nl">%s</div></div></div>' % (tabs, item(S[0], True), "".join(item(s) for s in S[1:])))
    page("/news/", "أخبار كرة القدم | " + SITE, "أخبار قصيرة مكتوبة من نتائج المباريات والترتيب.", body, "news",
         ld=graph(WEBSITE, {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": n + 1, "url": abs_url(s["url"]), "name": s["title"]} for n, s in enumerate(S)]}))
    for s in S:
        links = "".join('<li><a href="%s">%s</a></li>' % (u, esc(t)) for u, t in s["links"])
        rel = "".join('<a class="it" href="%s"><div><h3>%s</h3><div class="meta">%s</div></div></a>' % (r["url"], esc(r["title"]), esc(r["meta"])) for r in S if r is not s and r["tag"] == s["tag"])[:6000]
        h = ('<div class="crumb"><a href="/">الرئيسية</a> › <a href="/news/">أخبار</a> › %s</div><div class="two"><div class="box"><div class="art"><span class="tag">%s</span><h1>%s</h1>'
             '<div class="meta">%s</div>%s<ul>%s</ul><p class="meta">المصدر: بيانات 365Scores (غير رسمي). النص كتبه موقع كورة تلقائيا.</p></div></div>'
             '<div class="box"><h2 class="t">أخبار أخرى</h2>%s</div></div>'
             % (esc(s["tag"]), esc(s["tag"]), esc(s["title"]), esc(s["meta"]), "".join("<p>%s</p>" % esc(p) for p in s["P"]), links, rel))
        crumb, bl = crumbs([("/", "الرئيسية"), ("/news/", "أخبار"), (None, s["title"])])
        na = {"@type": "NewsArticle", "headline": s["title"], "inLanguage": "ar", "datePublished": BUILD_ISO, "mainEntityOfPage": abs_url(s["url"]), "description": s["P"][0]}
        page(s["url"], "%s | %s" % (s["title"], SITE), s["P"][0], h, "news", ld=graph(na, bl), typ="article")
def real_aside():
    S = stories()
    feat = "".join('<div class="f"><div class="tm">%s</div><h4><a href="%s">%s</a></h4></div>' % (esc(s["meta"]), s["url"], esc(s["title"])) for s in S[:3])
    news = "".join('<article><h3><a href="%s">%s</a></h3><p>%s</p></article>' % (s["url"], esc(s["title"]), esc(s["P"][0])) for s in S[3:7])
    return ('<aside class="side"><div class="feat">%s</div><div class="news"><h2>آخر الأخبار <a href="/news/" style="margin-inline-start:auto;font-size:12px;color:#ffc27a">كل الأخبار ›</a></h2>%s</div></aside>' % (feat, news))

# ---------------- real players / live / tennis / photos (REAL mode) ----------------
def real_players():
    PL = DATA.get("players", {})
    ids = [i for i in range(len(LEAGUES)) if str(i) in PL]
    tabs = "".join('<button class="%s" data-i="%d">%s</button>' % ("on" if n == 0 else "", i, esc(LEAGUES[i]["ar"])) for n, i in enumerate(ids))
    def tbl(i, key, head):
        h = "<tr><th>#</th><th>اللاعب</th><th>الفريق</th><th>%s</th></tr>" % head
        for n, r in enumerate(PL[str(i)][key], 1):
            tm = TEAMS.get(r["t"]); tt = '<a href="%s">%s</a>' % (u_team(tm), esc(r["t"])) if tm else esc(r["t"])
            h += '<tr><td>%d</td><td class="n">%s<small style="color:#66788f;font-weight:400"> · %s</small></td><td>%s</td><td class="pts">%d</td></tr>' % (n, esc(r["p"]), esc(r["pos"]), tt, r["v"])
        return h
    body = ""
    for n, i in enumerate(ids):
        for key, head, title in (("goals", "أهداف", "الهدافون"), ("assists", "صناعة", "أكثر صناعة للأهداف")):
            if not PL[str(i)].get(key): continue
            body += '<div class="tw"%s><h3 style="padding:10px 14px 0;font-size:14px">%s: %s</h3><table class="st" data-i="%d">%s</table></div>' % ("" if n == 0 else " hidden", title, esc(LEAGUES[i]["ar"]), i, tbl(i, key, head))
    crumb, bl = crumbs([("/", "الرئيسية"), (None, "لاعبون")])
    return crumb + '\n<div class="box"><h1>لاعبون: الهدافون وصناع الأهداف</h1><div class="tabs" id="lt">%s</div>%s</div>' % (tabs, body), bl
def real_live():
    live = [m for m in MATCHES if m["status"] == "live"]
    crumb, bl = crumbs([("/", "الرئيسية"), (None, "أحداث حية")])
    if not live:
        nxt = sorted([m for m in MATCHES if m["status"] == "soon"], key=lambda m: (m["day"], m["time"]))[:5]
        body = crumb + '\n<div class="box"><h1>أحداث حية</h1><div class="empty">لا توجد مباريات مباشرة الآن في المسابقات المغطاة.</div></div>'
        if nxt: body += '\n<section class="matches"><h2>المباريات القادمة</h2>%s</section>' % match_rows(nxt)
        return body, bl
    body = crumb + '\n<div class="box"><h1>أحداث حية</h1></div>'
    for m in live:
        ev = events(m)
        evh = "".join('<div><b>%d\'</b><span>%s</span><span>%s</span></div>' % (x["m"],
              {"s": '<i class="sb" aria-label="تبديل">⇄</i>', "g": '<i class="sb" aria-label="هدف">⚽</i>'}.get(x["k"]) or '<i class="cd %s"></i>' % x["k"],
              esc({"s": "%s: تبديل (%s ↔ %s)" % (x["t"], x["p"], x["o"]), "g": "%s: هدف (%s)" % (x["t"], x["p"]), "y": "%s: بطاقة صفراء (%s)" % (x["t"], x["p"]), "r": "%s: بطاقة حمراء (%s)" % (x["t"], x["p"])}[x["k"]])) for x in ev) or '<div style="display:block;color:#66788f">لا أحداث حتى الآن.</div>'
        body += '\n<section class="matches">%s<div class="tl">%s</div></section>' % (match_rows([m]), evh)
    return body, bl
def real_tennis():
    T = DATA.get("tennis", [])
    def women(t): return t.get("g") == 2 or "WTA" in t.get("cat", "") or "نسائي" in t.get("cat", "")
    groups = [("men", "الرجال", [t for t in T if not t["dbl"] and not women(t)]), ("women", "السيدات", [t for t in T if not t["dbl"] and women(t)]), ("dbl", "الزوجي", [t for t in T if t["dbl"]])]
    order = {"live": 0, "soon": 1, "done": 2}
    def line(t):
        if t["st"] == "soon": sc = t["time"]
        else:
            sc = "  ".join(t["sets"]) or "-"
            if t["st"] == "live": sc += "<em>● مباشر</em>"
        pw = lambda n, w: ("<b>%s</b>" if t["win"] == w else "%s") % esc(n)
        return '<div class="tn"><div class="pl">%s<br>%s<br><small style="color:#66788f">%s%s</small></div><div class="sets">%s</div></div>' % (pw(t["h"], 1), pw(t["a"], 2), esc(t["tour"]), (" · " + esc(t["cat"])) if t["cat"] else "", sc)
    tabs = "".join('<button class="%s" data-p="%s">%s</button>' % ("on" if n == 0 else "", k, n_) for n, (k, n_, _) in enumerate(groups))
    panels = "".join('<div class="tpn" data-p="%s"%s>%s</div>' % (k, "" if n == 0 else " hidden", "".join(line(t) for t in sorted(l, key=lambda t: (order[t["st"]], t["time"]))) or '<div class="empty">لا توجد مباريات الآن.</div>') for n, (k, _, l) in enumerate(groups))
    crumb, bl = crumbs([("/", "الرئيسية"), (None, "تنس")])
    return crumb + '\n<div class="box"><h1>تنس</h1><p class="meta" style="padding:0 14px">مباريات اليوم المختارة</p><div class="tabs" id="tt">%s</div>%s</div>' % (tabs, panels), bl
def real_photos():
    P = json.loads(rd("data/photos.json"))
    cats = [("", "الكل"), ("stadium", "ملاعب"), ("match", "مباريات")]
    tabs = "".join('<button class="%s" data-c="%s">%s</button>' % ("on" if n == 0 else "", c, n_) for n, (c, n_) in enumerate(cats))
    items = "".join('<a href="%s" target="_blank" rel="noopener" data-cat="%s"><img src="/assets/photos/%s" alt="%s" loading="lazy" style="width:100%%;height:140px;object-fit:cover;display:block"><span>%s<br><small style="color:#66788f">الصورة: %s · %s · ويكيميديا كومنز</small></span></a>' % (
        esc(p["page"]), p["cat"], p["file"], esc(p["cap"]), esc(p["cap"]), esc(p["author"]), esc(p["lic"])) for p in P)
    crumb, bl = crumbs([("/", "الرئيسية"), (None, "صور")])
    return crumb + '\n<div class="box"><h1>معرض الصور</h1><div class="tabs" id="pt">%s</div><div class="ph3" id="pg">%s</div></div>' % (tabs, items), bl

def build_all():
    global CSS_V
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(os.path.join(SRC, "assets"), os.path.join(OUT, "assets"))
    css = rd("src/assets/style.css") + "\n" + rd("src/assets/extra.css")
    os.remove(os.path.join(OUT, "assets/extra.css"))
    with open(os.path.join(OUT, "assets/style.css"), "w", encoding="utf-8") as f: f.write(css)
    CSS_V = BUILD_ISO.replace("-", "")

    today_ms = [m for m in MATCHES if m["day"] == 0]
    # ---- home
    aside = real_aside() if REAL else fix(rd("src/partials/home-aside.html"))
    body = ('<h1 class="sr">كورة: مواعيد المباريات والقنوات الناقلة والتشكيلات والنتائج</h1><div class="cols">\n'
            + matches_section(today_ms, "أهم المباريات", "today") + "\n" + aside + "\n</div>")
    page("/", "Kora | كورة: مواعيد المباريات والنتائج" + ("" if REAL else " (نموذج تجريبي)"),
         "مواعيد المباريات والقنوات الناقلة والتشكيلات والبطاقات والتبديلات في أهم الدوريات. " + ("" if REAL else "موقع تجريبي ببيانات وهمية."), body, "home",
         ld=graph(WEBSITE, items_ld(today_ms)))

    # ---- match lists
    lists = {"matches": ("مباريات", MATCHES, None, "جدول المباريات مع الموعد والقناة الناقلة ودقيقة المباراة الحية."),
             "now": ("مباريات مباشرة الآن", [m for m in MATCHES if m["status"] == "live"], None, "المباريات الجارية الآن مع الدقيقة والبطاقات والتبديلات."),
             "today": ("مباريات اليوم", today_ms, "today", "مباريات اليوم بمواعيدها والقنوات الناقلة."),
             "tomorrow": ("مباريات الغد", [m for m in MATCHES if m["day"] == 1], "tomorrow", "مباريات الغد بمواعيدها والقنوات الناقلة."),
             "yesterday": ("نتائج مباريات أمس", [m for m in MATCHES if m["day"] == -1], "yesterday", "نتائج مباريات أمس.")}
    for k, (name, ms, day, desc) in lists.items():
        crumb, bl = crumbs([("/", "الرئيسية"), (None, name)])
        sec = matches_section(ms, '<span style="display:contents">%s</span>' % name, day, chips=(k != "now"), tag="h1")
        page("/%s/" % k, "%s | %s" % (name, SITE), desc + " (بيانات تجريبية)", crumb + '\n<div class="cols" style="grid-template-columns:1fr">' + sec + "</div>", k,
             ld=graph(WEBSITE, items_ld(ms), bl))
    for m in MATCHES: build_match(m)

    # ---- news + articles
    if REAL:
        build_real_news()
        arts = None
    else:
      arts = {}
      for n in range(1, 11):
          h = rd("src/pages/article-%d.html" % n)
          title = re.search(r"<h1>(.*?)</h1>", h).group(1)
          first = re.sub(r"<[^>]+>", "", re.search(r"<p>(.*?)</p>", h).group(1)).strip()
          arts[n] = (title, first)
          crumb, bl = crumbs([("/", "الرئيسية"), ("/news/", "أخبار"), (None, title)])
          na = {"@type": "NewsArticle", "headline": title, "inLanguage": "ar", "datePublished": BUILD_ISO, "mainEntityOfPage": abs_url(u_news(n)), "description": first}
          page(u_news(n), "%s | %s" % (title, SITE), first, fix(h), "news", ld=graph(na, bl), typ="article")
      page("/news/", "أخبار كرة القدم | " + SITE, "آخر أخبار كرة القدم.", fix(rd("src/pages/news.html")), "news",
           ld=graph(WEBSITE, {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": n, "url": abs_url(u_news(n)), "name": arts[n][0]} for n in arts]}))

    # ---- competitions + leagues
    cards = "".join('<a class="card" href="%s"><img src="%s" alt="" width="70" height="40" loading="lazy"><b>%s</b><small>موسم تجريبي</small></a>' % (u_league(i), league_logo(i), esc(g["ar"])) for i, g in enumerate(LEAGUES))
    tabs = "".join('<button class="%s" data-i="%d">%s</button>' % ("on" if i == 0 else "", i, esc(g["ar"])) for i, g in enumerate(LEAGUES))
    tables = "".join('<div class="tw"%s>%s</div>' % ("" if i == 0 else " hidden", table(i)) for i in range(len(LEAGUES)))
    rel = "".join('<a href="%s">صفحة %s</a>' % (u_league(i), esc(g["ar"])) for i, g in enumerate(LEAGUES))
    crumb, bl = crumbs([("/", "الرئيسية"), (None, "مسابقات")])
    body = (crumb + '\n<div class="box"><h1>المسابقات</h1><div class="lgcards">%s</div></div>\n<div class="box"><h2 class="t">جدول الترتيب (بيانات تجريبية)</h2><div class="tabs" id="lt">%s</div>%s<div class="rel">%s</div></div>' % (cards, tabs, tables, rel))
    page("/competitions/", "المسابقات | " + SITE, "الدوريات والبطولات وجداول الترتيب (بيانات تجريبية).", body, "competitions",
         ld=graph(WEBSITE, {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": g["ar"], "url": abs_url(u_league(i))} for i, g in enumerate(LEAGUES)]}, bl))
    for i, g in enumerate(LEAGUES):
        ms = [m for m in MATCHES if m["league"] == i]
        crumb, bl = crumbs([("/", "الرئيسية"), ("/competitions/", "مسابقات"), (None, g["ar"])])
        tl = g["teams"]
        grid = '<div class="box"><h2 class="t">فرق %s</h2><div class="grid">%s</div></div>' % (esc(g["ar"]), "".join('<a class="card" href="%s"><img src="%s" alt="" width="46" height="46" loading="lazy"><b>%s</b><small>%s</small></a>' % (u_team(TEAMS[c["a"]]), logo(TEAMS[c["a"]]), esc(c["a"]), esc(c["n"])) for c in tl)) if tl else ""
        st = '<div class="box"><h2 class="t">جدول الترتيب (بيانات تجريبية)</h2><div class="tw">%s</div></div>' % table(i) if (g.get("rows") if REAL else g.get("standings")) else ""
        mt = ('<div class="box">' + matches_section(ms, "مباريات " + esc(g["ar"]), controls=False) + "</div>") if ms else ""
        body = (crumb + '\n<div class="box"><div class="thead"><img src="%s" alt="" width="64" height="64"><div><h1>%s | %s</h1><small>موسم تجريبي · بيانات وهمية</small></div></div></div>\n%s\n%s\n%s'
                % (league_logo(i), esc(g["ar"]), esc(g["en"]), st, mt, grid))
        sp = {"@type": "SportsOrganization", "name": g["ar"], "alternateName": g["en"], "sport": "Association football", "url": abs_url(u_league(i))}
        page(u_league(i), "%s (%s): الترتيب والمباريات والفرق | Kora" % (g["ar"], g["en"]), "جدول ترتيب %s ومبارياته وفرقه (بيانات تجريبية)." % g["ar"], body, "competitions", ld=graph(sp, bl))

    # ---- teams
    groups = "".join('<div class="tg" data-g="%d"><div class="lgh"><a href="%s">%s</a><small>%d فريق</small></div><div class="grid">%s</div></div>' % (
        gi, u_league(gi), esc(g["ar"]), len(g["teams"]),
        "".join('<a class="card" href="%s" data-k="%s"><img src="%s" alt="" width="46" height="46" loading="lazy"><b>%s</b><small>%s</small></a>' % (
            u_team(TEAMS[c["a"]]), esc(norm("%s %s %s %s %s" % (c["a"], c["n"], g["ar"], g["en"], c["b"]))), logo(TEAMS[c["a"]]), esc(c["a"]), esc(g["ar"])) for c in g["teams"]))
        for gi, g in enumerate(LEAGUES) if g["teams"])
    crumbT, blT = crumbs([("/", "الرئيسية"), (None, "فرق")])
    th = rd("src/pages/teams.html").replace("<!--TEAMS-->", groups)
    th = re.sub(r'<div class="crumb">.*?</div>', crumbT, th, 1)
    page("/teams/", "الأندية والفرق | " + SITE, "دليل فرق الدوريات الكبرى (بيانات تجريبية).", fix(th), "teams",
         ld=graph(WEBSITE, blT, {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "item": team_ld(a)} for i, a in enumerate(TEAMS)]}))
    for a, t in TEAMS.items():
        g = LEAGUES[t["league"]]; ms = teams_of(a)
        crumb, bl = crumbs([("/", "الرئيسية"), ("/teams/", "فرق"), (u_league(t["league"]), g["ar"]), (None, a)])
        mt = ('<div class="box">' + matches_section(ms, "مباريات " + esc(a), controls=False) + "</div>") if ms else '<div class="box"><h2 class="t">مباريات %s</h2><div class="empty">لا توجد مباريات في الجدول حالياً.</div></div>' % esc(a)
        info_box = ""
        if REAL:
            rw = next((r for r in (g.get("rows") or []) if r["t"] == a), None)
            vn = next((x.get("venue") for x in MATCHES if x["home"] == a and x.get("venue")), "")
            if rw:
                info_box = ('<div class="box"><h2 class="t">معلومات الفريق</h2><div class="tinfo"><div><b>%d</b><small>المركز</small></div><div><b>%d</b><small>النقاط</small></div><div><b>%d</b><small>مباريات</small></div>'
                            '<div><b>%d</b><small>فوز</small></div><div><b>%d</b><small>تعادل</small></div><div><b>%d</b><small>خسارة</small></div><div><b>%d:%d</b><small>الأهداف</small></div></div>'
                            '<p class="meta" style="padding:0 14px 12px">%s%s</p></div>\n') % (rw["pos"], rw["pts"], rw["p"], rw["w"], rw["d"], rw["l"], rw["gf"], rw["ga"], esc(g["ar"]), (" · الملعب: " + esc(vn)) if vn else "")
        hist_box = ""
        if REAL:
            H = DATA.get("history", {}).get(a)
            def tl(n): return '<a href="%s">%s</a>' % (u_team(TEAMS[n]), esc(n)) if n in TEAMS else "<span>%s</span>" % esc(n)
            def hrow(x, done):
                mid = ('<b class="hs">%d - %d</b>' % (x["hs"], x["as"])) if done else '<b class="hs vs">ضد</b>'
                res = "<i></i>"
                if done:
                    mine, opp = (x["hs"], x["as"]) if x["h"] == a else (x["as"], x["hs"])
                    res = '<i class="r %s">%s</i>' % ("w" if mine > opp else ("l" if mine < opp else "d"), "ف" if mine > opp else ("خ" if mine < opp else "ت"))
                return '<div class="hr">%s<span class="d">%s</span><span class="t home">%s</span>%s<span class="t away">%s</span><span class="c">%s</span></div>' % (res, x["d"][5:].replace("-", "/"), tl(x["h"]), mid, tl(x["a"]), esc(x["c"]))
            if H and H.get("r"): hist_box += '<div class="box"><h2 class="t">آخر النتائج</h2><div class="hist">%s</div></div>\n' % "".join(hrow(x, True) for x in H["r"])
            if H and H.get("f"): hist_box += '<div class="box"><h2 class="t">المباريات القادمة</h2><div class="hist">%s</div></div>\n' % "".join(hrow(x, False) for x in H["f"])
        others = "".join('<a href="%s">%s</a>' % (u_team(TEAMS[c["a"]]), esc(c["a"])) for c in g["teams"] if c["a"] != a)
        body = (crumb + '\n<div class="box"><div class="thead"><img src="%s" alt="" width="64" height="64"><div><h1>%s | %s</h1><small><a href="%s">%s</a> </small></div></div></div>\n%s%s%s\n<div class="box"><h2 class="t">فرق أخرى في %s</h2><div class="rel">%s</div></div>'
                % (logo(t), esc(a), esc(t["n"]), u_league(t["league"]), esc(g["ar"]), info_box, hist_box, mt, esc(g["ar"]), others))
        page(u_team(t), "%s (%s): المباريات والترتيب | Kora" % (a, t["n"]), "صفحة فريق %s في %s: المباريات والنتائج (بيانات تجريبية)." % (a, g["ar"]), body, "teams",
             ld=graph({"@type": "SportsTeam", "name": a, "alternateName": t["n"], "sport": "Association football", "url": abs_url(u_team(t)), "memberOf": {"@type": "SportsOrganization", "name": g["ar"], "url": abs_url(u_league(t["league"]))}}, bl))

    # ---- favorites
    favs = "".join('<div class="tg" data-g="%d"><div class="lgh">%s<small>%d فريق</small></div>%s</div>' % (gi, esc(g["ar"]), len(g["teams"]),
        "".join('<div class="fav" data-k="%s"><img src="%s" alt="" width="46" height="46" loading="lazy"><span><a href="%s">%s</a> <small style="color:#66788f;font-weight:400">%s</small></span><button data-t="%s" aria-label="مفضلة">★</button></div>' % (
            esc(norm("%s %s %s %s %s" % (c["a"], c["n"], g["ar"], g["en"], c["b"]))), logo(TEAMS[c["a"]]), u_team(TEAMS[c["a"]]), esc(c["a"]), esc(c["n"]), esc(c["a"])) for c in g["teams"]))
        for gi, g in enumerate(LEAGUES) if g["teams"])
    fh = fix(rd("src/pages/favorites.html").replace("<!--FAVS-->", favs))
    page("/favorites/", "فرقي المفضلة | " + SITE, "اختر فرقك المفضلة (تُحفظ على جهازك فقط).", fh, "favorites", ld=graph(WEBSITE))

    # ---- app download page
    apk_kb = os.path.getsize(os.path.join(ROOT, "src", "app", "Kora.apk")) // 1024
    app_body = (
        '<div class="crumb"><a href="/">الرئيسية</a> › حمل التطبيق</div>\n'
        '<div class="box"><h1>حمل تطبيق Kora كورة للأندرويد</h1>\n<div class="appdl">\n'
        '<p>نتائج ومواعيد وقنوات مباريات اليوم في تطبيق خفيف على هاتفك، بنفس بيانات الموقع وتحديثها المستمر.</p>\n'
        '<p><a class="appbtn" href="/app/Kora.apk" download>تحميل التطبيق (APK)</a><small>الإصدار 1.0 · أندرويد 5.0 فما فوق · %d كيلوبايت · مجاني</small></p>\n'
        '<h2>طريقة التثبيت</h2>\n<ol><li>اضغط على زر التحميل وانتظر نزول الملف.</li>'
        '<li>افتح الملف من إشعارات التحميل أو من تطبيق الملفات.</li>'
        '<li>إذا طلب منك الهاتف السماح بالتثبيت من هذا المصدر، فعّل الخيار ثم ارجع واضغط تثبيت.</li>'
        '<li>افتح Kora من الشاشة الرئيسية.</li></ol>\n'
        '<h2>أو بدون تحميل ملف</h2>\n'
        '<p><b>أندرويد (Chrome):</b> افتح الموقع، ثم قائمة النقاط الثلاث، ثم «تثبيت التطبيق» أو «إضافة إلى الشاشة الرئيسية».</p>\n'
        '<p><b>آيفون (Safari):</b> افتح الموقع، اضغط زر المشاركة، ثم «إضافة إلى الشاشة الرئيسية».</p>\n'
        '</div></div>' % apk_kb)
    page("/app/", "حمل تطبيق Kora كورة للأندرويد | " + SITE, "حمل تطبيق Kora للأندرويد: نتائج ومواعيد وقنوات مباريات اليوم، مجاني. طريقة التثبيت وبديل التثبيت من المتصفح.", app_body, None,
         ld=graph(WEBSITE, {"@type": "SoftwareApplication", "name": "Kora كورة", "operatingSystem": "Android", "applicationCategory": "SportsApplication",
                            "inLanguage": "ar", "downloadUrl": abs_url("/app/Kora.apk"), "softwareVersion": "1.0", "fileSize": "%dKB" % apk_kb,
                            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "MAD"}}))

    priv_body = (
        '<div class="crumb"><a href="/">الرئيسية</a> › سياسة الخصوصية</div>\n'
        '<div class="box"><h1>سياسة الخصوصية</h1>\n<div class="appdl">\n'
        '<p>موقع وتطبيق Kora كورة يعرضان نتائج ومواعيد مباريات كرة القدم وقنوات البث. الخدمة مجانية ولا تحتاج إلى أي حساب أو تسجيل.</p>\n'
        '<h2>البيانات التي نجمعها</h2>\n'
        '<p>لا نجمع أي بيانات شخصية: لا حسابات، لا أسماء، لا بريد إلكتروني، لا موقع جغرافي. التطبيق هو متصفح مدمج للموقع ولا يرسل أي بيانات عنك.</p>\n'
        '<h2>إحصائيات الزيارة</h2>\n'
        '<p>نستخدم GoatCounter لإحصاء الزيارات بشكل مجهول (عدد الصفحات المعروضة ونوع الجهاز تقريبا)، بدون كوكيز تتبع وبدون تحديد هوية الزوار.</p>\n'
        '<h2>مصادر المحتوى</h2>\n'
        '<p>بيانات المباريات من مصادر عامة وتُحدَّث تلقائيا كل بضع دقائق. أسماء الأندية والبطولات والقنوات ملك لأصحابها وتُعرض لغرض المعلومة فقط.</p>\n'
        '<h2>تواصل معنا</h2>\n'
        '<p>لأي سؤال عن الخصوصية راسلنا عبر صفحة الموقع الرئيسية.</p>\n'
        '</div></div>')
    page("/privacy/", "سياسة الخصوصية | " + SITE, "سياسة خصوصية Kora كورة: لا نجمع بيانات شخصية، إحصائيات مجهولة فقط.", priv_body, None, ld=graph(WEBSITE, crumbs([("/", "الرئيسية"), (None, "سياسة الخصوصية")])[1]))

    # ---- other sections
    meta = {"players": ("لاعبون", "هدافو وأفضل لاعبي الدوريات الكبرى هذا الموسم."), "live": ("أحداث المباراة الحية", "أحداث المباراة الحية: الدقيقة والبطاقات والتبديلات."),
            "tennis": ("تنس", "نتائج وجداول التنس: رجال وسيدات وزوجي."), "photos": ("صور", "صور ملاعب ومباريات من ويكيميديا كومنز بتراخيص حرة مع ذكر المصدر والرخصة.")}
    for k, (name, desc) in meta.items():
        if REAL:
            body, bl = {"players": real_players, "live": real_live, "tennis": real_tennis, "photos": real_photos}[k]()
            page("/%s/" % k, "%s | %s" % (name, SITE), desc, body, k, ld=graph(WEBSITE, bl)); continue
        h = rd("src/pages/%s.html" % k)
        if k == "live":
            nm = re.search(r'<div class="lscore"><div>(?:<img[^>]*>)([^<]*)</div>', h)
            lm = next((m for m in MATCHES if nm and m["home"] == nm.group(1).strip() and m["status"] == "live"), None)
            if lm: h = h.replace('<div class="tabs">', '<a href="%s" style="display:block;padding:10px 14px;font-size:13px;color:#1d6fd1">صفحة المباراة الكاملة: التشكيلة والتفاصيل ›</a><div class="tabs">' % lm["url"], 1)
        page("/%s/" % k, "%s | %s" % (name, SITE), desc, fix(h), k, ld=graph(WEBSITE, crumbs([("/", "الرئيسية"), (None, name)])[1]))

    # ---- 404 (never indexed)
    nf = '<div class="box nf"><h1>الصفحة غير موجودة</h1><p>الرابط غير صحيح أو أن الصفحة لم تعد متاحة.</p><p><a href="/">العودة إلى الرئيسية</a> · <a href="/matches/">المباريات</a> · <a href="/news/">الأخبار</a></p></div>'
    page("/404-tmp/", "الصفحة غير موجودة | " + SITE, "الصفحة غير موجودة.", nf, None, index=False)
    os.replace(os.path.join(OUT, "404-tmp/index.html"), os.path.join(OUT, "404.html")); os.rmdir(os.path.join(OUT, "404-tmp"))
    PAGES.pop()

    # ---- real team logos downloaded by real_data.py (365scores image CDN)
    for fn in REMOTE_LOGOS:
        src = os.path.join(ROOT, ".cache/logos", fn)
        if os.path.exists(src): shutil.copy(src, os.path.join(OUT, "assets/logos", fn))
    # ---- logos for teams without one
    for fn, b in ph_written.items():
        with open(os.path.join(OUT, "assets/logos", fn), "w", encoding="utf-8") as f: f.write(badge_svg(b))

    # ---- sitemap, robots, headers
    urls = [p for p, ix in PAGES if ix]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        "  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (abs_url(u), BUILD_ISO) for u in urls) + "</urlset>\n"
    with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8") as f: f.write(sm)
    robots = "User-agent: *\nDisallow: /\n" if NOINDEX else "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE_URL
    with open(os.path.join(OUT, "robots.txt"), "w", encoding="utf-8") as f: f.write(robots)
    INDEXNOW_KEY = "322611d2c6dbd709a989f1038e955845"
    with open(os.path.join(OUT, INDEXNOW_KEY + ".txt"), "w", encoding="utf-8") as f: f.write(INDEXNOW_KEY)
    with open(os.path.join(OUT, "google1ce934097ce9ef99.html"), "w", encoding="utf-8") as f: f.write("google-site-verification: google1ce934097ce9ef99.html")
    # ---- Android app download (not linked from the site)
    os.makedirs(os.path.join(OUT, "app"), exist_ok=True)
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "app", "Kora.apk"), os.path.join(OUT, "app", "Kora.apk"))
    # ---- PWA: manifest, service worker, offline page
    with open(os.path.join(OUT, "manifest.webmanifest"), "w", encoding="utf-8") as f:
        json.dump({"name": "Kora كورة", "short_name": "Kora", "description": "نتائج ومواعيد وقنوات مباريات اليوم", "lang": "ar", "dir": "rtl",
                   "start_url": "/?utm_source=app", "scope": "/", "id": "/", "display": "standalone", "orientation": "portrait",
                   "background_color": "#0b1f3a", "theme_color": "#0b1f3a",
                   "icons": [{"src": "/assets/img/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                             {"src": "/assets/img/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                             {"src": "/assets/img/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]},
                  f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "offline.html"), "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                '<meta name="robots" content="noindex"><meta name="theme-color" content="#0b1f3a"><title>Kora كورة</title>'
                '<style>body{margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#0b1f3a;color:#fff;font-family:system-ui,sans-serif;text-align:center;padding:24px}'
                'h1{color:#ff8a00;font-size:42px;margin:0 0 12px}p{font-size:18px;color:#cfe0f5;margin:0 0 24px}button{background:#ff8a00;color:#0b1f3a;border:0;border-radius:28px;padding:14px 34px;font-size:18px;font-weight:700}</style></head>'
                '<body><h1>Kora كورة</h1><p>ما كاينش اتصال بالإنترنت. تأكد من الاتصال وعاود.</p><button onclick="location.reload()">إعادة المحاولة</button></body></html>')
    with open(os.path.join(OUT, "sw.js"), "w", encoding="utf-8") as f:
        f.write("""// Kora service worker: network first for pages (scores stay live), cache for static assets, offline fallback.
const V = 'kora-%s';
const STATIC = ['/offline.html', '/assets/style.css', '/assets/app.js', '/assets/img/icon-192.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(STATIC)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin) return;
  if (r.mode === 'navigate') {
    e.respondWith(fetch(r).catch(() => caches.match(r).then(m => m || caches.match('/offline.html'))));
    return;
  }
  if (u.pathname.startsWith('/assets/')) {
    e.respondWith(caches.open(V).then(c => c.match(r).then(m => {
      const f = fetch(r).then(n => { if (n.ok) c.put(r, n.clone()); return n; }).catch(() => m);
      return m || f;
    })));
  }
});
""" % BUILD_ISO.replace("-", "").replace(":", "")[:12])
    hdr = "/*\n  X-Robots-Tag: noindex, nofollow\n" if NOINDEX else ""
    hdr += "/assets/*\n  Cache-Control: public, max-age=604800\n"
    with open(os.path.join(OUT, "_headers"), "w", encoding="utf-8") as f: f.write(hdr)
    print("BASE_URL = %s | NOINDEX = %s | pages = %d | sitemap urls = %d" % (BASE_URL, NOINDEX, len(PAGES), len(urls)))
    if NOINDEX: print("NOTE: site is set to noindex (meta robots + robots.txt + _headers). Set NOINDEX = False only with real data.")

if __name__ == "__main__":
    build_all()

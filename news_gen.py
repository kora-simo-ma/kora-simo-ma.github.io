"""Original Arabic news items generated from match data (results, scorers, cards, standings).
Facts only, our own wording. No third-party article text, no third-party images."""
DAYW = {-3: "قبل ثلاثة أيام", -2: "قبل يومين", -1: "أمس", 0: "اليوم", 1: "غدا"}
def when(d): return DAYW.get(d, "بعد %d أيام" % d if d > 1 else "قبل %d أيام" % -d)
def pts(n): return "نقطة واحدة" if n == 1 else ("نقطتان" if n == 2 else ("%d نقاط" % n if 3 <= n <= 10 else "%d نقطة" % n))
def mts(n): return "مباراة واحدة" if n == 1 else ("مباراتين" if n == 2 else ("%d مباريات" % n if 3 <= n <= 10 else "%d مباراة" % n))

def build_stories(MATCHES, LEAGUES, u_match, u_league):
    pos = {}      # (league idx, team) -> row
    for li, g in enumerate(LEAGUES):
        for r in g.get("rows") or []: pos[(li, r["t"])] = r
    S = []
    # --- results
    done = [m for m in MATCHES if m["status"] == "done" and len(m.get("score", [])) == 2]
    done.sort(key=lambda m: (m["day"], m["time"]), reverse=True)
    for m in done[:30]:
        a, b = int(m["score"][0]), int(m["score"][1]); H, A = m["home"], m["away"]; lg = LEAGUES[m["league"]]["ar"]
        if a == b == 0: title = "تعادل سلبي بين %s و%s في %s" % (H, A, lg)
        elif a == b: title = "%s و%s يتعادلان %d-%d في %s" % (H, A, a, b, lg)
        else:
            W, L, hi, lo = (H, A, a, b) if a > b else (A, H, b, a)
            if hi - lo >= 3: title = "%s يكتسح %s بنتيجة %d-%d في %s" % (W, L, hi, lo, lg)
            else: title = "%s يفوز على %s %d-%d في %s" % (W, L, hi, lo, lg)
        P = ["انتهت مباراة %s و%s ضمن %s بنتيجة %d-%d (%s)." % (H, A, lg, a, b, when(m["day"]))]
        ev = m.get("ev") or []
        gl = [e for e in ev if e["k"] == "g"]
        if gl and len(gl) == a + b:
            P.append("سجّل الأهداف: " + "، ".join("%s (%d') لصالح %s" % (e["p"], e["m"], e["t"]) for e in gl) + ".")
        y = sum(1 for e in ev if e["k"] == "y"); r = sum(1 for e in ev if e["k"] == "r")
        if ev:
            s = "شهدت المباراة %s" % ("بطاقة صفراء واحدة" if y == 1 else "%d بطاقات صفراء" % y if y else "دون بطاقات صفراء")
            if r: s += " و%s" % ("بطاقة حمراء" if r == 1 else "%d بطاقات حمراء" % r)
            P.append(s + ".")
        pa, pb = pos.get((m["league"], H)), pos.get((m["league"], A))
        if pa and pb: P.append("وفي الترتيب الحالي يحتل %s المركز %d برصيد %s، و%s المركز %d برصيد %s." % (H, pa["pos"], pts(pa["pts"]), A, pb["pos"], pts(pb["pts"])))
        S.append(dict(key="r%s" % m["src"], tag="نتائج", title=title, P=P, meta="%s · %s" % (when(m["day"]), m["time"]), links=[(u_match(m), "تفاصيل المباراة والتشكيلة"), (u_league(m["league"]), "ترتيب " + lg)], order=(m["day"], m["time"])))
    # --- upcoming (today, tomorrow)
    for m in sorted([m for m in MATCHES if m["status"] == "soon" and m["day"] in (0, 1)], key=lambda m: (m["day"], m["time"]))[:14]:
        H, A = m["home"], m["away"]; lg = LEAGUES[m["league"]]["ar"]
        title = "%s يستضيف %s %s في %s" % (H, A, when(m["day"]), lg)
        P = ["تنطلق المباراة الساعة %s بتوقيت المغرب، ضمن %s." % (m["time"], lg)]
        pa, pb = pos.get((m["league"], H)), pos.get((m["league"], A))
        if pa and pb: P.append("يدخل %s اللقاء وهو في المركز %d برصيد %s، بينما يحتل %s المركز %d برصيد %s." % (H, pa["pos"], pts(pa["pts"]), A, pb["pos"], pts(pb["pts"])))
        k = m.get("channel_kind")
        if k == "listed": P.append("القناة الناقلة في المغرب: %s." % m["channel"])
        elif k == "usual": P.append("القناة المعتادة لهذه المسابقة: %s (غير مؤكدة بعد)." % m["channel"])
        S.append(dict(key="p%s" % m["src"], tag="مباريات", title=title, P=P, meta="%s · %s" % (when(m["day"]), m["time"]), links=[(u_match(m), "صفحة المباراة")], order=(m["day"] - 5, m["time"])))
    # --- league leaders
    for li, g in enumerate(LEAGUES):
        rows = g.get("rows") or []
        if len(rows) < 2: continue
        r1, r2 = rows[0], rows[1]; gap = r1["pts"] - r2["pts"]
        title = "%s يتصدر %s برصيد %s" % (r1["t"], g["ar"], pts(r1["pts"]))
        P = ["يتصدر %s ترتيب %s بعد %s: %d انتصارا و%d تعادلات و%d هزائم." % (r1["t"], g["ar"], mts(r1["p"]), r1["w"], r1["d"], r1["l"]),
             ("ويتقدم بفارق %s عن %s صاحب المركز الثاني." % (pts(gap), r2["t"])) if gap else ("ويتساوى في النقاط مع %s صاحب المركز الثاني." % r2["t"])]
        S.append(dict(key="t%d" % li, tag="الترتيب", title=title, P=P, meta="الترتيب الحالي", links=[(u_league(li), "جدول الترتيب الكامل")], order=(-9, "%02d" % li)))
    return S

#!/usr/bin/env python3
"""Kora real-data fetcher. Writes data/kora_real.json (same shape as kora.json + real events/line-ups/channels).
Sources: 365scores keyless web API (unofficial, results/fixtures/tables/events/line-ups) and
BSD API (https://sports.bzzoiro.com, free key; TV channels for Morocco). The BSD key is read ONLY from the
environment variable BSD_TOKEN at build time. It is never written to any file in the site or in data/.
Usage:  BSD_TOKEN=... python3 real_data.py     (BSD is skipped if BSD_TOKEN is not set)
"""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.abspath(__file__))
TZ = timezone(timedelta(0))  # Morocco is on GMT (UTC+0) all year since 2026-09-20
W365 = "https://webws.365scores.com/web"
P = {"appTypeId": 5, "timezoneName": "Africa/Casablanca", "userCountryId": 21}
UA = {"User-Agent": "Mozilla/5.0 (Kora build)"}
AR, EN = 27, 1
# (365scores id, English name, BSD league id or None, usual Moroccan channel when no listing)
LEAGUES = [
    (7, "Premier League", 1, "beIN SPORTS"), (11, "La Liga", 3, "beIN SPORTS"), (17, "Serie A", 4, "beIN SPORTS"),
    (25, "Bundesliga", 5, "beIN SPORTS"), (35, "Ligue 1", 6, "beIN SPORTS"), (557, "Botola Pro", 53, "الرياضية (Arryadia)"),
    (572, "Champions League", 7, "beIN SPORTS"), (649, "Saudi Pro League", 17, None), (549, "UAE Pro League", None, None),
]
NOSLASH = {"stats"}
DAYS_BACK, DAYS_FWD = 3, 7
CACHE = os.path.join(ROOT, ".cache")
ACCESSED = []
def cached(key, ttl, fetch):
    """Disk cache: scores/live ~4.5 min, tables/line-ups/channels ~55 min, history ~6 h. Tracks accessed files so the footer stamp can use the freshest real fetch time."""
    import hashlib
    os.makedirs(CACHE, exist_ok=True)
    fp = os.path.join(CACHE, hashlib.sha1(key.encode()).hexdigest())
    if ttl and os.path.exists(fp) and time.time() - os.path.getmtime(fp) < ttl:
        ACCESSED.append(fp)
        return json.load(open(fp, encoding="utf-8"))
    data = fetch()
    json.dump(data, open(fp, "w", encoding="utf-8"))
    ACCESSED.append(fp)
    return data
def get(path, lang, ttl=270, **kw):
    q = urllib.parse.urlencode({**P, "langId": lang, **kw})
    return cached("%s?%s" % (path, q), ttl, lambda: _get(path, q))
def _get(path, q):
    for i in range(3):
        try:
            sep = "?" if path in NOSLASH else "/?"
            with urllib.request.urlopen(urllib.request.Request("%s/%s%s%s" % (W365, path, sep, q), headers=UA), timeout=30) as f:
                return json.load(f)
        except Exception as e:
            err = e; time.sleep(1.5)
    raise err
def fetch_logo(i):
    """Team logo from 365scores' image CDN, downloaded at build time (identification use). Returns True when a real logo exists."""
    d = os.path.join(CACHE, "logos"); os.makedirs(d, exist_ok=True)
    fp, none = os.path.join(d, "t%d.png" % i), os.path.join(d, "t%d.none" % i)
    if os.path.exists(fp): return True
    if os.path.exists(none) and time.time() - os.path.getmtime(none) < 7 * 86400: return False
    try:
        u = "https://imagecache.365scores.com/image/upload/f_png,w_96,h_96,c_limit,q_auto:good/Competitors/%d" % i
        data = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read()
        if len(data) > 200 and data[:4] == b"\x89PNG":
            open(fp, "wb").write(data); time.sleep(0.05); return True
    except Exception: pass
    open(none, "w").close(); return False
def norm(s): return re.sub(r"[^a-z0-9 ]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()
def badge(en, sym):
    if sym and 1 < len(sym) <= 3: return sym.upper()
    w = [x for x in re.split(r"\W+", en) if x]
    return ("".join(x[0] for x in w[:3]) or en[:3]).upper()

def main():
    old = json.load(open(os.path.join(ROOT, "data/kora.json"), encoding="utf-8"))
    old_logo = {norm(t["n"]): t["i"] for g in old["leagues"] for t in g["teams"] if t["i"] is not None}
    old_league_logo = {g["en"]: g["logo"] for g in old["leagues"]}
    today = datetime.now(TZ).date()
    names = {}            # competitor id -> {ar,en,sym}
    leagues, matches, listing = [], [], {}
    tok = os.environ.get("BSD_TOKEN")
    def note(c, lang):
        d = names.setdefault(c["id"], {})
        d["ar" if lang == AR else "en"] = c["name"]
        if lang == EN: d["sym"] = c.get("symbolicName")
    wanted = []           # (league idx, game dict en, game dict ar)
    for li, (cid, en, bsd, usual) in enumerate(LEAGUES):
        rows = {}
        for lang in (EN, AR):
            st = get("standings", lang, ttl=3300, competitions=cid)
            for s in st.get("standings", [])[:1]:
                for r in s["rows"]:
                    note(r["competitor"], lang)
                    if lang == EN: rows[r["competitor"]["id"]] = r
        order = [r["competitor"]["id"] for r in sorted(rows.values(), key=lambda r: r["position"])]
        games = {}
        for lang in (EN, AR):
            for kind in ("results", "fixtures"):
                try: gs = get("games/" + kind, lang, competitions=cid, games=30).get("games", [])
                except Exception: gs = []
                for g in gs:
                    games.setdefault(g["id"], {})[lang] = g
                    note(g["homeCompetitor"], lang); note(g["awayCompetitor"], lang)
        sel = []
        for gid, d in games.items():
            g = d.get(EN) or d.get(AR)
            k = datetime.fromisoformat(g["startTime"]).astimezone(TZ)
            if -DAYS_BACK <= (k.date() - today).days <= DAYS_FWD: sel.append((gid, k, d))
        leagues.append({"cid": cid, "en": en, "bsd": bsd, "usual": usual, "order": order, "rows": rows, "sel": sel})
        print(en, "teams", len(order), "matches in window", len(sel), file=sys.stderr)
    def nm(i): d = names.get(i, {}); return d.get("ar") or d.get("en") or str(i), d.get("en") or d.get("ar") or str(i)
    # ---- BSD channels
    def listings(bsd, lo, hi):
        if not (tok and bsd): return []
        u = "https://sports.bzzoiro.com/api/v2/broadcasts/?league_id=%d&country_code=MA&date_from=%s&date_to=%s&limit=200" % (bsd, lo, hi)
        try:
            return cached("bsd:" + u, 3300, lambda: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": "Token " + tok, **UA}), timeout=30)).get("results", []))
        except Exception as e:
            print("BSD error", e, file=sys.stderr); return []
    def same(a, b):
        a, b = norm(a), norm(b)
        if not a or not b: return False
        if a in b or b in a: return True
        ta = {t for t in a.split() if len(t) > 3}; tb = {t for t in b.split() if len(t) > 3}
        return bool(ta & tb)
    out_leagues, out_matches, mid = [], [], 0
    teamset = {}   # id -> league index (domestic)
    for li, L in enumerate(leagues):
        if L["en"] != "Champions League":
            for i in L["order"]: teamset.setdefault(i, li)
    for li, L in enumerate(leagues):
        lst = listings(L["bsd"], (today - timedelta(days=DAYS_BACK + 1)).isoformat(), (today + timedelta(days=DAYS_FWD + 1)).isoformat())
        for gid, k, d in sorted(L["sel"], key=lambda x: x[1]):
            ge, ga = d.get(EN) or d.get(AR), d.get(AR) or d.get(EN)
            hid, aid = ge["homeCompetitor"]["id"], ge["awayCompetitor"]["id"]
            sg = ge.get("statusGroup")
            status = "done" if sg == 4 else ("live" if sg == 3 else "soon")
            hs, as_ = ge["homeCompetitor"].get("score"), ge["awayCompetitor"].get("score")
            score = [str(int(hs)), str(int(as_))] if status != "soon" and hs is not None and hs >= 0 else []
            if status == "done" and not score: print("skip (no score):", ge.get("statusText"), nm(hid)[1], nm(aid)[1], file=sys.stderr); continue
            minute = int(ge.get("gameTime") or 0) if status == "live" else (90 if status == "done" else 0)
            ch = [x["channel_name"] for x in lst if same(x["home_team"], nm(hid)[1]) and same(x["away_team"], nm(aid)[1])]
            ch = list(dict.fromkeys(ch))[:4]
            # Streaming-only app names (TOD, Shahid, ...) confuse viewers who want the TV channel;
            # when a league has a known Moroccan TV channel, prefer it over streaming apps.
            STREAMING = ("tod", "shahid", "starzplay", "bein sports connect", "bein connect")
            def is_stream(c): return any(s in c.lower() for s in STREAMING)
            tv = [c for c in ch if not is_stream(c)]
            if tv: chan, kind = " / ".join(tv), "listed"
            elif ch and L["usual"]: chan, kind = L["usual"], "usual"
            elif ch: chan, kind = " / ".join(ch), "listed"
            elif L["usual"]: chan, kind = L["usual"], "usual"
            else: chan, kind = "غير متوفرة", "none"
            m = {"id": 1000 + len(out_matches), "src": gid, "league": li, "home": nm(hid)[0], "away": nm(aid)[0], "hl": None, "al": None,
                 "status": status, "day": (k.date() - today).days, "time": k.strftime("%H:%M"), "minute": minute, "score": score,
                 "channel": chan, "channel_kind": kind}
            if status != "soon":
                try:
                    det = get("game", AR, ttl=(3300 if status == "done" else 270), gameId=gid)["game"]
                    mem = {x.get("id"): x.get("name") for x in det.get("members", [])}
                    cname = {det["homeCompetitor"].get("id"): nm(hid)[0], det["awayCompetitor"].get("id"): nm(aid)[0]}
                    ev = []
                    for e in det.get("events", []):
                        t = e.get("eventType", {}); n = t.get("name")
                        kk = {1: "g", 2: "y", 1000: "s"}.get(t.get("id")) or ("r" if ("حمراء" in (n or "") or "Red" in (n or "")) else None)
                        if not kk: continue
                        ex = (e.get("extraPlayers") or [None])[0]
                        ev.append({"m": int(e.get("gameTime") or 0), "k": kk, "t": cname.get(e.get("competitorId"), ""),
                                   "p": mem.get(e.get("playerId"), ""), "o": mem.get(ex, "") if kk == "s" else ""})
                    m["ev"] = ev
                except Exception as e:
                    print("detail fail", gid, e, file=sys.stderr)
            if status != "done" or "ev" not in m: pass
            # line-ups (available once published, also before kickoff)
            if ge.get("hasLineups") or status != "soon":
                try:
                    det = det if status != "soon" else get("game", AR, ttl=270, gameId=gid)["game"]
                    mem = {x.get("id"): x.get("name") for x in det.get("members", [])}
                    lu = {}
                    for side, key in (("homeCompetitor", "home"), ("awayCompetitor", "away")):
                        l = det[side].get("lineups") or {}
                        mm = l.get("members", [])
                        lu[key] = {"formation": l.get("formation"), "start": [mem.get(x.get("id")) or x.get("name") for x in mm if x.get("status") == 1],
                                   "bench": [mem.get(x.get("id")) or x.get("name") for x in mm if x.get("status") == 2], "confirmed": status != "soon" or l.get("status") in ("Confirmed", "مؤكد")}
                    if lu["home"]["start"]: m["lu"] = lu
                    m["venue"] = (det.get("venue") or {}).get("name")
                    m["ref"] = ((det.get("officials") or [{}])[0] or {}).get("name")
                except Exception as e:
                    print("lineup fail", gid, e, file=sys.stderr)
            out_matches.append(m)
    # ---- leagues (standings + team lists)
    other = []
    allm = {}
    def team_entry(i):
        a, e = nm(i); return {"a": a, "n": e, "b": badge(e, names.get(i, {}).get("sym")), "i": old_logo.get(norm(e)), "c": i if fetch_logo(i) else None}
    seen = set()
    for li, L in enumerate(leagues):
        teams = [] if L["en"] == "Champions League" else [team_entry(i) for i in L["order"]]
        seen.update(t["a"] for t in teams)
        rows = [{"pos": L["rows"][i]["position"], "t": nm(i)[0], "p": L["rows"][i]["gamePlayed"], "w": L["rows"][i]["gamesWon"], "d": L["rows"][i]["gamesEven"],
                 "l": L["rows"][i]["gamesLost"], "gf": int(L["rows"][i]["for"]), "ga": int(L["rows"][i]["against"]), "pts": int(L["rows"][i]["points"])} for i in L["order"]]
        out_leagues.append({"ar": nm_league(L["en"]), "en": L["en"], "logo": old_league_logo.get(L["en"], 0), "teams": teams, "rows": rows, "standings": ""})
    # teams that appear only in the Champions League or in matches go to an "other clubs" group
    extra = []
    for li, L in enumerate(leagues):
        ids = list(L["order"]) if L["en"] == "Champions League" else []
        for m in [x for x in out_matches if x["league"] == li]:
            pass
    for L in leagues:
        for gid, k, d in L["sel"]:
            g = d.get(EN) or d.get(AR)
            ids = [g["homeCompetitor"]["id"], g["awayCompetitor"]["id"]]
            if L["en"] == "Champions League": ids += L["order"]
            for i in ids:
                if nm(i)[0] not in seen: seen.add(nm(i)[0]); extra.append(team_entry(i))
        if L["en"] == "Champions League":
            for i in L["order"]:
                if nm(i)[0] not in seen: seen.add(nm(i)[0]); extra.append(team_entry(i))
    out_leagues.append({"ar": "أندية أخرى", "en": "Other clubs", "logo": 0, "teams": extra, "rows": [], "standings": ""})
    # ---- players: top scorers and assists per league (365scores stats, 1 h cache)
    players = {}
    for li, L in enumerate(leagues):
        try:
            st = get("stats", AR, ttl=3300, competitions=L["cid"], type=1, phaseNum=-1)
            cn = {c["id"]: c["name"] for c in st.get("competitors", [])}
            tabs = {t["id"]: t for t in st["stats"]["athletesStats"]["tables"]}
            def rows(tid):
                out = []
                for r in (tabs.get(tid) or {}).get("rows", [])[:10]:
                    e = r["entity"]
                    try: v = int(float(r["stats"][0]["value"]))
                    except Exception: continue
                    out.append({"p": e["name"], "t": cn.get(e.get("competitorId"), nm(e.get("competitorId"))[0] if e.get("competitorId") in names else ""), "v": v, "pos": e.get("positionName") or ""})
                return out
            g_, a_ = rows(1), rows(3)
            if g_: players[str(li)] = {"goals": g_, "assists": a_}
        except Exception as e:
            print("stats fail", L["en"], e, file=sys.stderr)
    # ---- tennis: today's matches (365scores allscores, sport 3)
    tennis = []
    try:
        tx = get("games/allscores", AR, ttl=270, sports=3)
        cat = {c["id"]: c["name"] for c in tx.get("countries", [])}
        comp = {c["id"]: c for c in tx.get("competitions", [])}
        for gm in tx.get("games", []):
            h, a = gm["homeCompetitor"], gm["awayCompetitor"]
            sets = []
            for stg in gm.get("stages", []):
                if stg.get("id") in (34, 35) or stg.get("homeCompetitorScore", -1) < 0: continue
                sets.append("%d-%d" % (stg["homeCompetitorScore"], stg["awayCompetitorScore"]))
            k = datetime.fromisoformat(gm["startTime"]).astimezone(TZ)
            sg = gm.get("statusGroup")
            tennis.append({"h": h["name"], "a": a["name"], "g": h.get("gender"), "dbl": "/" in h["name"] or "/" in a["name"],
                           "st": "live" if sg == 3 else ("done" if sg == 4 else "soon"), "sets": sets, "time": k.strftime("%H:%M"),
                           "day": (k.date() - today).days, "tour": gm.get("competitionDisplayName") or "", "cat": cat.get(comp.get(gm["competitionId"], {}).get("countryId"), ""),
                           "win": 1 if h.get("isWinner") else (2 if a.get("isWinner") else 0), "round": gm.get("statusText") if sg == 3 else ""})
    except Exception as e:
        print("tennis fail", e, file=sys.stderr)
    # ---- per-team history: last 10 results and next 5 fixtures (6 h cache, so cron runs stay light)
    history = {}
    tids = []
    for L in leagues:
        tids += [i for i in L["order"] if i not in tids]
    def slim(g):
        return {"d": g["startTime"][:10], "h": g["homeCompetitor"]["name"], "a": g["awayCompetitor"]["name"],
                "hs": int(g["homeCompetitor"].get("score", -1)), "as": int(g["awayCompetitor"].get("score", -1)), "c": g.get("competitionDisplayName") or "", "src": g["id"]}
    for i in tids:
        try:
            res = [slim(g) for g in get("games/results", AR, ttl=21600, competitors=i, games=10).get("games", []) if g.get("statusGroup") == 4 and g["homeCompetitor"].get("score", -1) >= 0][:10]
            fx = [slim(g) for g in get("games/fixtures", AR, ttl=21600, competitors=i, games=5).get("games", [])][:5]
            history[nm(i)[0]] = {"r": res, "f": fx}
        except Exception as e:
            print("history fail", i, e, file=sys.stderr)
    gen_ts = max((os.path.getmtime(f) for f in ACCESSED), default=time.time())
    json.dump({"generated": datetime.fromtimestamp(gen_ts, TZ).isoformat(), "source": "365scores (unofficial) + BSD", "leagues": out_leagues, "matches": out_matches, "history": history, "players": players, "tennis": tennis},
              open(os.path.join(ROOT, "data/kora_real.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("leagues", len(out_leagues), "matches", len(out_matches), "with events", sum(1 for m in out_matches if "ev" in m),
          "with lineups", sum(1 for m in out_matches if "lu" in m), "channels listed", sum(1 for m in out_matches if m["channel_kind"] == "listed"))

AR_LEAGUE = {"Champions League": "دوري أبطال أوروبا", "Premier League": "الدوري الإنجليزي الممتاز", "La Liga": "الدوري الإسباني", "Serie A": "الدوري الإيطالي",
             "Bundesliga": "الدوري الألماني", "Ligue 1": "الدوري الفرنسي", "Botola Pro": "البطولة الاحترافية المغربية", "Saudi Pro League": "الدوري السعودي",
             "UAE Pro League": "دوري المحترفين الإماراتي"}
OLD_AR = {g["en"]: g["ar"] for g in json.load(open(os.path.join(ROOT, "data/kora.json"), encoding="utf-8"))["leagues"]}
def nm_league(en): return OLD_AR.get(en) or AR_LEAGUE.get(en, en)
if __name__ == "__main__":
    main()

"""Fő folyamat: lekérés -> modell -> előrejelzések -> kiértékelés -> weboldal.

Használat:
    python src/run.py            # élő adat az API-ból
    python src/run.py --offline  # csak a meglévő data/ fájlokból (pl. demóadat)
    python src/run.py --offline --demo   # demó: jelzés az oldalon, Telegram nélkül
"""
import json
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from config import (COMPETITIONS, DATA_DIR, MATCH_PAGE_FUTURE_DAYS, MATCH_PAGE_PAST_DAYS, NAME_FIXES,
                    SHOW_FUTURE_DAYS, SHOW_PAST_DAYS, SITE_DIR)
from fetch import current_season
from model import PoissonModel, attach_xg, new_teams_index, rest_days, rest_days_index
from season import simulate

LIVE = {"IN_PLAY", "PAUSED", "LIVE"}
UPCOMING = {"SCHEDULED", "TIMED"}
TZ = ZoneInfo("Europe/Budapest")


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_if_changed(path, text):
    """Csak akkor ír, ha a tartalom változott (így nincs felesleges git-commit)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.write_text(text, encoding="utf-8")
    return True


def slugify(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "csapat"


def fix_name(name):
    return NAME_FIXES.get(name, name)


def normalize(raw, code):
    ft = (raw.get("score") or {}).get("fullTime") or {}
    ht, at = raw.get("homeTeam") or {}, raw.get("awayTeam") or {}
    if not ht.get("id") or not at.get("id"):
        return None  # még nem eldőlt párosítás (pl. kieséses szakasz)
    return {
        "id": raw["id"], "comp": code, "date": raw["utcDate"], "status": raw["status"],
        "stage": raw.get("stage"), "matchday": raw.get("matchday"),
        "home": ht["id"], "away": at["id"],
        "home_name": fix_name(ht.get("shortName") or ht.get("name")),
        "away_name": fix_name(at.get("shortName") or at.get("name")),
        "home_full": ht.get("name"), "away_full": at.get("name"),
        "home_tla": ht.get("tla"), "away_tla": at.get("tla"),
        "venue": raw.get("venue"),
        "hg": ft.get("home"), "ag": ft.get("away"),
    }


def load_matches():
    out = {}
    for code in COMPETITIONS:
        for f in sorted(DATA_DIR.glob(f"matches_{code}_*.json")):
            for raw in load_json(f, []):
                m = normalize(raw, code)
                if m:
                    out[m["id"]] = m
    return sorted(out.values(), key=lambda x: x["date"])


def comp_order(lang):
    """A sorozatok sorrendje: a magyar oldalon az NB I áll elöl."""
    codes = list(COMPETITIONS)
    if lang == "hu" and "NB1" in codes:
        codes.remove("NB1")
        codes.insert(0, "NB1")
    return codes


def outcome(hg, ag):
    return "1" if hg > ag else "2" if hg < ag else "X"


def build_teams(matches, season_start):
    """Csapatnyilvántartás: id -> név, egyedi URL-név (slug), sorozatok."""
    teams = {}
    for m in matches:
        for side in ("home", "away"):
            t = teams.setdefault(m[side], {"id": m[side], "name": m[f"{side}_name"], "comps": set()})
            if m["date"] >= season_start:
                t["comps"].add(m["comp"])
                t["name"] = m[f"{side}_name"]  # a legfrissebb név
                t["full"] = m.get(f"{side}_full") or t["name"]
            if m.get(f"{side}_tla"):
                t["tla"] = m[f"{side}_tla"]
    # csapatmonogram: rövidítés + klubszínek (a keretadatokból, ha már letöltöttük)
    import badges
    for t in teams.values():
        sq = load_json(DATA_DIR / "squads" / f'{t["id"]}.json', {}) or {}
        t["badge"] = badges.badge(t["name"], t.get("tla"), sq.get("clubColors"))
    used = {}
    for t in sorted(teams.values(), key=lambda t: t["id"]):
        s = slugify(t["name"])
        if s in used:
            s = f"{s}-{t['id']}"
        used[s] = True
        t["slug"] = s
    return teams


def main():
    import health
    health.capture()   # a futás üzeneteit az állapotellenőrzés is látja
    offline = "--offline" in sys.argv
    if not offline:
        from fetch import fetch_all
        fetch_all()

    now = datetime.now(timezone.utc)
    # A modell a nap elejéhez igazodik: egy napon belül csak új eredmény változtat rajta
    model_now = now.replace(hour=0, minute=0, second=0, microsecond=0)
    season_start = f"{current_season(now)}-07-01"
    matches = attach_xg(load_matches())   # xG a modell tanulásához (ahol van részletes adat)
    new_idx = new_teams_index(matches)     # feljutók szezononként
    # Csak azok a sorozatok jelenjenek meg, amelyekhez van adat (pl. NB I kulcs nélkül rejtve marad)
    present = {m["comp"] for m in matches}
    for code in list(COMPETITIONS):
        if code not in present:
            del COMPETITIONS[code]
    finished = [m for m in matches if m["status"] == "FINISHED" and m["hg"] is not None]

    # Paraméterhangolás negyedévente (visszamérés alapján; csak javító változás kerül be)
    import tuning
    if "--no-tune" not in sys.argv and tuning.needs_tuning():
        print("Paraméterhangolás...")
        try:
            tuning.tune(matches, budget_s=420, log=lambda *_: None)
        except Exception as exc:  # hangolási hiba esetén a korábbi paraméterekkel megyünk tovább
            print("Hangolás kihagyva:", exc)

    model = PoissonModel().fit(finished, model_now, new_teams=new_idx)
    ridx = rest_days_index(matches)
    rest = lambda m: (rest_days(ridx, m["home"], m["date"]), rest_days(ridx, m["away"], m["date"]))
    teams = build_teams(matches, season_start)

    # Előrejelzés-előzmények: kezdés előtt frissül, kezdéskor befagy
    hist_path = DATA_DIR / "predictions.json"
    hist = {int(k): v for k, v in load_json(hist_path, {}).items()}
    backfill_models = {}
    fin_dates = [f["date"] for f in finished]
    for m in matches:
        if m["status"] in UPCOMING:
            p = model.predict(m["home"], m["away"], (m["stage"] == "FINAL"), *rest(m), comp=m["comp"])
            old_p = {k: v for k, v in hist.get(m["id"], {}).items() if k != "made_at"}
            if old_p != p:
                p["made_at"] = now.isoformat(timespec="seconds")
                hist[m["id"]] = p
        elif m["status"] in ({"FINISHED"} | LIVE) and m["id"] not in hist and "--no-backfill" not in sys.argv:
            # Visszamenőleges előrejelzés: csak a meccs ELŐTTI adatokból tanítva
            key = m["date"][:10]
            if key not in backfill_models:
                before = [f for f, d in zip(finished, fin_dates) if d < key]
                backfill_models[key] = (PoissonModel().fit(before, datetime.fromisoformat(key + "T00:00:00+00:00"), iters=25,
                                                             new_teams=new_idx)
                                        if len(before) >= 30 else None)
            bm = backfill_models[key]
            if bm:
                p = bm.predict(m["home"], m["away"], (m["stage"] == "FINAL"), *rest(m), comp=m["comp"])
                p["made_at"] = m["date"]
                p["backfilled"] = True
                hist[m["id"]] = p
        elif m["status"] in ("POSTPONED", "CANCELLED") and m["id"] in hist:
            hist[m["id"]]["void"] = True

    # Kiértékelés
    stats = {c: {"n": 0, "outcome_hits": 0, "exact_hits": 0, "brier": 0.0} for c in list(COMPETITIONS) + ["ALL"]}
    stats_live = {c: {"n": 0, "outcome_hits": 0, "exact_hits": 0, "brier": 0.0} for c in list(COMPETITIONS) + ["ALL"]}
    for m in finished:
        p = hist.get(m["id"])
        if not p or p.get("void"):
            continue
        res = outcome(m["hg"], m["ag"])
        hit = p["pick"] == res
        exact = p["score"] == f'{m["hg"]}-{m["ag"]}'
        probs = {"1": p["p_home"], "X": p["p_draw"], "2": p["p_away"]}
        brier = sum((probs[k] - (1 if k == res else 0)) ** 2 for k in probs)
        p["result"] = {"hit": hit, "exact": exact}
        for table in ((stats,) if p.get("backfilled") else (stats, stats_live)):
            for code in (m["comp"], "ALL"):
                s = table[code]
                s["n"] += 1; s["outcome_hits"] += hit; s["exact_hits"] += exact; s["brier"] += brier
    # Tévedések magyarázata (tévedéstípus a számokból) + összesítés
    import texts_auto
    resid_hist = {}   # csapat -> [lőtt gól - várt gól] meccsenként, időrendben
    miss_stats = {c: {"n": 0, "upset": 0, "draw": 0, "close": 0, "other": 0} for c in list(COMPETITIONS) + ["ALL"]}
    for m in finished:
        p = hist.get(m["id"])
        if p and not p.get("void") and p.get("result"):
            hr = resid_hist.get(m["home"], [])[-5:]
            ar = resid_hist.get(m["away"], [])[-5:]
            if not p["result"]["hit"]:
                p["miss"] = texts_auto.classify_miss(p, m["hg"], m["ag"],
                                                     sum(hr) if len(hr) == 5 else None, sum(ar) if len(ar) == 5 else None)
                for code in (m["comp"], "ALL"):
                    miss_stats[code]["n"] += 1
                    miss_stats[code][p["miss"]["type"]] += 1
            else:
                p.pop("miss", None)
            resid_hist.setdefault(m["home"], []).append(m["hg"] - p["xg_home"])
            resid_hist.setdefault(m["away"], []).append(m["ag"] - p["xg_away"])
    # Sorozatok és magabiztosság szerinti bontás (élesben és összesen)
    BUCKETS = [("70+", 0.70, 1.01), ("55-70", 0.55, 0.70), ("45-55", 0.45, 0.55), ("0-45", 0.0, 0.45)]
    seqs = {"all": {}, "live": {}}
    bucket = {"all": {}, "live": {}}
    for m in finished:
        p = hist.get(m["id"])
        if not p or p.get("void") or not p.get("result"):
            continue
        top = max(p["p_home"], p["p_draw"], p["p_away"])
        bk = next(k for k, lo, hi in BUCKETS if lo <= top < hi)
        for kind in (("all",) if p.get("backfilled") else ("all", "live")):
            for code in (m["comp"], "ALL"):
                seqs[kind].setdefault(code, []).append(p["result"]["hit"])
                bb = bucket[kind].setdefault(code, {k: [0, 0] for k, _, _ in BUCKETS})
                bb[bk][0] += 1; bb[bk][1] += p["result"]["hit"]

    def streak_info(seq):
        best_w = best_l = w = l = 0
        for x in seq:
            w, l = (w + 1, 0) if x else (0, l + 1)
            best_w, best_l = max(best_w, w), max(best_l, l)
        misses = len(seq) - sum(seq)
        return {"n": len(seq), "best_hit": best_w, "best_miss": best_l,
                "current": w if seq[-1] else l, "current_hit": bool(seq[-1]),
                "last10": "".join("1" if x else "0" for x in seq[-10:]),
                "miss_every": round(len(seq) / misses, 2) if misses else None}
    streaks = {kind: {c: streak_info(v) for c, v in d.items() if v} for kind, d in seqs.items()}
    buckets = {kind: {c: [[k] + v for k, v in d.items()] for c, d in dd.items()} for kind, dd in bucket.items()}
    for s in list(stats.values()) + list(stats_live.values()):
        n = s["n"] or 1
        s["outcome_rate"] = round(s["outcome_hits"] / n, 3)
        s["exact_rate"] = round(s["exact_hits"] / n, 3)
        s["brier"] = round(s["brier"] / n, 3)
    write_if_changed(hist_path, json.dumps({str(k): v for k, v in sorted(hist.items())}, ensure_ascii=False, indent=1))

    # Tabellák
    by_id_name = {}
    standings = {}
    for code in COMPETITIONS:
        groups = load_json(DATA_DIR / f"standings_{code}.json", [])
        standings[code] = []
        for g in groups:
            if g.get("type", "TOTAL") != "TOTAL":
                continue
            rows = []
            for r in g.get("table", []):
                tid = r["team"]["id"]
                t = teams.get(tid)
                rows.append({"pos": r["position"], "team": fix_name(r["team"].get("shortName") or r["team"]["name"]),
                             "slug": t["slug"] if t else None, "p": r["playedGames"], "w": r["won"],
                             "d": r["draw"], "l": r["lost"], "gf": r["goalsFor"], "ga": r["goalsAgainst"],
                             "pts": r["points"]})
                by_id_name[tid] = rows[-1]["team"]
            standings[code].append({"group": g.get("group"), "rows": rows})

    # Szezon-előrejelzés + napi előzmény (a csapatoldalak grafikonjához)
    forecast = {}
    for code in COMPETITIONS:
        cur = [m for m in matches if m["comp"] == code and m["date"] >= season_start]
        f = simulate(code, cur, model)
        if f:
            for r in f["rows"]:
                r["slug"] = teams[r["id"]]["slug"]
            forecast[code] = f
    fh_path = DATA_DIR / "forecast_history.json"
    fhist = load_json(fh_path, {})
    today = now.astimezone(TZ).date().isoformat()
    for code, f in forecast.items():
        day = fhist.setdefault(code, {})
        day[today] = {str(r["id"]): [r["pts_exp"]] + r["zones"] for r in f["rows"]}
    write_if_changed(fh_path, json.dumps(fhist, ensure_ascii=False, separators=(",", ":")))

    # Kiemelt meccsek (rangadók, derbik, kiesési csaták, BL-kieséses meccsek) – a döntés végleges
    import featured as featured_mod
    pos_by_comp = {}
    for code in COMPETITIONS:
        for g in load_json(DATA_DIR / f"standings_{code}.json", [])[:1]:
            pos_by_comp[code] = {r["team"]["id"]: (r["position"], r["points"]) for r in g.get("table", [])}
    zones_by_comp = {code: {r["id"]: dict(zip(f["zones"], r["zones"])) for r in f["rows"]} for code, f in forecast.items()}
    cl_teams = {t for m in matches if m["comp"] == "CL" and m["date"] >= season_start for t in (m["home"], m["away"])}
    ranked = sorted((t for t in cl_teams if t in model.att), key=lambda t: -model.att[t] / model.dfn.get(t, 1.0))
    strength_rank = {t: i + 1 for i, t in enumerate(ranked)}
    feat_path = DATA_DIR / "featured.json"
    featured = load_json(feat_path, {})
    featured_mod.update(matches, featured, now, pos_by_comp, zones_by_comp, strength_rank, hist)
    write_if_changed(feat_path, json.dumps(featured, ensure_ascii=False, indent=0, sort_keys=True))

    # Meccsoldalak címe (slug): hazai-vendeg-datum, csak az időablakon belüli meccsekhez
    # A már elkészült meccsoldalak címe megmarad (archívum), így a régi linkek sem törnek el
    slug_path = DATA_DIR / "match_slugs.json"
    slug_map = {int(k): v for k, v in load_json(slug_path, {}).items()}
    mlo, mhi = now - timedelta(days=MATCH_PAGE_PAST_DAYS), now + timedelta(days=MATCH_PAGE_FUTURE_DAYS)
    for m in matches:
        d = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))
        m["page_active"] = mlo <= d <= mhi and m["status"] not in ("CANCELLED",)
        if m["page_active"]:
            slug_map.setdefault(m["id"], f'{teams[m["home"]]["slug"]}-{teams[m["away"]]["slug"]}-{d.astimezone(TZ).date().isoformat()}')
        if m["id"] in slug_map:
            m["slug"] = slug_map[m["id"]]
    write_if_changed(slug_path, json.dumps({str(k): v for k, v in sorted(slug_map.items())}, ensure_ascii=False, indent=0))

    # Aktualitások (a program által írt rövid hírek)
    import news as news_mod
    news_path, nstate_path = DATA_DIR / "news.json", DATA_DIR / "news_state.json"
    news_list, nstate = load_json(news_path, []), load_json(nstate_path, {})
    try:
        news_mod.update(news_list, nstate, matches, hist, {int(k): v for k, v in featured.items() if v.get("on")},
                        pos_by_comp, fhist, teams, now, today)
    except Exception as exc:  # a hírrovat nem kötelező: hiba esetén a többi rész frissül
        print("Hírek kihagyva:", exc)
    # Közösségi tippek (Cloudflare Worker): végleges számok letöltése, összevetés, hírek
    import community
    comm_path = DATA_DIR / "community.json"
    comm = load_json(comm_path, {})
    try:
        community.update(comm, matches, now)
        have_ids = {n["id"] for n in news_list}
        for it in community.news_items(comm, matches, hist, {int(k) for k, v in featured.items() if v.get("on")}, now):
            if it["id"] not in have_ids:
                news_list.append(it)
        news_list.sort(key=lambda n: datetime.fromisoformat(n["date"].replace("Z", "+00:00")), reverse=True)
    except Exception as exc:  # nem kötelező rész
        print("Közösségi tippek kihagyva:", exc)
    write_if_changed(comm_path, json.dumps(comm, ensure_ascii=False, separators=(",", ":"), sort_keys=True))
    community_stats = community.stats(comm, matches, hist)
    try:
        import market
        market_stats, market_rep = market.stats(matches, hist)
        write_if_changed(DATA_DIR / "market_report.json", json.dumps(market_rep, ensure_ascii=False, indent=1))
    except Exception as exc:
        print("Piaci összevetés kihagyva:", exc)
        market_stats = {}
    write_if_changed(news_path, json.dumps(news_list, ensure_ascii=False, indent=0))
    # Saját cikkek (cikkek/ mappa) – a hírlistába is bekerülnek, de a news.json-ba nem
    import articles as articles_mod
    arts = []
    try:
        arts = articles_mod.load(today)
    except Exception as exc:
        print("Cikkek kihagyva:", exc)
    by_slug = {t["slug"]: tid for tid, t in teams.items()}
    art_news = []
    for a in arts:
        it = articles_mod.as_news(a)
        it["teams"] = [by_slug[sl] for sl in a["teams"] if sl in by_slug]
        art_news.append(it)
    # Facebook/Instagram: esedékes posztok sorba állítása (a kiposztolás a workflow-ban, az oldal kirakása után)
    try:
        import social
        social.prepare(matches, teams, hist, {int(k) for k, v in featured.items() if v.get("on")}, news_list, arts)
    except Exception as exc:
        print("Közösségi posztok előkészítése kihagyva:", exc)
    news_view = sorted(news_list + art_news, key=lambda n: datetime.fromisoformat(n["date"].replace("Z", "+00:00")),
                       reverse=True)
    write_if_changed(nstate_path, json.dumps(nstate, ensure_ascii=False, sort_keys=True))

    # Főoldal adatai
    lo, hi = now - timedelta(days=SHOW_PAST_DAYS), now + timedelta(days=SHOW_FUTURE_DAYS)
    shown = []
    for m in matches:
        d = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))
        if lo <= d <= hi or m["status"] in LIVE:
            item = {k: m[k] for k in ("id", "comp", "date", "status", "stage", "matchday",
                                      "home_name", "away_name", "hg", "ag")}
            item["home_slug"] = teams[m["home"]]["slug"]
            item["away_slug"] = teams[m["away"]]["slug"]
            item["prediction"] = hist.get(m["id"])
            item["slug"] = m.get("slug")
            f = featured.get(str(m["id"]))
            if f and f.get("on") and m.get("slug"):
                item["featured"] = f["why"] or ["big"]
            shown.append(item)

    payload = {"competitions": COMPETITIONS, "matches": shown, "standings": standings,
               "stats": stats, "stats_live": stats_live, "miss_stats": miss_stats, "forecast": forecast,
               "streaks": streaks, "buckets": buckets, "news": news_view[:40], "community": community_stats, "market": market_stats,
               "badges": {t["slug"]: list(t["badge"]) for t in teams.values() if t["comps"]},
               "order": {lg: comp_order(lg) for lg in ("hu", "en")}}
    if "--demo" in sys.argv:
        payload["demo"] = True
    out = SITE_DIR / "data.json"
    old = load_json(out, {})
    old.pop("updated_at", None)
    if old != json.loads(json.dumps(payload)):
        payload["updated_at"] = now.isoformat(timespec="seconds")
        write_if_changed(out, json.dumps(payload, ensure_ascii=False))
        print("Adatok frissítve:", len(shown), "meccs")
    else:
        payload["updated_at"] = load_json(out, {}).get("updated_at")
        print("Nincs új adat.")

    # Statikus oldalak (csapatok, módszertan, angol változat, sitemap)
    # Játékosadatok (ha elérhetők)
    scorers = {}
    for code in COMPETITIONS:
        for sc in load_json(DATA_DIR / f"scorers_{code}.json", []):
            tid = (sc.get("team") or {}).get("id")
            scorers.setdefault(tid, []).append({"name": (sc.get("player") or {}).get("name"), "comp": code,
                                                "goals": sc.get("goals") or 0, "assists": sc.get("assists") or 0,
                                                "played": sc.get("playedMatches")})
    squads = {}
    for f in (DATA_DIR / "squads").glob("*.json") if (DATA_DIR / "squads").exists() else []:
        sq = load_json(f, None)
        if sq and sq.get("id"):
            squads[sq["id"]] = sq

    import site_builder
    n = site_builder.build(payload=payload, matches=matches, teams=teams, model=model,
                           hist=hist, fhist=fhist, season_start=season_start, now=now,
                           scorers=scorers, squads=squads, featured=featured, news=news_view,
                           articles=arts)
    print("Statikus oldalak módosítva:", n)

    # Telegram (csak élesben)
    if not offline and "--demo" not in sys.argv:
        try:
            import telegram
            telegram.maybe_post(matches, hist, teams, now)
        except Exception as exc:  # a Telegram-poszt nem kötelező: hiba esetén az oldal ettől még frissül
            print("Telegram kihagyva:", exc)

    # Állapotellenőrzés (data/health.json + rejtett állapotlap); soha nem állítja meg a futást
    try:
        health.evaluate(now, matches, news_list, payload.get("updated_at"))
    except Exception as exc:
        print("Állapotellenőrzés kihagyva:", exc)


if __name__ == "__main__":
    main()

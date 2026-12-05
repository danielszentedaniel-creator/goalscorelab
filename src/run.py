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

from config import COMPETITIONS, DATA_DIR, SHOW_FUTURE_DAYS, SHOW_PAST_DAYS, SITE_DIR
from fetch import current_season
from model import PoissonModel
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


def normalize(raw, code):
    ft = (raw.get("score") or {}).get("fullTime") or {}
    ht, at = raw.get("homeTeam") or {}, raw.get("awayTeam") or {}
    if not ht.get("id") or not at.get("id"):
        return None  # még nem eldőlt párosítás (pl. kieséses szakasz)
    return {
        "id": raw["id"], "comp": code, "date": raw["utcDate"], "status": raw["status"],
        "stage": raw.get("stage"), "matchday": raw.get("matchday"),
        "home": ht["id"], "away": at["id"],
        "home_name": ht.get("shortName") or ht.get("name"),
        "away_name": at.get("shortName") or at.get("name"),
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
    used = {}
    for t in sorted(teams.values(), key=lambda t: t["id"]):
        s = slugify(t["name"])
        if s in used:
            s = f"{s}-{t['id']}"
        used[s] = True
        t["slug"] = s
    return teams


def main():
    offline = "--offline" in sys.argv
    if not offline:
        from fetch import fetch_all
        fetch_all()

    now = datetime.now(timezone.utc)
    # A modell a nap elejéhez igazodik: egy napon belül csak új eredmény változtat rajta
    model_now = now.replace(hour=0, minute=0, second=0, microsecond=0)
    season_start = f"{current_season(now)}-07-01"
    matches = load_matches()
    finished = [m for m in matches if m["status"] == "FINISHED" and m["hg"] is not None]
    model = PoissonModel().fit(finished, model_now)
    teams = build_teams(matches, season_start)

    # Előrejelzés-előzmények: kezdés előtt frissül, kezdéskor befagy
    hist_path = DATA_DIR / "predictions.json"
    hist = {int(k): v for k, v in load_json(hist_path, {}).items()}
    backfill_models = {}
    fin_dates = [f["date"] for f in finished]
    for m in matches:
        if m["status"] in UPCOMING:
            p = model.predict(m["home"], m["away"], neutral=(m["stage"] == "FINAL"))
            old_p = {k: v for k, v in hist.get(m["id"], {}).items() if k != "made_at"}
            if old_p != p:
                p["made_at"] = now.isoformat(timespec="seconds")
                hist[m["id"]] = p
        elif m["status"] in ({"FINISHED"} | LIVE) and m["id"] not in hist and "--no-backfill" not in sys.argv:
            # Visszamenőleges előrejelzés: csak a meccs ELŐTTI adatokból tanítva
            key = m["date"][:10]
            if key not in backfill_models:
                before = [f for f, d in zip(finished, fin_dates) if d < key]
                backfill_models[key] = (PoissonModel().fit(before, datetime.fromisoformat(key + "T00:00:00+00:00"), iters=25)
                                        if len(before) >= 30 else None)
            bm = backfill_models[key]
            if bm:
                p = bm.predict(m["home"], m["away"], neutral=(m["stage"] == "FINAL"))
                p["made_at"] = m["date"]
                p["backfilled"] = True
                hist[m["id"]] = p
        elif m["status"] in ("POSTPONED", "CANCELLED") and m["id"] in hist:
            hist[m["id"]]["void"] = True

    # Kiértékelés
    stats = {c: {"n": 0, "outcome_hits": 0, "exact_hits": 0, "brier": 0.0} for c in list(COMPETITIONS) + ["ALL"]}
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
        for code in (m["comp"], "ALL"):
            s = stats[code]
            s["n"] += 1; s["outcome_hits"] += hit; s["exact_hits"] += exact; s["brier"] += brier
    for s in stats.values():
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
                rows.append({"pos": r["position"], "team": r["team"].get("shortName") or r["team"]["name"],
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
            shown.append(item)

    payload = {"competitions": COMPETITIONS, "matches": shown, "standings": standings,
               "stats": stats, "forecast": forecast}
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
    import site_builder
    n = site_builder.build(payload=payload, matches=matches, teams=teams, model=model,
                           hist=hist, fhist=fhist, season_start=season_start, now=now)
    print("Statikus oldalak módosítva:", n)

    # Telegram (csak élesben)
    if not offline and "--demo" not in sys.argv:
        import telegram
        telegram.maybe_post(matches, hist, teams, now)


if __name__ == "__main__":
    main()

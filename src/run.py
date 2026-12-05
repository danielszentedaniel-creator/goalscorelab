"""Fő folyamat: lekérés -> modell -> tippek mentése -> kiértékelés -> weboldal-adat.

Használat:
    python src/run.py            # élő adat az API-ból
    python src/run.py --offline  # csak a meglévő data/ fájlokból (pl. demóadat)
"""
import json
import sys
from datetime import datetime, timedelta, timezone

from config import COMPETITIONS, DATA_DIR, SHOW_FUTURE_DAYS, SHOW_PAST_DAYS, SITE_DIR
from model import PoissonModel
from season import simulate
from fetch import current_season

LIVE = {"IN_PLAY", "PAUSED", "LIVE"}
UPCOMING = {"SCHEDULED", "TIMED"}


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def normalize(raw, code):
    ft = (raw.get("score") or {}).get("fullTime") or {}
    ht, at = raw.get("homeTeam") or {}, raw.get("awayTeam") or {}
    if not ht.get("id") or not at.get("id"):
        return None  # még nem eldőlt párosítás (pl. kieséses szakasz)
    return {
        "id": raw["id"], "comp": code, "date": raw["utcDate"], "status": raw["status"],
        "stage": raw.get("stage"), "matchday": raw.get("matchday"),
        "home": ht["id"], "away": at["id"],
        "home_name": ht.get("shortName") or ht.get("name"), "away_name": at.get("shortName") or at.get("name"),
        "home_crest": None, "away_crest": None,  # címerek: jogvédettek, lásd README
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
    return list(out.values())


def outcome(hg, ag):
    return "1" if hg > ag else "2" if hg < ag else "X"


def main():
    if "--offline" not in sys.argv:
        from fetch import fetch_all
        fetch_all()

    now = datetime.now(timezone.utc)
    matches = load_matches()
    finished = [m for m in matches if m["status"] == "FINISHED" and m["hg"] is not None]
    model = PoissonModel().fit(finished, now)

    # Tipp-előzmények: kezdés előtt frissül, kezdés után befagy (így tisztességes a kiértékelés)
    hist_path = DATA_DIR / "predictions.json"
    hist = {int(k): v for k, v in load_json(hist_path, {}).items()}
    backfill_models = {}
    for m in sorted(matches, key=lambda x: x["date"]):
        if m["status"] in UPCOMING:
            p = model.predict(m["home"], m["away"], neutral=(m["stage"] == "FINAL"))
            old_p = {k: v for k, v in hist.get(m["id"], {}).items() if k != "made_at"}
            if old_p != p:  # csak valódi változáskor frissítünk
                p["made_at"] = now.isoformat(timespec="seconds")
                hist[m["id"]] = p
        elif m["status"] in ({"FINISHED"} | LIVE) and m["id"] not in hist and "--backfill" in sys.argv:
            # Visszamenőleges tipp: csak a meccs ELŐTTI adatokból tanítva
            before = [f for f in finished if f["date"] < m["date"]]
            kickoff = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))
            if len(before) >= 30:
                key = m["date"][:10]
                if key not in backfill_models:
                    backfill_models[key] = PoissonModel().fit(before, kickoff)
                p = backfill_models[key].predict(m["home"], m["away"], neutral=(m["stage"] == "FINAL"))
                p["made_at"] = m["date"]
                p["backfilled"] = True
                hist[m["id"]] = p
        elif m["status"] in ("POSTPONED", "CANCELLED") and m["id"] in hist:
            hist[m["id"]]["void"] = True

    # Kiértékelés
    stats = {}
    for code in list(COMPETITIONS) + ["ALL"]:
        stats[code] = {"n": 0, "outcome_hits": 0, "exact_hits": 0, "brier": 0.0}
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

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    hist_path.write_text(json.dumps({str(k): v for k, v in hist.items()}, ensure_ascii=False, indent=1), encoding="utf-8")

    # Weboldal-adat
    lo, hi = now - timedelta(days=SHOW_PAST_DAYS), now + timedelta(days=SHOW_FUTURE_DAYS)
    shown = []
    for m in sorted(matches, key=lambda x: x["date"]):
        d = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))
        if lo <= d <= hi or m["status"] in LIVE:
            item = {k: m[k] for k in ("id", "comp", "date", "status", "stage", "matchday",
                                      "home_name", "away_name", "home_crest", "away_crest", "hg", "ag")}
            item["prediction"] = hist.get(m["id"])
            shown.append(item)

    standings = {}
    for code in COMPETITIONS:
        groups = load_json(DATA_DIR / f"standings_{code}.json", [])
        standings[code] = [
            {"group": g.get("group"), "rows": [
                {"pos": r["position"], "team": r["team"].get("shortName") or r["team"]["name"],
                 "crest": None, "p": r["playedGames"], "w": r["won"], "d": r["draw"],
                 "l": r["lost"], "gf": r["goalsFor"], "ga": r["goalsAgainst"], "pts": r["points"]}
                for r in g.get("table", [])]}
            for g in groups if g.get("type", "TOTAL") == "TOTAL"]

    # Szezon-előrejelzés (aktuális szezon meccsei sorozatonként)
    season_start = f"{current_season(now)}-07-01"
    forecast = {}
    for code in COMPETITIONS:
        cur = [m for m in matches if m["comp"] == code and m["date"] >= season_start]
        f = simulate(code, cur, model)
        if f:
            forecast[code] = f

    payload = {"competitions": COMPETITIONS, "matches": shown, "standings": standings,
               "stats": stats, "forecast": forecast}
    if "--demo" in sys.argv:
        payload["demo"] = True
    out = SITE_DIR / "data.json"
    old = load_json(out, {})
    old.pop("updated_at", None)
    if old != payload:  # csak akkor írunk, ha tényleg változott valami
        payload["updated_at"] = now.isoformat(timespec="seconds")
        SITE_DIR.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        print("Frissítve:", len(shown), "meccs")
    else:
        print("Nincs változás.")


if __name__ == "__main__":
    main()

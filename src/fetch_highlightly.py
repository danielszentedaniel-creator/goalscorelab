"""NB I adatok a Highlightly API-ból (ingyenes BASIC csomag: napi 100 lekérés).

A lekérdezett adatokat ugyanabba a formába alakítjuk, mint a football-data.org adatait,
így a program többi része (modell, oldalak) változtatás nélkül kezeli az NB I-et.

Takarékosság a napi kerettel:
  - teljes frissítés (menetrend + tabella) legfeljebb 3 óránként,
  - meccsnapon, a meccsek idején csak a napi meccsek lekérése ~20 percenként,
  - az előző szezon csak egyszer,
  - napi felső korlát: HL_DAILY_BUDGET lekérés.
Ha bármi hiba van (nincs kulcs, nincs NB I, nem elérhető a szezon), az oldal NB I nélkül fut tovább.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from config import DATA_DIR

KEY = os.environ.get("HIGHLIGHTLY_API_KEY", "")
BASE = "https://soccer.highlightly.net"
CODE = "NB1"
ID_OFFSET = 1_000_000_000          # hogy a csapat- és meccsazonosítók ne ütközzenek a football-data azonosítóival
HL_DAILY_BUDGET = 80
FULL_REFRESH_HOURS = 3
LIVE_REFRESH_MIN = 20
NAMES = ("nb i", "nemzeti bajnokság", "otp bank liga", "fizz liga", "nb1")

STATUS = {
    "To be announced": "SCHEDULED", "Not started": "TIMED",
    "First half": "IN_PLAY", "Half time": "PAUSED", "Second half": "IN_PLAY", "Extra time": "IN_PLAY",
    "Break time": "PAUSED", "Penalties": "IN_PLAY", "In progress": "IN_PLAY",
    "Suspended": "SUSPENDED", "Interrupted": "SUSPENDED",
    "Finished": "FINISHED", "Finished after penalties": "FINISHED", "Finished after extra time": "FINISHED",
    "Awarded": "FINISHED", "Postponed": "POSTPONED", "Cancelled": "CANCELLED", "Abandoned": "CANCELLED",
}

STATE_PATH = DATA_DIR / "hl_state.json"
LOG = []


def _state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_state(st):
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def _get(path, params, st):
    today = datetime.now(timezone.utc).date().isoformat()
    if st.get("day") != today:
        st["day"], st["used"] = today, 0
    if st["used"] >= HL_DAILY_BUDGET:
        raise RuntimeError("napi keret elfogyott")
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"x-rapidapi-key": KEY, "User-Agent": "goalscorelab"})
    st["used"] += 1
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {e.code} {path}: {body}")
    plan = (data or {}).get("plan") if isinstance(data, dict) else None
    if plan and plan.get("message"):
        LOG.append(f"plan: {plan.get('tier')} – {plan.get('message')}")
    return data


def _find_league(st, season):
    if st.get("league_id"):
        return st["league_id"]
    data = _get("/leagues", {"countryCode": "HU", "limit": 100}, st)
    leagues = data.get("data", []) if isinstance(data, dict) else []
    LOG.append("HU bajnokságok: " + ", ".join(f"{l.get('id')}:{l.get('name')}" for l in leagues))
    best = None
    for lg in leagues:
        name = (lg.get("name") or "").lower()
        if any(n == name or name.startswith(n) for n in NAMES) and "ii" not in name.split() and "women" not in name:
            seasons = [s.get("season") for s in lg.get("seasons", [])]
            if best is None or season in seasons:
                best = lg
    if not best:
        raise RuntimeError("NB I nem található a bajnokságok között")
    st["league_id"] = best["id"]
    st["league_name"] = best.get("name")
    return best["id"]


def _convert(m):
    st = m.get("state") or {}
    status = STATUS.get(st.get("description"), "SCHEDULED")
    hg = ag = None
    cur = ((st.get("score") or {}).get("current") or "").replace(" ", "")
    if "-" in cur and status in ("FINISHED", "IN_PLAY", "PAUSED"):
        try:
            hg, ag = (int(x) for x in cur.split("-")[:2])
        except ValueError:
            pass
    rnd = str(m.get("round") or "")
    md = next((int(t) for t in reversed(rnd.replace("-", " ").split()) if t.isdigit()), None)
    team = lambda t: {"id": ID_OFFSET + int(t["id"]), "name": t.get("name"), "shortName": t.get("name"), "crest": None}
    return {"id": ID_OFFSET + int(m["id"]), "utcDate": (m.get("date") or "").replace('"', "")[:19] + "Z",
            "status": status, "stage": "REGULAR_SEASON", "matchday": md,
            "homeTeam": team(m["homeTeam"]), "awayTeam": team(m["awayTeam"]), "venue": None,
            "score": {"fullTime": {"home": hg, "away": ag}}}


def _all_matches(league_id, season, st):
    out, offset = [], 0
    while True:
        data = _get("/matches", {"leagueId": league_id, "season": season, "limit": 100, "offset": offset}, st)
        items = data.get("data", []) if isinstance(data, dict) else []
        out += items
        total = ((data.get("pagination") or {}).get("totalCount") if isinstance(data, dict) else None) or 0
        offset += len(items)
        if not items or offset >= total or len(items) < 100:
            break
    return [_convert(m) for m in out if m.get("homeTeam") and m.get("awayTeam")]


def _standings(league_id, season, st):
    data = _get("/standings", {"leagueId": league_id, "season": season}, st)
    groups = data.get("groups", []) if isinstance(data, dict) else []
    tables = []
    for g in groups[:1]:
        rows = []
        for r in g.get("standings", []):
            t, tot = r.get("team") or {}, r.get("total") or {}
            rows.append({"position": r.get("position"),
                         "team": {"id": ID_OFFSET + int(t["id"]), "name": t.get("name"), "shortName": t.get("name")},
                         "playedGames": tot.get("games", 0), "won": tot.get("wins", 0), "draw": tot.get("draws", 0),
                         "lost": tot.get("loses", 0), "goalsFor": tot.get("scoredGoals", 0),
                         "goalsAgainst": tot.get("receivedGoals", 0), "points": r.get("points", 0)})
        tables.append({"type": "TOTAL", "group": None, "table": sorted(rows, key=lambda x: x["position"] or 99)})
    return tables


def _write(name, obj):
    (DATA_DIR / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


DETAILS_PER_RUN = 6        # ennyi lejátszott meccs részletes adatát kérjük le egy futásban
DETAILS_DAYS = 4           # ennyi napon belül lejátszott meccsekhez


def _fetch_details(ms, st):
    """Lejátszott meccsek eseményei (gólok, lapok, cserék), összeállítás és statisztika a beszámolókhoz.
    Meccsenként egyszer kérjük le, a nyers választ elmentjük (data/match_details/<id>.json)."""
    ddir = DATA_DIR / "match_details"
    ddir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    todo = []
    for m in ms:
        if m["status"] != "FINISHED":
            continue
        kick = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00"))
        if not (timedelta(hours=2, minutes=30) <= now - kick <= timedelta(days=DETAILS_DAYS)):
            continue
        if (ddir / f'{m["id"]}.json').exists():
            continue
        todo.append(m)
    for m in sorted(todo, key=lambda x: x["utcDate"])[:DETAILS_PER_RUN]:
        if st.get("used", 0) >= HL_DAILY_BUDGET - 10:   # tartalék a menetrend-frissítésnek
            break
        hid = m["id"] - ID_OFFSET
        data = _get(f"/matches/{hid}", {}, st)
        _write(f'match_details/{m["id"]}.json', {"fetched": now.isoformat(timespec="seconds"), "match": data})
        LOG.append(f"részletek mentve: {m['homeTeam']['name']} – {m['awayTeam']['name']}")


def fetch(season):
    """Visszaad: True, ha van (friss vagy korábbi) NB I adat."""
    if not KEY:
        return (DATA_DIR / f"matches_{CODE}_{season}.json").exists()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    st = _state()
    now = datetime.now(timezone.utc)
    try:
        league_id = _find_league(st, season)
        cur_path = DATA_DIR / f"matches_{CODE}_{season}.json"
        last_full = datetime.fromisoformat(st["last_full"]) if st.get("last_full") else None
        if not cur_path.exists() or not last_full or now - last_full > timedelta(hours=FULL_REFRESH_HOURS):
            ms = _all_matches(league_id, season, st)
            if not ms:
                raise RuntimeError(f"nincs meccs a(z) {season} szezonban (lehet, hogy az ingyenes csomag nem adja)")
            _write(cur_path.name, ms)
            _write(f"standings_{CODE}.json", _standings(league_id, season, st))
            st["last_full"] = now.isoformat(timespec="seconds")
            LOG.append(f"NB I teljes frissítés: {len(ms)} meccs")
        else:
            # meccs idején: csak a mai meccsek frissítése
            ms = json.loads(cur_path.read_text(encoding="utf-8"))
            live_window = any(
                timedelta(minutes=-30) <= now - datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")) <= timedelta(hours=2, minutes=30)
                and m["status"] not in ("FINISHED", "POSTPONED", "CANCELLED") for m in ms)
            last_live = datetime.fromisoformat(st["last_live"]) if st.get("last_live") else None
            if live_window and (not last_live or now - last_live > timedelta(minutes=LIVE_REFRESH_MIN)):
                data = _get("/matches", {"leagueId": league_id, "season": season, "date": now.date().isoformat()}, st)
                upd = {c["id"]: c for c in (_convert(m) for m in (data.get("data", []) if isinstance(data, dict) else []))}
                ms = [upd.get(m["id"], m) for m in ms]
                _write(cur_path.name, ms)
                st["last_live"] = now.isoformat(timespec="seconds")
                if any(m["status"] == "FINISHED" for m in upd.values()):
                    st["last_full"] = None   # meccs vége után frissüljön a tabella is
        try:
            _fetch_details(json.loads(cur_path.read_text(encoding="utf-8")), st)
        except RuntimeError as exc:
            LOG.append(f"meccsrészletek kihagyva: {exc}")
        prev = DATA_DIR / f"matches_{CODE}_{season - 1}.json"
        if not prev.exists():
            try:
                _write(prev.name, _all_matches(league_id, season - 1, st))
            except RuntimeError as exc:
                LOG.append(f"előző szezon kihagyva: {exc}")
                _write(prev.name, [])
        st["error"] = None
    except Exception as exc:  # az NB I nem kötelező: hiba esetén a többi bajnokság ugyanúgy frissül
        st["error"] = str(exc)[:300]
        LOG.append(f"NB I kihagyva: {exc}")
    finally:
        _save_state(st)
        for line in LOG:
            print("[NB I]", line)
    return (DATA_DIR / f"matches_{CODE}_{season}.json").exists()

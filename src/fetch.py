"""Adatlekérés a football-data.org API-ból (csak Python standard könyvtár)."""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from config import (API_BASE, API_KEY, COMPETITIONS, DATA_DIR, EXTERNAL_COMPETITIONS, SCORERS_MAX_AGE_HOURS, SQUAD_MAX_AGE_DAYS,
                    SQUADS_PER_RUN)


def current_season(now=None):
    now = now or datetime.now(timezone.utc)
    return now.year if now.month >= 7 else now.year - 1


def _throttle(headers):
    """Az API válaszfejlécei alapján lassít, mielőtt elfogyna a percenkénti keret."""
    left = headers.get("X-Requests-Available-Minute")
    reset = headers.get("X-RequestCounter-Reset")
    if left and left.isdigit() and int(left) <= 1 and reset and reset.isdigit():
        time.sleep(int(reset) + 1)


class AuthError(Exception):
    """Hibás vagy lejárt API-kulcs: ezt nem nyeljük le, hogy kiderüljön."""


def _get(path, attempts=4):
    """Lekérés újrapróbálással. Átmeneti hibánál (5xx, hálózat, időtúllépés) vár és újra próbálja."""
    req = urllib.request.Request(API_BASE + path, headers={"X-Auth-Token": API_KEY})
    last = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
                _throttle(r.headers)
                return data
        except urllib.error.HTTPError as e:
            if e.code == 429:            # túl sok kérés – megvárjuk a keret újratöltődését
                reset = e.headers.get("X-RequestCounter-Reset")
                time.sleep(int(reset) + 1 if reset and reset.isdigit() else 15 * (attempt + 1))
                last = e
                continue
            if e.code in (403, 404):     # a csomag nem tartalmazza
                return None
            if e.code in (400, 401):
                raise AuthError(f"Az API elutasította a kérést ({e.code}): {path}")
            last = e                     # 5xx és egyéb: átmeneti szerverhiba
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
            last = e                     # hálózati hiba, időtúllépés vagy csonka válasz
        if attempt < attempts - 1:
            time.sleep(5 * (attempt + 1))  # 5, 10, 15 mp
    raise RuntimeError(f"Nem sikerült lekérni: {path} ({last})")


def _save(name, obj):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def _load(name, default):
    try:
        return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def merge_matches(old, new):
    """Az adatszolgáltató néha régebbi, gyorsítótárazott választ ad (pl. egy lejátszott meccset újra
    „kezdés előtt”-ként). Meccsenként mindig a frissebb változatot tartjuk meg (lastUpdated alapján)."""
    prev = {m.get("id"): m for m in old or []}
    out = []
    for m in new:
        o = prev.get(m.get("id"))
        if o and (o.get("lastUpdated") or "") > (m.get("lastUpdated") or ""):
            m = o
        out.append(m)
    return out


def _played(standings):
    return sum(r.get("playedGames", 0) for g in standings[:1] for r in g.get("table", []))


def _fetch_competition(code, season):
    # aktuális szezon: mindig frissítjük
    name = f"matches_{code}_{season}.json"
    m = _get(f"/competitions/{code}/matches?season={season}")
    if m is not None:
        _save(name, merge_matches(_load(name, []), m.get("matches", [])))
    s = _get(f"/competitions/{code}/standings?season={season}")
    if s is not None:
        new = s.get("standings", [])
        old = _load(f"standings_{code}.json", [])
        # régebbi, gyorsítótárazott (kevesebb lejátszott meccset mutató) tabellát nem veszünk át;
        # nagy visszaesés viszont új szezont jelent, azt elfogadjuk
        if not old or _played(new) >= _played(old) or _played(old) - _played(new) > 100:
            _save(f"standings_{code}.json", new)
    # előző szezon: csak egyszer (több tanulóadat a modellnek)
    prev = DATA_DIR / f"matches_{code}_{season - 1}.json"
    if not prev.exists():
        pm = _get(f"/competitions/{code}/matches?season={season - 1}")
        _save(prev.name, pm.get("matches", []) if pm else [])


def fetch_all():
    if not API_KEY:
        raise SystemExit("Hiányzik a FOOTBALL_DATA_API_KEY környezeti változó.")
    season = current_season()
    failed = []
    for code in COMPETITIONS:
        if code in EXTERNAL_COMPETITIONS:
            continue
        if len(failed) >= 2:  # a szolgáltató láthatóan nem elérhető: a többit sem erőltetjük, a mentett adat marad
            failed.append(code)
            continue
        try:
            _fetch_competition(code, season)
        except AuthError:
            raise
        except Exception as exc:  # egy bajnokság hibája ne állítsa le a futást: a legutóbbi mentett adat marad
            failed.append(code)
            print(f"{code} most nem frissült, a legutóbbi mentett adattal megyünk tovább:", exc)
        time.sleep(2)  # kis szünet; a pontos lassítást a válaszfejlécek vezérlik
    if failed:
        print("Kimaradt bajnokságok ebben a körben:", ", ".join(failed))
    try:
        import fetch_highlightly
        fetch_highlightly.fetch(season)
    except Exception as exc:
        print("NB I kihagyva:", exc)
    try:
        import details   # meccsrészletek a beszámolókhoz (mind a 7 sorozat, a napi kereten belül)
        details.fetch(season)
        try:
            import highlights   # videós összefoglalók (csak ellenőrzött videók)
            highlights.fetch(season)
        except Exception as exc:
            print("Videók kihagyva:", exc)
        try:
            import market       # fogadóirodai becslés – csak a modell méréséhez
            market.fetch(season)
        except Exception as exc:
            print("Szorzók kihagyva:", exc)
        import fetch_highlightly
        if fetch_highlightly.LOG:
            print("Highlightly:", " | ".join(fetch_highlightly.LOG[-6:]))
    except Exception as exc:
        print("Meccsrészletek kihagyva:", exc)
    try:
        fetch_players(season)
    except Exception as exc:  # a játékosadat nem kötelező: hiba esetén az oldal nélküle frissül
        print("Játékosadatok kihagyva:", exc)


PLAYERS_STATE = DATA_DIR / "players_state.json"


def _age_hours(stamp):
    """Órák a mentett időbélyeg óta. A fájl dátumát nem használjuk: a GitHub letöltéskor mindig „mostra” állítja,
    ezért a régi fájlok frissnek látszottak, és a góllövőlisták/keretek nem frissültek."""
    if not stamp:
        return 1e9
    try:
        t = datetime.fromisoformat(stamp)
    except ValueError:
        return 1e9
    return (datetime.now(timezone.utc) - t).total_seconds() / 3600


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fetch_players(season):
    """Góllövőlisták és csapatkeretek – fokozatosan, hogy ne fogyjon el a percenkénti keret.
    A lekérések idejét a data/players_state.json tárolja."""
    try:
        st = json.loads(PLAYERS_STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    sc_at, sq_at = st.setdefault("scorers", {}), st.setdefault("squads", {})
    errors = st["errors"] = {}

    def save_state():
        PLAYERS_STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")

    if _age_hours(st.get("unavailable")) < 24 * 7:
        return  # az ingyenes csomag nem adta – hetente egyszer próbáljuk újra
    try:
        for code in COMPETITIONS:
            if code in EXTERNAL_COMPETITIONS:
                continue
            path = DATA_DIR / f"scorers_{code}.json"
            if _age_hours(sc_at.get(code)) >= SCORERS_MAX_AGE_HOURS:
                try:
                    sc = _get(f"/competitions/{code}/scorers?season={season}&limit=30")
                except Exception as exc:  # egy bajnokság hibája ne állítsa meg a többit
                    errors[f"scorers_{code}"] = str(exc)[:200]
                    continue
                if sc is None:
                    st["unavailable"] = _now_iso()
                    return
                _save(path.name, sc.get("scorers", []))
                sc_at[code] = _now_iso()
        # keretek: csak a football-data.org csapatai (az NB I a Highlightly-ból jön, ott más az azonosító)
        team_ids = set()
        for code in COMPETITIONS:
            if code in EXTERNAL_COMPETITIONS:
                continue
            f = DATA_DIR / f"matches_{code}_{season}.json"
            if not f.exists():
                continue
            for m in json.loads(f.read_text(encoding="utf-8")):
                for side in ("homeTeam", "awayTeam"):
                    if (m.get(side) or {}).get("id"):
                        team_ids.add(m[side]["id"])
        sq_dir = DATA_DIR / "squads"
        sq_dir.mkdir(parents=True, exist_ok=True)
        todo = sorted((t for t in team_ids if _age_hours(sq_at.get(str(t))) >= SQUAD_MAX_AGE_DAYS * 24),
                      key=lambda t: (not (sq_dir / f"{t}.json").exists(), _age_hours(sq_at.get(str(t)))), reverse=True)
        for tid in todo[:SQUADS_PER_RUN]:
            p = sq_dir / f"{tid}.json"
            try:
                t = _get(f"/teams/{tid}")
            except Exception as exc:  # egy csapat hibája ne állítsa meg a többit
                errors[f"team_{tid}"] = str(exc)[:200]
                sq_at[str(tid)] = _now_iso()   # ne ezzel kezdjük a következő futást is
                continue
            if t is None:
                sq_at[str(tid)] = _now_iso()
                continue
            keep = {"id": t.get("id"), "name": t.get("name"), "venue": t.get("venue"), "founded": t.get("founded"),
                    "clubColors": t.get("clubColors"), "area": (t.get("area") or {}).get("name"),
                    "coach": (t.get("coach") or {}).get("name"),
                    "squad": [{"name": x.get("name"), "position": x.get("position"),
                               "dateOfBirth": x.get("dateOfBirth"), "nationality": x.get("nationality")}
                              for x in t.get("squad", [])]}
            p.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding="utf-8")
            sq_at[str(tid)] = _now_iso()
    finally:
        save_state()
    if errors:
        print("Játékosadat-hibák:", "; ".join(f"{k}: {v}" for k, v in list(errors.items())[:5]))

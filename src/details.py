"""Lejátszott meccsek részletes adatai (gólok, lapok, cserék, statisztika) a Highlightlytól, mind a 7 sorozatra.

- NB I: a Highlightly-azonosító ismert (ID_OFFSET).
- A football-data.org meccseihez a Highlightly-meccset dátum + bajnokság + csapatnév alapján párosítjuk.
- Napi keret: elsőként a kiemelt és az NB I-meccsek, utána a többi (legrégebbi előre), tartalékot hagyva.
- A választ megkurtítva mentjük (data/match_details/<saját meccs id>.json), hogy a repó ne hízzon.
"""
import difflib
import json
import unicodedata
from datetime import datetime, timedelta, timezone

import fetch_highlightly as hl
from config import COMPETITIONS, DATA_DIR

DDIR = DATA_DIR / "match_details"
RESERVE = 100           # ennyi lekérést mindig meghagyunk a menetrend-frissítésnek
MAX_AGE_DAYS = 3        # ennél régebbi meccsek már csak a visszamenőleges gyűjtésbe kerülnek
BACKFILL_PER_DAY = 3000  # régebbi meccsek (xG-adatok a modell méréséhez, az előző szezon is): naponta legfeljebb
BACKFILL_PER_RUN = 300   # ennyi lekérés, futásonként legfeljebb ennyi – mindig a friss meccsek után
MIN_AFTER = timedelta(hours=2, minutes=30)
MAX_TRIES = 4           # ennyiszer próbáljuk párosítani, utána feladjuk

# Highlightly-bajnokság keresése: (névjelöltek, országnév-jelöltek)
LEAGUES = {
    "PL": (["Premier League"], ["England"]),
    "PD": (["La Liga", "LaLiga", "Primera Division"], ["Spain"]),
    "SA": (["Serie A"], ["Italy"]),
    "BL1": (["Bundesliga"], ["Germany"]),
    "FL1": (["Ligue 1"], ["France"]),
    "CL": (["UEFA Champions League", "Champions League"], ["World", "Europe", "International"]),
}


def _norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    for w in (" fc", "fc ", " cf", "cf ", " afc", " sc", "sc ", "ac ", " ac", "1. ", " hsc", "ssc ", "ss "):
        s = s.replace(w, " ")
    return " ".join(s.replace("-", " ").replace(".", " ").split())


def _sim(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def trim(raw):
    """Csak a beszámolóhoz kellő mezők."""
    m = raw[0] if isinstance(raw, list) and raw else raw
    if not isinstance(m, dict):
        return None
    side = lambda t: {"id": (t or {}).get("id"), "name": (t or {}).get("name")}
    return {"id": m.get("id"), "date": m.get("date"), "round": m.get("round"), "state": m.get("state"),
            "venue": (m.get("venue") or {}).get("name"), "referee": (m.get("referee") or {}).get("name"),
            "homeTeam": side(m.get("homeTeam")), "awayTeam": side(m.get("awayTeam")),
            "events": m.get("events") or [], "statistics": m.get("statistics") or []}


def _league_id(code, st):
    ids = st.setdefault("league_ids", {})
    if code in ids:
        return ids[code]
    names, countries = LEAGUES[code]
    found = None
    for nm in names:
        data = hl._get("/leagues", {"leagueName": nm}, st)
        for lg in (data.get("data", []) if isinstance(data, dict) else []):
            cn = ((lg.get("country") or {}).get("name") or "")
            if lg.get("name", "").lower() == nm.lower() and any(c.lower() == cn.lower() for c in countries):
                found = lg["id"]
                break
        if found:
            break
    ids[code] = found      # None is: ne keressük újra minden futásban
    hl.LOG.append(f"Highlightly bajnokság {code}: {found}")
    return found


def _day_list(lid, day, st):
    cache = st.setdefault("day_lists", {})
    key = f"{lid}|{day}"
    if key not in cache:
        data = hl._get("/matches", {"leagueId": lid, "date": day, "limit": 100}, st)
        cache[key] = [{"id": m.get("id"), "date": m.get("date"),
                       "home": (m.get("homeTeam") or {}).get("name"), "away": (m.get("awayTeam") or {}).get("name")}
                      for m in (data.get("data", []) if isinstance(data, dict) else [])]
    return cache[key]


def _map(code, m, st):
    """football-data meccs -> Highlightly meccs id (vagy None)."""
    lid = _league_id(code, st)
    if not lid:
        return None
    day = m["utcDate"][:10]
    best, score = None, 0.0
    for c in _day_list(lid, day, st):
        s = _sim(m["homeTeam"].get("shortName") or m["homeTeam"].get("name"), c["home"]) + \
            _sim(m["awayTeam"].get("shortName") or m["awayTeam"].get("name"), c["away"])
        s = max(s, _sim(m["homeTeam"].get("name"), c["home"]) + _sim(m["awayTeam"].get("name"), c["away"]))
        if s > score:
            best, score = c, s
    return best["id"] if best and score >= 1.2 else None


def _load(name, default):
    try:
        return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def fetch(season):
    if not hl.KEY:
        return
    DDIR.mkdir(parents=True, exist_ok=True)
    st = hl._state()
    now = datetime.now(timezone.utc)
    featured = {int(k) for k, v in _load("featured.json", {}).items() if v.get("on")}
    cands = []
    for code in COMPETITIONS:
        for m in _load(f"matches_{code}_{season}.json", []):
            if m.get("status") != "FINISHED":
                continue
            kick = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00"))
            if not (MIN_AFTER <= now - kick <= timedelta(days=MAX_AGE_DAYS)):
                continue
            if (DDIR / f'{m["id"]}.json').exists():
                continue
            prio = 0 if (m["id"] in featured or code == "NB1") else 1
            cands.append((prio, m["utcDate"], code, m))
    cands.sort(key=lambda c: (c[0], c[1]))
    tries = st.setdefault("detail_tries", {})
    recent = (now - timedelta(days=MAX_AGE_DAYS + 1)).date().isoformat()
    dl = st.get("day_lists", {})
    old_keep = [k for k in dl if k.split("|")[1] < recent][-400:]   # a visszamenőleges gyűjtés napjai
    st["day_lists"] = {k: v for k, v in dl.items() if k.split("|")[1] >= recent or k in old_keep}
    done = 0
    for prio, _, code, m in cands:
        if st.get("used", 0) >= hl.HL_DAILY_BUDGET - RESERVE:
            break
        key = str(m["id"])
        if tries.get(key, 0) >= MAX_TRIES:
            continue
        try:
            hid = (m["id"] - hl.ID_OFFSET) if code == "NB1" else _map(code, m, st)
            if not hid:
                tries[key] = tries.get(key, 0) + 1
                continue
            raw = hl._get(f"/matches/{hid}", {}, st)
            t = trim(raw)
            if not t or not t.get("events") and not t.get("statistics"):
                tries[key] = tries.get(key, 0) + 1
                continue
            (DDIR / f"{key}.json").write_text(json.dumps({"fetched": now.isoformat(timespec="seconds"), "match": t},
                                                         ensure_ascii=False), encoding="utf-8")
            tries.pop(key, None)
            done += 1
        except Exception as exc:  # egy meccs hibája ne állítsa le a többit, és a felhasznált keret mentődjön
            hl.LOG.append(f"meccsrészlet hiba ({code} {key}): {str(exc)[:160]}")
            if "keret" in str(exc):
                break
            tries[key] = tries.get(key, 0) + 1
    # régi próbálkozások takarítása
    st["detail_tries"] = {k: v for k, v in tries.items() if v < MAX_TRIES or len(tries) < 500}
    # visszamenőleges gyűjtés (napi és futásonkénti kerettel)
    today = st.get("day") or now.date().isoformat()
    if st.get("bf_day") != today:
        st["bf_day"], st["bf_used"] = today, 0
    run_start = st.get("bf_used", 0)
    if st.get("used", 0) < hl.HL_DAILY_BUDGET - RESERVE:
        old = []
        for code, ssn in [(c, y) for y in (season, season - 1) for c in COMPETITIONS]:
            for m in _load(f"matches_{code}_{ssn}.json", []):
                if m.get("status") != "FINISHED":
                    continue
                kick = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00"))
                if now - kick > timedelta(days=MAX_AGE_DAYS) and not (DDIR / f'{m["id"]}.json').exists() \
                        and tries.get(str(m["id"]), 0) < MAX_TRIES:
                    old.append((m["utcDate"], code, m))
        old.sort(key=lambda c: c[0], reverse=True)   # a legfrissebbektől visszafelé
        for _, code, m in old:
            if st.get("bf_used", 0) >= BACKFILL_PER_DAY or st.get("bf_used", 0) - run_start >= BACKFILL_PER_RUN \
                    or st.get("used", 0) >= hl.HL_DAILY_BUDGET - RESERVE:
                break
            key = str(m["id"])
            before = st.get("used", 0)
            try:
                hid = (m["id"] - hl.ID_OFFSET) if code == "NB1" else _map(code, m, st)
                t = trim(hl._get(f"/matches/{hid}", {}, st)) if hid else None
                if t and (t.get("events") or t.get("statistics")):
                    (DDIR / f"{key}.json").write_text(json.dumps({"fetched": now.isoformat(timespec="seconds"), "match": t,
                                                                 "backfill": True}, ensure_ascii=False), encoding="utf-8")
                    tries.pop(key, None)
                    done += 1
                else:
                    tries[key] = tries.get(key, 0) + 1
            except Exception as exc:
                hl.LOG.append(f"visszamenőleges hiba ({code} {key}): {str(exc)[:160]}")
                if "keret" in str(exc):
                    break
                tries[key] = tries.get(key, 0) + 1
            st["bf_used"] = st.get("bf_used", 0) + max(0, st.get("used", 0) - before)
    hl._save_state(st)
    if done:
        hl.LOG.append(f"meccsrészletek mentve: {done}")

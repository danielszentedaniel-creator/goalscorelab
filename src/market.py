"""A fogadóirodák becslése – csak összehasonlításra (a modell mérésére), az oldalon szorzó és irodanév nem jelenik meg.

A Highlightly Pro „Full Time Result” szorzóiból irodánként kiszámoljuk a kimenetelek valószínűségét (a szorzó
reciproka, a fogadóirodai haszonkulcs kivonásával: a három érték 100%-ra arányosítva), majd az irodák mediánját vesszük.
Kezdés előtt minden futásnál frissítjük (6 órán belül), kezdéskor befagy – ez a „záró” becslés.
A lejátszott meccsekhez a forrás 28 napig visszamenőleg is ad szorzókat; ezeket egyszer kérjük le.

data/market/<saját meccsazonosító>.json: {"p": [hazai, döntetlen, vendég], "books": n, "at": idő, "closing": true/false}
"""
import json
import statistics
from datetime import datetime, timedelta, timezone

import details
import fetch_highlightly as hl
from config import COMPETITIONS, DATA_DIR

MDIR = DATA_DIR / "market"
PRE_WINDOW = timedelta(hours=6)     # kezdés előtt ennyivel kezdjük figyelni (futásonként frissül)
BACK_DAYS = 26                      # a forrás 28 napig őrzi a szorzókat; kis tartalékkal
PER_RUN = 250
MIN_BOOKS = 1                       # a forrás gyakran csak egy-két irodát ad


MARKETS = {"full time result", "fulltime result", "match winner", "1x2", "full-time result", "match result", "3way result"}
KEYS = {"home": 0, "1": 0, "draw": 1, "x": 1, "away": 2, "2": 2}


def implied(odds):
    """Irodánkénti 1X2 szorzókból medián valószínűség (haszonkulcs nélkül)."""
    per = []
    for o in odds or []:
        if (o.get("market") or o.get("name") or "").strip().lower() not in MARKETS:
            continue
        v = {}
        for x in o.get("values") or o.get("selections") or []:
            k = KEYS.get(str(x.get("value") or x.get("name") or "").strip().lower())
            if k is not None:
                v[k] = x.get("odd") or x.get("odds")
        try:
            h, d, a = float(v[0]), float(v[1]), float(v[2])
        except (KeyError, TypeError, ValueError):
            continue
        if min(h, d, a) <= 1.0:
            continue
        s = 1 / h + 1 / d + 1 / a
        if not 0.95 < s < 1.35:          # hibás vagy hiányos sor
            continue
        per.append((1 / h / s, 1 / d / s, 1 / a / s))
    if len(per) < MIN_BOOKS:
        return None, len(per)
    p = [statistics.median(x[i] for x in per) for i in range(3)]
    t = sum(p)
    return [round(x / t, 4) for x in p], len(per)


def load(mid):
    try:
        return json.loads((MDIR / f"{mid}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def fetch(season):
    if not hl.KEY:
        return
    MDIR.mkdir(parents=True, exist_ok=True)
    st = hl._state()
    now = datetime.now(timezone.utc)
    hmap = st.setdefault("hl_map", {})
    if st.get("mk_ver") != 3:          # új feldolgozás: a korábbi sikertelen próbálkozások törlése
        st["mk_tries"], st["mk_ver"] = {}, 3
    tries = st.setdefault("mk_tries", {})
    sample_saved = (DATA_DIR / "market_sample.json").exists()
    todo = []
    for code in COMPETITIONS:
        for m in details._load(f"matches_{code}_{season}.json", []):
            kick = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00"))
            key = str(m["id"])
            cur = load(key)
            if m.get("status") in ("SCHEDULED", "TIMED") and timedelta(0) < kick - now <= PRE_WINDOW:
                todo.append((0, kick.timestamp(), code, m, False))    # kezdés előtti frissítés
            elif m.get("status") == "FINISHED" and now - kick <= timedelta(days=BACK_DAYS) and not cur \
                    and tries.get(key, 0) < 2:
                todo.append((1, -kick.timestamp(), code, m, True))     # visszamenőleges (egyszer)
    todo.sort(key=lambda t: (t[0], t[1]))
    n = 0
    for _, _, code, m, past in todo:
        if n >= PER_RUN or st.get("used", 0) >= hl.HL_DAILY_BUDGET - 100:
            break
        key = str(m["id"])
        try:
            hid = hmap.get(key)
            if not hid:
                hid = (m["id"] - hl.ID_OFFSET) if code == "NB1" else details._map(code, m, st)
                if hid:
                    hmap[key] = hid
            if not hid:
                tries[key] = tries.get(key, 0) + 1
                continue
            data = hl._get("/odds", {"matchId": hid, "oddsType": "prematch"}, st)
            n += 1
        except Exception as exc:
            hl.LOG.append(f"szorzó hiba ({code} {key}): {str(exc)[:160]}")
            if not sample_saved:   # a hibaüzenet mentése, hogy lássuk az okát
                (DATA_DIR / "market_sample.json").write_text(json.dumps(
                    {"matchId": hid, "error": str(exc)[:1500]}, ensure_ascii=False), encoding="utf-8")
                sample_saved = True
            if "keret" in str(exc):
                break
            tries[key] = tries.get(key, 0) + 1
            continue
        rows = (data.get("data") if isinstance(data, dict) else data) or []
        odds = []
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and str(row.get("matchId", hid)) == str(hid):
                odds += row.get("odds") or []
        p, books = implied(odds)
        if not p and not sample_saved:   # egy minta a válaszból, hogy lássuk a formátumot (szorzó, iroda – nem kerül az oldalra)
            (DATA_DIR / "market_sample.json").write_text(json.dumps(
                {"matchId": hid, "response": json.dumps(data, ensure_ascii=False)[:6000]}, ensure_ascii=False), encoding="utf-8")
            sample_saved = True
        if p:
            (MDIR / f"{key}.json").write_text(json.dumps(
                {"p": p, "books": books, "at": now.isoformat(timespec="minutes"), "closing": past or False},
                ensure_ascii=False), encoding="utf-8")
            tries.pop(key, None)
        else:
            tries[key] = tries.get(key, 0) + 1
    # a régi azonosító-párosítások és próbálkozások takarítása (méret)
    if len(hmap) > 6000:
        st["hl_map"] = dict(list(hmap.items())[-4000:])
    st["mk_tries"] = {k: v for k, v in tries.items() if v < 3}
    hl.LOG.append(f"szorzók: {n} lekérés")
    hl._save_state(st)


def _brier(p, res):
    return sum((p[i] - (1 if i == res else 0)) ** 2 for i in range(3))


def stats(matches, hist):
    """Modell vs. piac ugyanazokon a lejátszott meccseken: {comp: {n, model, market, bm, bk}} + belső jelentés."""
    out, rep = {}, {}
    for m in matches:
        if m["status"] != "FINISHED" or m["hg"] is None:
            continue
        p = hist.get(m["id"])
        mk = load(m["id"])
        if not p or p.get("void") or not mk:
            continue
        res = 0 if m["hg"] > m["ag"] else 1 if m["hg"] == m["ag"] else 2
        pm = [p["p_home"], p["p_draw"], p["p_away"]]
        pk = mk["p"]
        for k in (m["comp"], "ALL"):
            s = out.setdefault(k, {"n": 0, "model": 0, "market": 0, "bm": 0.0, "bk": 0.0})
            s["n"] += 1
            s["model"] += pm.index(max(pm)) == res
            s["market"] += pk.index(max(pk)) == res
            s["bm"] += _brier(pm, res)
            s["bk"] += _brier(pk, res)
            r = rep.setdefault(k, {"n": 0, "dh": 0.0, "dd": 0.0, "da": 0.0, "big": []})
            r["n"] += 1
            r["dh"] += pm[0] - pk[0]; r["dd"] += pm[1] - pk[1]; r["da"] += pm[2] - pk[2]
            if k != "ALL" and max(abs(pm[i] - pk[i]) for i in range(3)) >= 0.15:
                r["big"].append({"id": m["id"], "match": f'{m["home_name"]} – {m["away_name"]} {m["hg"]}–{m["ag"]}',
                                 "model": [round(x, 2) for x in pm], "market": pk})
    for s in out.values():
        s["bm"] = round(s["bm"] / s["n"], 4)
        s["bk"] = round(s["bk"] / s["n"], 4)
    for r in rep.values():
        for k in ("dh", "dd", "da"):
            r[k] = round(r[k] / r["n"], 4)
        r["big"] = r["big"][-15:]
    return out, rep

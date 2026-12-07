"""Közösségi tippek: a kezdéskor befagyott számok letöltése a Workerből, és összevetés a modellel."""
import json
import urllib.request
from datetime import datetime, timedelta

from config import TIPS_API_URL

FETCH_DAYS = 4      # ennyi napra visszamenőleg kérjük le a már elkezdődött meccsek tippjeit
MIN_TIPS = 3        # ennél kevesebb tippnél a „közösség tippje” nem számít bele a mérésbe


def _dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def update(store, matches, now):
    """store: {"<id>": [h, d, a]} – csak a kezdés után (végleges számokkal) kerül bele meccs."""
    if not TIPS_API_URL:
        return 0
    lo = now - timedelta(days=FETCH_DAYS)
    ids = [m["id"] for m in matches
           if str(m["id"]) not in store and m["status"] not in ("POSTPONED", "CANCELLED")
           and lo <= _dt(m["date"]) <= now - timedelta(minutes=5)]
    got = 0
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        req = urllib.request.Request(f"{TIPS_API_URL}/tips?ids={','.join(map(str, chunk))}",
                                     headers={"User-Agent": "goalscorelab"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
        except Exception as exc:  # a tippjáték nem kötelező: hiba esetén a többi rész frissül
            print("Közösségi tippek kihagyva:", str(exc)[:160])
            return got
        for mid in chunk:
            c = data.get(str(mid)) or {}
            store[str(mid)] = [int(c.get("h", 0)), int(c.get("d", 0)), int(c.get("a", 0))]
            got += 1
    return got


def crowd_pick(c):
    """A legtöbb tippet kapott kimenetel ('1'/'X'/'2'), holtversenynél None."""
    if not c or sum(c) < MIN_TIPS:
        return None
    mx = max(c)
    if c.count(mx) > 1:
        return None
    return "1X2"[c.index(mx)]


def stats(store, matches, hist):
    """Közösség vs. modell bajnokságonként és összesen: {comp: {n, crowd, model, tips}}."""
    out = {}
    for m in matches:
        c = store.get(str(m["id"]))
        p = hist.get(m["id"])
        if not c or m["status"] != "FINISHED" or m["hg"] is None or not p or p.get("void") or p.get("backfilled"):
            continue
        cp = crowd_pick(c)
        if not cp:
            continue
        res = "1" if m["hg"] > m["ag"] else "X" if m["hg"] == m["ag"] else "2"
        for k in (m["comp"], "ALL"):
            s = out.setdefault(k, {"n": 0, "crowd": 0, "model": 0, "tips": 0})
            s["n"] += 1
            s["crowd"] += cp == res
            s["model"] += p["pick"] == res
            s["tips"] += sum(c)
    return out


def news_items(store, matches, hist, featured, now):
    """Kiemelt meccsek után: mit gondoltak a látogatók, és igazuk lett-e."""
    out = []
    lo = now - timedelta(days=3)
    for m in matches:
        if m["id"] not in featured or m["status"] != "FINISHED" or m["hg"] is None or _dt(m["date"]) < lo:
            continue
        c = store.get(str(m["id"]))
        cp = crowd_pick(c)
        if not cp:
            continue
        n = sum(c)
        res = "1" if m["hg"] > m["ag"] else "X" if m["hg"] == m["ag"] else "2"
        share = round(max(c) * 100 / n)
        H, A, sc = m["home_name"], m["away_name"], f'{m["hg"]}–{m["ag"]}'
        what_hu = {"1": f"{H} győzelmére", "X": "döntetlenre", "2": f"{A} győzelmére"}[cp]
        what_en = {"1": f"a {H} win", "X": "a draw", "2": f"an {A} win" if A[:1].upper() in "AEIOU" else f"a {A} win"}[cp]
        p = hist.get(m["id"]) or {}
        model_ok = p.get("pick") == res if p and not p.get("void") else None
        tail_hu = "" if model_ok is None else (" A modell is eltalálta." if model_ok and cp == res else
                                               " A modell viszont eltalálta." if model_ok else
                                               " A modellnek sem sikerült." if cp != res else " A modell viszont nem talált.")
        tail_en = "" if model_ok is None else (" So did the model." if model_ok and cp == res else
                                               " The model, however, got it right." if model_ok else
                                               " The model missed too." if cp != res else " The model, however, missed.")
        out.append({
            "id": f"crowd-{m['id']}", "date": (_dt(m["date"]) + timedelta(hours=2, minutes=5)).isoformat(timespec="minutes"),
            "type": "community", "comp": m["comp"], "teams": [m["home"], m["away"]],
            "hu": f"{H} – {A} {sc}: a látogatók {share}%-a {what_hu} tippelt ({n} tipp), és "
                  + ("igazuk lett." if cp == res else "ezúttal tévedtek.") + tail_hu,
            "en": f"{H} {sc} {A}: {share}% of visitors picked {what_en} ({n} picks) and "
                  + ("were right." if cp == res else "got it wrong this time.") + tail_en,
            "link": {"m": m["slug"]} if m.get("slug") else None,
        })
    return out

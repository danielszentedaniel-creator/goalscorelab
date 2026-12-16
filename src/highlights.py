"""Videós összefoglalók a lejátszott meccsekhez (Highlightly Pro: minden bajnokságban).

Csak ellenőrzött (VERIFIED) videókat veszünk át – ezeket jellemzően a jogtulajdonos (klub, liga, tévé) tölti fel.
Meccsenként legfeljebb 3 videó: elöl a teljes összefoglaló, utána gólvideók. Az eredmény a
data/highlights/<saját meccsazonosító>.json fájlba kerül; a meccsoldal ebből dolgozik.
"""
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import fetch_highlightly as hl
from config import DATA_DIR

HDIR = DATA_DIR / "highlights"
DDIR = DATA_DIR / "match_details"
MIN_AFTER = timedelta(hours=3)      # ennyi idővel a kezdés után kérdezzük először
MAX_AGE = timedelta(days=4)         # ennél régebbi meccsekhez nem kérünk
RETRY_EVERY = timedelta(hours=6)    # ha még nincs videó, ennyi idő múlva újra
MAX_TRIES = 4
PER_RUN = 120
CAT_ORDER = {"match-highlights": 0, "goal-clip": 1, "post-match-content": 2}
EMBED_HOSTS = {"www.youtube.com", "youtube.com", "www.youtube-nocookie.com", "youtube-nocookie.com",
               "player.vimeo.com", "www.dailymotion.com", "geo.dailymotion.com", "streamable.com"}


LINK_HOSTS = EMBED_HOSTS | {"youtu.be", "m.youtube.com", "vimeo.com", "dailymotion.com", "x.com", "twitter.com",
                            "www.facebook.com", "facebook.com", "www.instagram.com", "www.espn.com", "www.tiktok.com"}


def safe_embed(u):
    """Csak ismert videóoldalak beágyazása, https-en; a YouTube-ot süti nélküli módban."""
    try:
        p = urlparse(u or "")
    except ValueError:
        return None
    if p.scheme != "https" or p.netloc.lower() not in EMBED_HOSTS:
        return None
    if "youtube.com" in p.netloc and p.path.startswith("/embed/"):
        return "https://www.youtube-nocookie.com" + p.path
    return u


def pick(items):
    out = []
    for h in items or []:
        if (h.get("type") or "").upper() != "VERIFIED":
            continue
        cat = h.get("category") or "other"
        if cat not in CAT_ORDER:
            continue
        url = h.get("url") or ""
        try:
            host = urlparse(url).netloc.lower()
        except ValueError:
            continue
        if not url.startswith("https://") or host not in LINK_HOSTS:
            continue
        out.append({"id": h.get("id"), "title": (h.get("title") or "").strip()[:140], "url": url,
                    "embed": safe_embed(h.get("embedUrl")), "img": h.get("imgUrl") if str(h.get("imgUrl") or "").startswith("https://") else None,
                    "source": h.get("source"), "channel": h.get("channel"), "category": cat})
    out.sort(key=lambda h: (CAT_ORDER[h["category"]], 0 if h["embed"] else 1))
    return out[:3]


def load(mid):
    try:
        return json.loads((HDIR / f"{mid}.json").read_text(encoding="utf-8")).get("items") or []
    except (OSError, ValueError):
        return []


def fetch(season):
    if not hl.KEY:
        return
    HDIR.mkdir(parents=True, exist_ok=True)
    st = hl._state()
    now = datetime.now(timezone.utc)
    tries = st.setdefault("hl_tries", {})
    n = 0
    for f in sorted(DDIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        mid = f.stem
        out = HDIR / f"{mid}.json"
        if out.exists() and json.loads(out.read_text(encoding="utf-8")).get("items"):
            continue
        try:
            det = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        m = det.get("match")
        if isinstance(m, list):
            m = m[0] if m else None
        if not isinstance(m, dict) or not m.get("id") or not m.get("date"):
            continue
        kick = datetime.fromisoformat(str(m["date"]).replace("Z", "+00:00"))
        if not (MIN_AFTER <= now - kick <= MAX_AGE):
            continue
        t = tries.get(mid, {"n": 0, "at": None})
        if t["n"] >= MAX_TRIES or (t["at"] and now - datetime.fromisoformat(t["at"]) < RETRY_EVERY):
            continue
        if n >= PER_RUN or st.get("used", 0) >= hl.HL_DAILY_BUDGET - 100:
            break
        try:
            data = hl._get("/highlights", {"matchId": m["id"], "limit": 40}, st)
        except Exception as exc:
            hl.LOG.append(f"videó hiba ({mid}): {str(exc)[:160]}")
            if "keret" in str(exc):
                break
            tries[mid] = {"n": t["n"] + 1, "at": now.isoformat(timespec="minutes")}
            continue
        n += 1
        items = pick((data or {}).get("data") if isinstance(data, dict) else data)
        if items:
            out.write_text(json.dumps({"fetched": now.isoformat(timespec="minutes"), "items": items},
                                      ensure_ascii=False), encoding="utf-8")
            tries.pop(mid, None)
        else:
            tries[mid] = {"n": t["n"] + 1, "at": now.isoformat(timespec="minutes")}
    # régi próbálkozások takarítása
    lim = (now - MAX_AGE - timedelta(days=2)).isoformat()
    st["hl_tries"] = {k: v for k, v in tries.items() if (v.get("at") or "") >= lim}
    hl.LOG.append(f"videók: {n} lekérés")
    hl._save_state(st)

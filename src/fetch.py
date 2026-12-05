"""Adatlekérés a football-data.org API-ból (csak Python standard könyvtár)."""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from config import API_BASE, API_KEY, COMPETITIONS, DATA_DIR


def current_season(now=None):
    now = now or datetime.now(timezone.utc)
    return now.year if now.month >= 7 else now.year - 1


def _throttle(headers):
    """Az API válaszfejlécei alapján lassít, mielőtt elfogyna a percenkénti keret."""
    left = headers.get("X-Requests-Available-Minute")
    reset = headers.get("X-RequestCounter-Reset")
    if left and left.isdigit() and int(left) <= 1 and reset and reset.isdigit():
        time.sleep(int(reset) + 1)


def _get(path):
    req = urllib.request.Request(API_BASE + path, headers={"X-Auth-Token": API_KEY})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
                _throttle(r.headers)
                return data
        except urllib.error.HTTPError as e:
            if e.code == 429:            # túl sok kérés – megvárjuk a keret újratöltődését
                reset = e.headers.get("X-RequestCounter-Reset")
                time.sleep(int(reset) + 1 if reset and reset.isdigit() else 15 * (attempt + 1))
                continue
            if e.code in (403, 404):     # a csomag nem tartalmazza
                return None
            raise
        except urllib.error.URLError:
            time.sleep(5)
    raise RuntimeError(f"Nem sikerült lekérni: {path}")


def _save(name, obj):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def fetch_all():
    if not API_KEY:
        raise SystemExit("Hiányzik a FOOTBALL_DATA_API_KEY környezeti változó.")
    season = current_season()
    for code in COMPETITIONS:
        # aktuális szezon: mindig frissítjük
        m = _get(f"/competitions/{code}/matches?season={season}")
        if m is not None:
            _save(f"matches_{code}_{season}.json", m.get("matches", []))
        s = _get(f"/competitions/{code}/standings?season={season}")
        if s is not None:
            _save(f"standings_{code}.json", s.get("standings", []))
        # előző szezon: csak egyszer (több tanulóadat a modellnek)
        prev = DATA_DIR / f"matches_{code}_{season - 1}.json"
        if not prev.exists():
            pm = _get(f"/competitions/{code}/matches?season={season - 1}")
            _save(prev.name, pm.get("matches", []) if pm else [])
        time.sleep(2)  # kis szünet; a pontos lassítást a válaszfejlécek vezérlik

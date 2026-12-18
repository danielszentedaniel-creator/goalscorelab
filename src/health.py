"""Állapotellenőrzés: minden futás végén megnézi, nem romlott-e el valami csendben.

Eredmény: data/health.json (a napi ellenőrző workflow ebből dönt, kell-e e-mail) és egy rejtett,
keresők elől elzárt állapotlap (docs/<HEALTH_PAGE>/index.html), zöld/sárga/piros pontokkal.

Pontok:
  1. log     – kihagyott lépés vagy hibaüzenet a futás naplójában (hírek, keretek, Highlightly stb.)
  2. news    – volt meccs, de 24 órán belül nem jött utána hír
  3. fresh   – góllövőlista 3 napnál régebbi; keret a tervezett 14 napos frissítésnél 3 nappal régebbi
  4. missing – hiányzó csapatkeret, vagy lejátszott meccs, amelynek nincs eredménye
  5. social  – Facebook-/Instagram-poszt nem ment ki (amíg nincs META_PAGE_TOKEN: „kikapcsolva”)

A „since” mező mutatja, mióta tart egy hiba; a napi ellenőrzés csak a 6 óránál régebbi hibákról küld jelzést.
Ide nem írunk időbélyeget minden futáskor, hogy ne legyen felesleges commit.
"""
import html
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

from config import COMPETITIONS, DATA_DIR, EXTERNAL_COMPETITIONS, SITE_DIR, SQUAD_MAX_AGE_DAYS

HEALTH_PATH = DATA_DIR / "health.json"
HEALTH_PAGE = "allapot-gsl7k3"        # a rejtett állapotlap címe: goalscorelab.com/allapot-gsl7k3/
ALERT_HOURS = 6                        # ennyi ideje fennálló hiba után jelez a napi ellenőrzés
NEWS_HOURS = 24
SCORERS_DAYS = 3
SQUAD_EXTRA_DAYS = 3
RESULT_GRACE_HOURS = 4                 # kezdés után ennyi órával már eredmény kell
SOCIAL_QUEUE_HOURS = 2                 # ennyi ideje sorban álló poszt = nem ment ki

# a naplóban ezek a szavak jelentenek gondot
BAD = re.compile(r"kihagyva|hiba|Nem sikerült|elutasította|nem frissült|Kimaradt|nem érhető el|Traceback", re.I)
# szándékos, nem hibát jelentő üzenetek
OK_LINES = re.compile(r"Góllövő-hírek kihagyva|Állapotellenőrzés|Közösségi posztolás kikapcsolva|szorzó hiba \(.*\b404\b")

LABELS = {
    "log": "Kihagyott lépés vagy hibaüzenet a futásban",
    "news": "Hírek: meccs után 24 órán belül jön hír",
    "fresh": "Góllövőlisták és keretek frissessége",
    "missing": "Hiányzó keret vagy eredmény",
    "social": "Facebook / Instagram posztok",
}


class _Tee(io.TextIOBase):
    def __init__(self, orig):
        self.orig, self.lines, self._buf = orig, [], ""

    def write(self, s):
        self.orig.write(s)
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            self.lines.append(line)
        return len(s)

    def flush(self):
        self.orig.flush()


_tee = None


def capture():
    """A futás elején hívjuk: innentől a kiírt sorokat is megjegyezzük (a kimenet változatlan marad)."""
    global _tee
    if _tee is None:
        _tee = _Tee(sys.stdout)
        sys.stdout = _tee


def _load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _dt(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _hu(d):
    from zoneinfo import ZoneInfo
    return d.astimezone(ZoneInfo("Europe/Budapest")).strftime("%Y.%m.%d. %H:%M") if d else "?"


def check_log(lines):
    bad = [l.strip() for l in lines if BAD.search(l) and not OK_LINES.search(l)]
    hl = _load(DATA_DIR / "hl_state.json", {})
    if hl.get("error"):
        bad.append(f"Highlightly: {hl['error']}")
    ps = _load(DATA_DIR / "players_state.json", {})
    for k, v in (ps.get("errors") or {}).items():
        bad.append(f"Játékosadat ({k}): {v}")
    # ugyanaz a sor többször: egyszer
    seen, out = set(), []
    for b in bad:
        b = b[:300]
        if b not in seen:
            seen.add(b)
            out.append(b)
    return ("error" if out else "ok"), out[:12]


def check_news(now, matches, news):
    done = [m for m in matches if m["status"] == "FINISHED" and m["hg"] is not None]
    if not done:
        return "ok", ["Még nincs lejátszott meccs."]
    last = max(done, key=lambda m: m["date"])
    kick = _dt(last["date"])
    end = kick + timedelta(hours=2)
    dates = [d for d in (_dt(n.get("date")) for n in news) if d]
    newest = max(dates) if dates else None
    info = f"Utolsó meccs vége kb. {_hu(end)}, legfrissebb hír: {_hu(newest)}."
    if (newest is None or newest < kick) and now - end > timedelta(hours=NEWS_HOURS):
        return "error", [f"A legutóbbi meccs ({last['home_name']} – {last['away_name']}) óta {NEWS_HOURS} órája nincs hír.", info]
    return "ok", [info]


def _fd_team_ids(matches):
    """A football-data.org csapatai az idei szezonból (ezeknek a keretét kérjük le; az NB I máshonnan jön)."""
    from fetch import current_season
    start = f"{current_season()}-07-01"
    return {t for m in matches if m["comp"] not in EXTERNAL_COMPETITIONS and m["date"] >= start
            for t in (m["home"], m["away"])}


def check_fresh(now, matches):
    ps = _load(DATA_DIR / "players_state.json", {})
    if _dt(ps.get("unavailable")) and now - _dt(ps["unavailable"]) < timedelta(days=7):
        return "warn", ["A football-data.org most nem adja a játékosadatokat (hetente újrapróbáljuk)."]
    out = []
    sc = ps.get("scorers") or {}
    for code in COMPETITIONS:
        if code in EXTERNAL_COMPETITIONS:
            continue
        d = _dt(sc.get(code)) if sc.get(code) else None
        if not d or now - d > timedelta(days=SCORERS_DAYS):
            out.append(f"Góllövőlista ({code}): utolsó frissítés {_hu(d) if d else 'ismeretlen'}")
    sq = ps.get("squads") or {}
    ids = _fd_team_ids(matches)
    old = [t for t in ids if sq.get(str(t)) and now - _dt(sq[str(t)]) > timedelta(days=SQUAD_MAX_AGE_DAYS + SQUAD_EXTRA_DAYS)]
    untracked = [t for t in ids if not sq.get(str(t))]
    if old:
        out.append(f"{len(old)} csapat kerete régebbi {SQUAD_MAX_AGE_DAYS + SQUAD_EXTRA_DAYS} napnál")
    if out:
        return "error", out
    if untracked:   # a v29 előtti keretek: fokozatosan frissülnek (futásonként 4), ez még nem hiba
        return "warn", [f"{len(untracked)} csapat kerete még nem frissült az új rendszerben (futásonként 4 frissül)."]
    return "ok", ["Góllövőlisták 3 napon, keretek 17 napon belül frissültek."]


def check_missing(now, matches):
    out = []
    sq_dir = DATA_DIR / "squads"
    miss = sorted(t for t in _fd_team_ids(matches) if not (sq_dir / f"{t}.json").exists())
    if miss:
        out.append(f"{len(miss)} csapatnak nincs kerete (azonosítók: {', '.join(map(str, miss[:10]))}{'…' if len(miss) > 10 else ''})")
    lo = now - timedelta(days=14)
    stuck = [m for m in matches
             if m["status"] not in ("FINISHED", "POSTPONED", "CANCELLED", "SUSPENDED", "AWARDED")
             and lo < _dt(m["date"]) < now - timedelta(hours=RESULT_GRACE_HOURS)]
    for m in stuck[:8]:
        out.append(f"Nincs eredmény: {m['home_name']} – {m['away_name']} ({m['comp']}, {_hu(_dt(m['date']))}, állapot: {m['status']})")
    if len(stuck) > 8:
        out.append(f"…és még {len(stuck) - 8} meccs eredmény nélkül")
    return ("error" if out else "ok"), out


def check_social(now):
    if not os.environ.get("META_PAGE_TOKEN", "").strip():
        return "off", ["Kikapcsolva: a META_PAGE_TOKEN még nincs megadva."]
    queue = _load(DATA_DIR / "social_queue.json", {})
    state = _load(DATA_DIR / "social_state.json", {})
    out = []
    for k, it in queue.items():
        c = _dt(it.get("created"))
        if c and now - c > timedelta(hours=SOCIAL_QUEUE_HOURS):
            out.append(f"Nem ment ki: {k} (sorban {_hu(c)} óta, próbálkozás: {it.get('tries', 0)})")
    if out and state.get("last_error"):
        out.append(f"Utolsó hiba: {state['last_error'][:200]}")
    posted = [v.get("at") for v in (state.get("posted") or {}).values() if v.get("at")]
    info = f"Utolsó kiposztolt: {_hu(max(map(_dt, posted)))}" if posted else "Még nem ment ki poszt."
    return ("error" if out else "ok"), out + [info] if out else [info]


def evaluate(now, matches, news, updated_at=None):
    lines = _tee.lines if _tee else []
    results = {
        "log": check_log(lines),
        "news": check_news(now, matches, news),
        "fresh": check_fresh(now, matches),
        "missing": check_missing(now, matches),
        "social": check_social(now),
    }
    old = _load(HEALTH_PATH, {}).get("checks", {})
    checks = {}
    for k, (status, items) in results.items():
        prev = old.get(k, {})
        since = prev.get("since") if prev.get("status") == "error" and status == "error" else None
        if status == "error" and not since:
            since = now.isoformat(timespec="minutes")
        checks[k] = {"status": status, "label": LABELS[k], "items": items, "since": since}
    data = {"checks": checks, "alert_hours": ALERT_HOURS, "page": f"/{HEALTH_PAGE}/"}
    txt = json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True)
    if not HEALTH_PATH.exists() or HEALTH_PATH.read_text(encoding="utf-8") != txt:
        HEALTH_PATH.write_text(txt, encoding="utf-8")
    page = render(checks, updated_at)
    p = SITE_DIR / HEALTH_PAGE / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists() or p.read_text(encoding="utf-8") != page:
        p.write_text(page, encoding="utf-8")
    bad = [k for k, c in checks.items() if c["status"] == "error"]
    print("Állapotellenőrzés:", "minden rendben" if not bad else "HIBA: " + ", ".join(bad))
    return checks


COLORS = {"ok": ("#1a7f37", "Rendben"), "warn": ("#bf8700", "Figyelem"), "error": ("#cf222e", "Hiba"),
          "off": ("#8c959f", "Kikapcsolva")}


def render(checks, updated_at):
    rows = []
    for k, c in checks.items():
        col, word = COLORS.get(c["status"], COLORS["warn"])
        since = f'<div class="since">Hiba óta: {_hu(_dt(c["since"]))}</div>' if c.get("since") else ""
        items = "".join(f"<li>{html.escape(i)}</li>" for i in c["items"])
        rows.append(f'<section><h2><span class="dot" style="background:{col}"></span>{html.escape(c["label"])}'
                    f' <small style="color:{col}">{word}</small></h2>{since}<ul>{items}</ul></section>')
    upd = f"<p class=\"meta\">Utolsó új adat az oldalon: {_hu(_dt(updated_at))}</p>" if updated_at else ""
    return f"""<!DOCTYPE html>
<html lang="hu"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>GoalScoreLab – állapot</title>
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:20px auto;padding:0 14px;color:#1f2328}}
h1{{font-size:1.3em}}h2{{font-size:1.02em;margin:0 0 4px}}section{{border:1px solid #d0d7de;border-radius:8px;padding:10px 12px;margin:10px 0}}
.dot{{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:8px;vertical-align:-1px}}
ul{{margin:4px 0 0 18px;padding:0;font-size:.92em}}.since{{font-size:.85em;color:#cf222e}}.meta{{color:#656d76;font-size:.85em}}</style>
</head><body><h1>GoalScoreLab – állapotlap</h1>
<p class="meta">Minden adatfrissítéskor újraszámolva. Ha egy hiba {ALERT_HOURS} óránál tovább tart,
a napi reggeli ellenőrzés e-mailt küld (GitHub).</p>{upd}
{''.join(rows)}
</body></html>
"""

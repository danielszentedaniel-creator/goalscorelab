"""Napi poszt egy Telegram-csatornára: a tegnapi eredmények és a mai meccsek előrejelzései.

Naponta legfeljebb egyszer posztol, TELEGRAM_POST_HOUR órától (budapesti idő).
Kikapcsolva marad, amíg a TELEGRAM_BOT_TOKEN és a TELEGRAM_CHAT_ID nincs megadva.
"""
import html
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config import (BASE_URL, COMPETITIONS, DATA_DIR, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
                    TELEGRAM_LANG, TELEGRAM_POST_HOUR)

TZ = ZoneInfo("Europe/Budapest")
TXT = {
    "hu": {"today": "Mai meccsek – előrejelzés", "yesterday": "Tegnapi eredmények",
           "more": "Részletek, tabellák, szezonvégi esélyek", "hit": "✅", "miss": "❌",
           "note": "Statisztikai becslés, nem fogadási ajánlás.", "url": "/"},
    "en": {"today": "Today's matches – forecasts", "yesterday": "Yesterday's results",
           "more": "Details, tables, season-end chances", "hit": "✅", "miss": "❌",
           "note": "Statistical estimate, not betting advice.", "url": "/en/"},
}


def _local(m):
    return datetime.fromisoformat(m["date"].replace("Z", "+00:00")).astimezone(TZ)


def build_message(matches, hist, today, lang):
    t = TXT[lang]
    e = html.escape
    yday = today - timedelta(days=1)
    lines = []
    done = [m for m in matches if m["status"] == "FINISHED" and _local(m).date() == yday]
    if done:
        lines.append(f"<b>{t['yesterday']}</b>")
        for m in done[:25]:
            r = hist.get(m["id"], {}).get("result")
            mark = (t["hit"] if r["hit"] else t["miss"]) if r else "▫️"
            lines.append(f"{mark} {e(m['home_name'])} {m['hg']}–{m['ag']} {e(m['away_name'])}")
        lines.append("")
    up = [m for m in matches if m["status"] in ("SCHEDULED", "TIMED") and _local(m).date() == today]
    if up:
        lines.append(f"<b>{t['today']}</b>")
        last_comp = None
        for m in sorted(up, key=lambda m: (list(COMPETITIONS).index(m["comp"]), m["date"]))[:30]:
            if m["comp"] != last_comp:
                lines.append(f"\n<i>{e(COMPETITIONS[m['comp']][lang])}</i>")
                last_comp = m["comp"]
            p = hist.get(m["id"])
            line = f"{_local(m):%H:%M} {e(m['home_name'])} – {e(m['away_name'])}"
            if p:
                line += (f"\n      {e(p['score'])} · {round(p['p_home'] * 100)}% / "
                         f"{round(p['p_draw'] * 100)}% / {round(p['p_away'] * 100)}%")
            lines.append(line)
    if not lines:
        return None
    lines += ["", f"📊 {t['more']}: {BASE_URL}{t['url']}", f"<i>{t['note']}</i>"]
    return "\n".join(lines)[:4000]


def send(text):
    data = urllib.parse.urlencode({"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage", data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r).get("ok", False)


def maybe_post(matches, hist, teams, now):
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID):
        return
    local = now.astimezone(TZ)
    state_path = DATA_DIR / "telegram_state.json"
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        state = {}
    today = local.date()
    if local.hour < TELEGRAM_POST_HOUR or state.get("last") == today.isoformat():
        return
    msg = build_message(matches, hist, today, TELEGRAM_LANG)
    try:
        if msg:
            send(msg)
            print("Telegram: elküldve")
    except Exception as exc:  # egy sikertelen poszt ne állítsa le az oldal frissítését
        print("Telegram hiba:", exc)
        return
    state["last"] = today.isoformat()
    state_path.write_text(json.dumps(state), encoding="utf-8")

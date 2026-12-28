"""Automatikus Facebook- és Instagram-posztok (Meta Graph API).

Két lépésben fut, hogy az Instagram által megkövetelt nyilvános kép-URL már éljen a posztoláskor:
1. prepare() – a run.py hívja: eldönti, mi esedékes (reggeli „Mai meccsek”, esti „Ez történt ma”, meglepetés,
   új saját cikk), elkészíti a négyzetes JPG képet a docs/social/ mappába és beteszi a sorba (data/social_queue.json).
2. post() – a workflow az oldal kirakása után hívja (src/social_post.py): kiteszi a sorban álló posztokat,
   és feljegyzi őket (data/social_state.json), így semmi nem megy ki kétszer.

Csak akkor dolgozik, ha a GitHub Secrets között ott a META_PAGE_TOKEN. A képek nem kerülnek a repóba.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config import BASE_URL, DATA_DIR, ROOT

TOKEN = os.environ.get("META_PAGE_TOKEN", "").strip()
GRAPH = (os.environ.get("META_GRAPH_BASE") or "https://graph.facebook.com/") + (
    os.environ.get("META_GRAPH_VERSION", "").strip() or "v24.0")   # META_GRAPH_BASE: csak teszteléshez
SITE = os.environ.get("SOCIAL_SITE") or BASE_URL                    # a képek nyilvános címe (teszthez felülírható)
DRY = os.environ.get("SOCIAL_DRY") == "1"     # teszt: nem posztol, csak kiírja
TZ = ZoneInfo("Europe/Budapest")
OUT = ROOT / "docs" / "social"
QUEUE = DATA_DIR / "social_queue.json"
STATE = DATA_DIR / "social_state.json"
DAILY_MAX = 4
PRIO = {"NB1": 1, "CL": 2, "PL": 3}
TAGS = {"NB1": "#NBI", "PL": "#PremierLeague", "CL": "#BajnokokLigája", "PD": "#LaLiga", "SA": "#SerieA",
        "BL1": "#Bundesliga", "FL1": "#Ligue1"}
COMP = {"PL": "Premier League", "CL": "Bajnokok Ligája", "PD": "La Liga", "SA": "Serie A", "BL1": "Bundesliga",
        "FL1": "Ligue 1", "NB1": "NB I"}
HU_MONTH = ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.", "nov.", "dec."]
FOOT = "Statisztikai előrejelzés, nem fogadási tanács."


def enabled():
    return bool(TOKEN)


def _load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(p, obj):
    txt = json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True)
    if not p.exists() or p.read_text(encoding="utf-8") != txt:
        p.write_text(txt, encoding="utf-8")


def _loc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)


def _hu_date(d):
    return f"{HU_MONTH[d.month - 1]} {d.day}."


# ---------------------------------------------------------------- képek
def _img_mod():
    import og_images as og
    return og if og.AVAILABLE else None


def _canvas(og, title, sub):
    from PIL import Image, ImageDraw
    S = 1080
    im = Image.new("RGB", (S, S), og.BG)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((36, 36, S - 36, S - 36), radius=32, fill=og.PANEL, outline=og.LINE, width=2)
    logo = og._get_logo()
    if logo:
        im.paste(logo, (70, 66), logo)
    d.text((70, 196), title, font=og._font("Inter-Bold.otf", 64), fill=og.INK)
    d.text((S - 70, 222), sub, font=og._font("Inter-Medium.otf", 34), fill=og.MUTED, anchor="rm")
    d.line((70, 290, S - 70, 290), fill=og.LINE, width=2)
    d.text((S - 70, S - 70), "goalscorelab.com", font=og._font("Inter-Medium.otf", 30), fill=og.MUTED, anchor="rs")
    return im, d


def _badge(og, d, x, y, tm, size=54):
    b = (tm or {}).get("badge")
    if not b:
        return
    d.rounded_rectangle((x, y, x + size, y + size), radius=12, fill=b[1])
    d.text((x + size / 2, y + size / 2), b[0], font=og._font("Inter-Bold.otf", 18 if len(b[0]) > 2 else 20), fill=b[2],
           anchor="mm")


def _rows_image(path, title, sub, rows, teams, evening):
    og = _img_mod()
    if not og:
        return False
    im, d = _canvas(og, title, sub)
    y = 318
    step = min(118, (1080 - 120 - y) // max(1, len(rows)))
    for m, p in rows:
        loc = _loc(m["date"])
        d.text((70, y + 6), f'{COMP.get(m["comp"], m["comp"])} · {loc:%H:%M}', font=og._font("Inter-Medium.otf", 24),
               fill=og.MUTED)
        hy = y + 52
        _badge(og, d, 70, hy - 4, teams.get(m["home"]), 46)
        name_w = 330 if not evening else 360
        hn, fh = og._fit(d, m["home_name"], "Inter-Bold.otf", 34, name_w, 22)
        an, fa = og._fit(d, m["away_name"], "Inter-Bold.otf", 34, name_w, 22)
        d.text((128, hy + 19), f"{hn}", font=fh, fill=og.INK, anchor="lm")
        tx = 128 + d.textlength(hn, font=fh) + 14
        d.text((tx, hy + 19), "–", font=fh, fill=og.MUTED, anchor="lm")
        tx += d.textlength("–", font=fh) + 14
        _badge(og, d, tx, hy - 4, teams.get(m["away"]), 46)
        d.text((tx + 58, hy + 19), an, font=fa, fill=og.INK, anchor="lm")
        if evening:
            sc = f'{m["hg"]}–{m["ag"]}'
            d.text((1010, hy + 19), sc, font=og._font("Inter-Bold.otf", 46), fill=og.INK, anchor="rm")
            if p and not p.get("void"):
                res = "1" if m["hg"] > m["ag"] else "X" if m["hg"] == m["ag"] else "2"
                ok = p.get("pick") == res
                lab = "TALÁLT" if ok else "NEM TALÁLT"
                d.text((1010, y + 6), f"modell: {p['pick']} · {lab}", font=og._font("Inter-Bold.otf", 22),
                       fill=og.PITCH if ok else (229, 103, 94), anchor="ra")
        elif p and not p.get("void"):
            ps = [p["p_home"], p["p_draw"], p["p_away"]]
            pk = {"1": 0, "X": 1, "2": 2}.get(p.get("pick"), -1)
            x = 1010
            for k in (2, 1, 0):
                t = f"{round(ps[k] * 100)}%"
                f = og._font("Inter-Bold.otf", 30)
                w = d.textlength(t, font=f) + 26
                box = (x - w, hy - 2, x, hy + 42)
                if k == pk:
                    d.rounded_rectangle(box, radius=10, fill=og.PITCH)
                    d.text(((box[0] + box[2]) / 2, hy + 20), t, font=f, fill=og.BG, anchor="mm")
                else:
                    d.rounded_rectangle(box, radius=10, outline=og.LINE, width=2)
                    d.text(((box[0] + box[2]) / 2, hy + 20), t, font=f, fill=og.INK, anchor="mm")
                d.text(((box[0] + box[2]) / 2, y + 6), "1X2"[k], font=og._font("Inter-Bold.otf", 22), fill=og.MUTED,
                       anchor="ma")
                x = box[0] - 10
        y += step
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "JPEG", quality=90)
    return True


def _text_image(path, kicker, title, lines):
    og = _img_mod()
    if not og:
        return False
    im, d = _canvas(og, kicker, "")
    f = og._font("Inter-Bold.otf", 60)
    words, cur, out = title.split(), "", []
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > 940 and cur:
            out.append(cur); cur = w
        else:
            cur = t
    out.append(cur)
    y = 340
    for ln in out[:6]:
        d.text((70, y), ln, font=f, fill=og.INK); y += 78
    y += 20
    for ln in lines:
        txt, fl = og._fit(d, ln, "Inter-Medium.otf", 36, 940, 24)
        d.text((70, y), txt, font=fl, fill=og.MUTED); y += 52
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "JPEG", quality=90)
    return True


# ---------------------------------------------------------------- mi esedékes
def _pick_rows(ms, featured):
    ms = sorted(ms, key=lambda m: (0 if m["id"] in featured else PRIO.get(m["comp"], 4), m["date"], m["id"]))
    return sorted(ms[:6], key=lambda m: (m["date"], m["id"]))


def _tags(ms):
    tags = ["#foci", "#GoalScoreLab"] + sorted({TAGS[m["comp"]] for m in ms if m["comp"] in TAGS})
    return " ".join(tags)


def _morning(now, matches, hist, featured, teams):
    today = now.date()
    ms = [m for m in matches if _loc(m["date"]).date() == today and m["status"] in ("SCHEDULED", "TIMED")]
    if not ms:
        return None
    rows = _pick_rows(ms, featured)
    lines = []
    for m in rows:
        p = hist.get(m["id"])
        bit = ""
        if p and not p.get("void"):
            k = {"1": "p_home", "X": "p_draw", "2": "p_away"}[p["pick"]]
            what = {"1": "hazai győzelem", "X": "döntetlen", "2": "vendéggyőzelem"}[p["pick"]]
            bit = f" · modell: {what} ({round(p[k] * 100)}%), {p['score']}"
        lines.append(f'{_loc(m["date"]):%H:%M} {m["home_name"]} – {m["away_name"]}{bit}')
    more = len(ms) - len(rows)
    cap = (f"⚽ Mai meccsek – {_hu_date(today)}\n\n" + "\n".join(lines) +
           (f"\n…és még {more} meccs." if more > 0 else "") +
           f"\n\nMinden meccs, esélyek és tabellák: {BASE_URL}\n\n{FOOT}\n{_tags(rows)}")
    return {"kind": "morning", "title": "Mai meccsek", "sub": _hu_date(today), "rows": [m["id"] for m in rows],
            "caption": cap, "link": BASE_URL + "/"}


def _evening(now, day, matches, hist, featured, teams, final):
    ms = [m for m in matches if _loc(m["date"]).date() == day]
    done = [m for m in ms if m["status"] == "FINISHED" and m["hg"] is not None]
    if not done or (not final and len(done) < len([m for m in ms if m["status"] not in ("POSTPONED", "CANCELLED")])):
        return None
    rows = _pick_rows(done, featured)
    lines, hit, n = [], 0, 0
    for m in rows:
        p = hist.get(m["id"])
        mark = ""
        if p and not p.get("void"):
            res = "1" if m["hg"] > m["ag"] else "X" if m["hg"] == m["ag"] else "2"
            n += 1; hit += p["pick"] == res
            mark = " ✅" if p["pick"] == res else " ❌"
        lines.append(f'{m["home_name"]} – {m["away_name"]} {m["hg"]}–{m["ag"]}{mark}')
    summ = f"\nA modell {n} meccsből {hit} kimenetelt talált el." if n else ""
    cap = (f"🌙 Ez történt ma – {_hu_date(day)}\n\n" + "\n".join(lines) + summ +
           f"\n\nBeszámolók és részletek: {BASE_URL}\n{_tags(rows)}")
    return {"kind": "evening", "title": "Ez történt ma", "sub": _hu_date(day), "rows": [m["id"] for m in rows],
            "caption": cap, "link": BASE_URL + "/"}


def due(now, matches, hist, featured, teams, news, arts, state):
    """Az esedékes posztok listája (kulcs → leírás). now: helyi (Europe/Budapest) idő."""
    posted = state.get("posted", {})
    out = {}
    h = now.hour + now.minute / 60
    if 9 <= h < 12:
        k = f"morning-{now.date()}"
        if k not in posted:
            it = _morning(now, matches, hist, featured, teams)
            if it:
                out[k] = it
    if h >= 23 or h < 3:
        day = now.date() if h >= 23 else now.date() - timedelta(days=1)
        k = f"evening-{day}"
        if k not in posted:
            it = _evening(now, day, matches, hist, featured, teams, final=(h < 3 and h >= 0.5))
            if it:
                out[k] = it
    if 8 <= h < 23.5:
        today_upsets = [k for k in posted if k.startswith("upset-") and posted[k].get("day") == str(now.date())]
        for n in news:
            if n.get("type") != "upset" or today_upsets or out.get("_u"):
                continue
            if now - _loc(n["date"]) > timedelta(hours=4):
                continue
            k = n["id"]
            if k in posted:
                continue
            ln = n.get("link") or {}
            url = BASE_URL + (f'/meccs/{ln["m"]}/' if ln.get("m") else "/")
            import re
            mt = re.match(r"(?:Meglepetés:\s*)?(.*?)\s*\((.*?)\)\.?\s*(.*)$", n["hu"])
            title, lines = (mt.group(1), [mt.group(2), mt.group(3)]) if mt else (n["hu"][:90], [])
            out[k] = {"kind": "upset", "kicker": "Meglepetés", "title": title,
                      "lines": [x for x in lines if x], "caption": f"😮 {n['hu']}\n\nRészletek: {url}\n\n{FOOT}\n#foci #meglepetés #GoalScoreLab",
                      "link": url, "match": int(ln["id"]) if ln.get("id") else None, "news": n["hu"]}
            out["_u"] = True
    out.pop("_u", None)
    if 10 <= h < 21:
        for a in arts:
            k = f"art-{a['slug']}"
            if a["date"] == str(now.date()) and k not in posted:
                url = f"{BASE_URL}/cikkek/{a['slug']}/"
                out[k] = {"kind": "article", "kicker": "Új cikk", "title": a["title_hu"], "lines": [a["desc_hu"][:90]],
                          "caption": f"📝 {a['title_hu']}\n\n{a['desc_hu']}\n\nOlvasd el: {url}\n\n{FOOT}\n#foci #GoalScoreLab",
                          "link": url, "match_slug": a.get("match")}
    return out


def _now():
    t = os.environ.get("SOCIAL_NOW")   # csak teszteléshez
    return datetime.fromisoformat(t).astimezone(TZ) if t else datetime.now(TZ)


def prepare(matches, teams, hist, featured, news, arts):
    """A run.py hívja. Esedékes posztok sorba állítása + a sorban állók képeinek (újra)rajzolása."""
    if not enabled():
        return 0
    now = _now()
    state = _load(STATE, {"posted": {}})
    queue = _load(QUEUE, {})
    today_n = sum(1 for v in state.get("posted", {}).values() if v.get("day") == str(now.date()))
    for k, it in due(now, matches, hist, featured, teams, news, arts, state).items():
        if k in queue or today_n + len(queue) >= DAILY_MAX:
            continue
        it.update({"created": now.isoformat(timespec="minutes"),
                   "expires": (now + timedelta(hours=4)).isoformat(timespec="minutes"), "tries": 0})
        queue[k] = it
    by_id = {m["id"]: m for m in matches}
    for k, it in list(queue.items()):
        if _loc(it["expires"]) < now:
            del queue[k]
            continue
        path = OUT / f"{k}.jpg"
        it["image"] = f"/social/{k}.jpg"
        ok = False
        try:
            if it["kind"] in ("morning", "evening"):
                rows = [(by_id[i], hist.get(i)) for i in it["rows"] if i in by_id]
                ok = rows and _rows_image(path, it["title"], it["sub"], rows, teams, it["kind"] == "evening")
            else:
                ok = _text_image(path, it["kicker"], it["title"], it.get("lines", []))
        except Exception as exc:  # a kép hibája ne állítsa meg a frissítést
            print("Posztkép hiba:", k, exc)
        if not ok:
            del queue[k]
            continue
        if it.get("match_slug") and not it.get("no_video"):
            _video(k, it, matches, hist, teams)
    _save(QUEUE, queue)
    return len(queue)


def _video(k, it, matches, hist, teams):
    """Hangos álló videó (Reels) a cikk meccséhez. Ha nem sikerül, a poszt a képpel megy ki."""
    import reels
    it.pop("video", None)
    if not reels.enabled():
        return
    m = next((x for x in matches if x.get("slug") == it["match_slug"]), None)
    if not m:
        it["no_video"] = True
        return
    try:
        info = reels.build(m, hist.get(m["id"]), matches, teams, OUT / f"{k}.mp4")
        it["video"] = f"/social/{k}.mp4"
        it["video_info"] = {"seconds": info["seconds"], "slides": info["slides"], "voice": info.get("voice")}
        print("Videó elkészült:", k, info["seconds"], "mp")
    except Exception as exc:  # a videó hibája ne állítsa meg a frissítést
        print("Videó kihagyva:", k, exc)
        it["video_error"] = str(exc)[:200]
        it["vtries"] = it.get("vtries", 0) + 1
        if it["vtries"] >= 2 or "elkezdődött" in str(exc) or "nincs előrejelzés" in str(exc):
            it["no_video"] = True


# ---------------------------------------------------------------- posztolás
def _call(method, path, params, timeout=40):
    data = urllib.parse.urlencode(params).encode() if method == "POST" else None
    url = f"{GRAPH}/{path}" + ("" if method == "POST" else "?" + urllib.parse.urlencode(params))
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"Graph {e.code}: {body.replace(TOKEN, '***') if TOKEN else body}") from None


def _accounts(state):
    """Oldal-azonosító, oldal-kulcs és Instagram-azonosító felderítése a megadott kulcsból."""
    tok = TOKEN
    try:
        acc = _call("GET", "me/accounts", {"fields": "id,name,access_token,instagram_business_account",
                                            "access_token": tok}).get("data") or []
    except RuntimeError:
        acc = []
    if acc:
        pg = next((a for a in acc if "goalscorelab" in a.get("name", "").lower()), acc[0])
        page_id, tok, ig = pg["id"], pg.get("access_token") or tok, (pg.get("instagram_business_account") or {}).get("id")
    else:
        me = _call("GET", "me", {"fields": "id,name,instagram_business_account", "access_token": tok})
        page_id, ig = me["id"], (me.get("instagram_business_account") or {}).get("id")
    state["page_id"], state["ig_id"] = page_id, ig
    return page_id, tok, ig


def _live(url):
    for _ in range(4):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "goalscorelab"})
            with urllib.request.urlopen(req, timeout=20) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(20)
    return False


def post():
    if not enabled():
        print("Közösségi posztolás kikapcsolva (nincs META_PAGE_TOKEN).")
        return
    queue = _load(QUEUE, {})
    if not queue:
        return
    state = _load(STATE, {"posted": {}})
    now = _now()
    try:
        page_id, tok, ig = (None, None, None) if DRY else _accounts(state)
    except Exception as exc:
        print("Meta-fiók nem érhető el:", exc)
        state["last_error"] = str(exc)[:300]
        _save(STATE, state)
        return
    for k, it in list(queue.items()):
        img = SITE + it["image"] + f"?t={int(time.time())}"
        if DRY:
            print("[próba]", k, SITE + it["video"] if it.get("video") else img, "\n", it["caption"])
            continue
        if it.get("video") and not it.get("no_video"):
            if _post_video(k, it, state, now, page_id, tok, ig):
                del queue[k]
            continue
        if not _live(SITE + it["image"]):
            it["tries"] = it.get("tries", 0) + 1
            print("A posztkép még nem érhető el:", k)
            continue
        rec = state["posted"].get(k, {"day": str(now.date())})
        try:
            if not rec.get("fb"):
                r = _call("POST", f"{page_id}/photos", {"url": img, "caption": it["caption"], "access_token": tok})
                rec["fb"] = r.get("post_id") or r.get("id")
            if ig and not rec.get("ig"):
                c = _call("POST", f"{ig}/media", {"image_url": img, "caption": it["caption"], "access_token": tok})
                for _ in range(10):
                    st = _call("GET", c["id"], {"fields": "status_code", "access_token": tok}).get("status_code")
                    if st == "FINISHED":
                        break
                    if st == "ERROR":
                        raise RuntimeError("Instagram nem tudta feldolgozni a képet")
                    time.sleep(6)
                rec["ig"] = _call("POST", f"{ig}/media_publish", {"creation_id": c["id"], "access_token": tok}).get("id")
            rec["at"] = now.isoformat(timespec="minutes")
            state["posted"][k] = rec
            del queue[k]
            print("Kiposztolva:", k, "FB" if rec.get("fb") else "", "IG" if rec.get("ig") else "")
        except Exception as exc:
            state["posted"].setdefault(k, rec) if rec.get("fb") else None
            it["tries"] = it.get("tries", 0) + 1
            state["last_error"] = f"{k}: {str(exc)[:300]}"
            print("Posztolási hiba:", k, exc)
            if it["tries"] >= 3:
                del queue[k]
    _finish(state, queue, now)


def _post_video(k, it, state, now, page_id, tok, ig):
    """Videós poszt: Facebook Reels + Instagram Reels. Igaz, ha mindkettő kiment.
    Két sikertelen próba után a poszt a képpel megy ki (no_video), hogy a cikk-poszt ne vesszen el."""
    url = SITE + it["video"]
    if not _live(url):
        it["vlive"] = it.get("vlive", 0) + 1
        print("A videó még nem érhető el:", k)
        if it["vlive"] >= 3:
            it["no_video"] = True
        return False
    rec = state["posted"].get(k, {"day": str(now.date())})
    try:
        if not rec.get("fb"):
            st = _call("POST", f"{page_id}/video_reels", {"upload_phase": "start", "access_token": tok})
            vid = st["video_id"]
            up = st.get("upload_url") or f"https://rupload.facebook.com/video-upload/{GRAPH.rsplit('/', 1)[-1]}/{vid}"
            req = urllib.request.Request(up, data=b"", method="POST",
                                         headers={"Authorization": f"OAuth {tok}", "file_url": url})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    json.load(r)
            except urllib.error.HTTPError as e:
                raise RuntimeError(f"FB feltöltés {e.code}: {e.read().decode('utf-8', 'replace')[:200]}") from None
            for _ in range(30):
                s = _call("GET", vid, {"fields": "status", "access_token": tok}).get("status") or {}
                ph = (s.get("uploading_phase") or {}).get("status")
                if ph == "complete":
                    break
                if ph == "error" or s.get("video_status") == "error":
                    raise RuntimeError(f"FB videó feldolgozási hiba: {json.dumps(s)[:200]}")
                time.sleep(5)
            _call("POST", f"{page_id}/video_reels", {"upload_phase": "finish", "video_id": vid,
                                                     "video_state": "PUBLISHED", "description": it["caption"],
                                                     "access_token": tok})
            rec["fb"] = vid
            rec["fb_video"] = True
            state["posted"][k] = rec
        if ig and not rec.get("ig"):
            c = _call("POST", f"{ig}/media", {"media_type": "REELS", "video_url": url, "caption": it["caption"],
                                              "share_to_feed": "true", "access_token": tok})
            for _ in range(40):
                st = _call("GET", c["id"], {"fields": "status_code,status", "access_token": tok})
                if st.get("status_code") == "FINISHED":
                    break
                if st.get("status_code") == "ERROR":
                    raise RuntimeError(f"Instagram nem tudta feldolgozni a videót: {st.get('status')}")
                time.sleep(10)
            else:
                raise RuntimeError("Instagram: a videó feldolgozása 6 perc alatt sem készült el")
            rec["ig"] = _call("POST", f"{ig}/media_publish", {"creation_id": c["id"], "access_token": tok}).get("id")
            rec["ig_video"] = True
        rec["at"] = now.isoformat(timespec="minutes")
        if it.get("video_info"):
            rec["video_info"] = it["video_info"]   # a hangmérés megmarad a state-ben (ellenőrzéshez)
        state["posted"][k] = rec
        print("Videó kiposztolva:", k, "FB" if rec.get("fb") else "", "IG" if rec.get("ig") else "")
        return True
    except Exception as exc:
        if rec.get("fb"):
            state["posted"][k] = rec
        it["vtries"] = it.get("vtries", 0) + 1
        state["last_error"] = f"{k} (videó): {str(exc)[:300]}"
        print("Videó-posztolási hiba:", k, exc)
        if it["vtries"] >= 2:
            it["no_video"] = True   # következő futás: a megmaradt helyre képpel
        return False


def _finish(state, queue, now):
    # régi bejegyzések törlése (60 nap)
    lim = str((now - timedelta(days=60)).date())
    state["posted"] = {k: v for k, v in state["posted"].items() if v.get("day", "9999") >= lim}
    _save(STATE, state)
    _save(QUEUE, queue)

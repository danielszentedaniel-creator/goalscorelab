"""Hangos, álló videó (Instagram/Facebook Reels) a saját cikkek meccseihez.

A social.py hívja, ha egy „Új cikk” poszt esedékes, és a cikkhez meccs tartozik (`meccs:` sor).
- 5–6 kép 1080×1920-ban (cím, modell-esélyek, tabella, forma, góllövők vagy egymás elleni meccsek, zárókép),
- magyar hangalámondás az Azure Speech szolgáltatással (GitHub Secrets: AZURE_SPEECH_KEY, AZURE_SPEECH_REGION),
- halk háttérzene (media/hatter.m4a, saját készítésű, tools/make_music.py),
- összevágás ffmpeg-gel (a gépen lévő, vagy az imageio-ffmpeg csomagé).
A kész videó a docs/social/<kulcs>.mp4 helyre kerül (a repóba nem, a Pagesre igen).
Kulcs nélkül nem készül videó: ilyenkor a poszt a megszokott képpel megy ki.

Kiejtés: data/kiejtes.json („csapatnevek”: kimondott csapatnév; „kiejtes”: szó → kimondott alak).
Teszteléshez (csak helyben): REELS_SILENT=1 – hang nélküli videó, Azure-kulcs nélkül.
"""
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
import wave
from array import array
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from config import DATA_DIR, ROOT

KEY = os.environ.get("AZURE_SPEECH_KEY", "").strip()
REGION = os.environ.get("AZURE_SPEECH_REGION", "").strip() or "westeurope"
VOICE = os.environ.get("AZURE_SPEECH_VOICE", "").strip() or "hu-HU-NoemiNeural"
SILENT = os.environ.get("REELS_SILENT") == "1"
TZ = ZoneInfo("Europe/Budapest")
W, H = 1080, 1920
FPS = 30
FADE = 0.4            # áttűnés két kép között (mp)
LEAD = 0.25           # a hang ennyivel a kép után indul
GAP = 0.55            # szünet a mondat után, mielőtt jön a következő kép
MUSIC = ROOT / "media" / "hatter.m4a"
MUSIC_VOL = 0.12      # zene alapszint; beszéd alatt ennél is halkabb (sidechain-lehalkítás)
VOICE_PEAK = 0.89     # a beszéd csúcsa normalizálás után (kb. -1 dBFS)
VOICE_MAX_GAIN = 40.0 # ennél jobban nem erősítünk (a néma hangból ne legyen zaj)
SILENT_RMS_DB = -50.0 # ennél halkabb mondat = néma, nem posztolunk vele videót
LEX = DATA_DIR / "kiejtes.json"
FOOT = "Statisztikai előrejelzés, nem fogadási tanács."
COMP = {"PL": "Premier League", "CL": "Bajnokok Ligája", "PD": "La Liga", "SA": "Serie A", "BL1": "Bundesliga",
        "FL1": "Ligue 1", "NB1": "NB I"}
COMP_SAY = {"NB1": "az NB I-ben", "PL": "a Premier League-ben", "CL": "a Bajnokok Ligájában", "PD": "a La Ligában",
            "SA": "a Serie A-ban", "BL1": "a Bundesligában", "FL1": "a Ligue 1-ben"}
DAYS = ["hétfőn", "kedden", "szerdán", "csütörtökön", "pénteken", "szombaton", "vasárnap"]
HU_MONTH = ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.", "nov.", "dec."]
NUM = ["nulla", "egy", "kettő", "három", "négy", "öt", "hat", "hét", "nyolc", "kilenc", "tíz"]
NUM_A = ["nulla", "egy", "két", "három", "négy", "öt", "hat", "hét", "nyolc", "kilenc", "tíz"]   # jelzőként
ORD = ["", "első", "második", "harmadik", "negyedik", "ötödik", "hatodik", "hetedik", "nyolcadik", "kilencedik",
       "tizedik", "tizenegyedik", "tizenkettedik", "tizenharmadik", "tizennegyedik", "tizenötödik", "tizenhatodik",
       "tizenhetedik", "tizennyolcadik", "tizenkilencedik", "huszadik"]
VOWELS = "aáeéiíoóöőuúüű"


def enabled():
    return bool(KEY) or SILENT


def _lex():
    try:
        d = json.loads(LEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return d.get("csapatnevek") or {}, d.get("kiejtes") or {}


def _ffmpeg():
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _loc(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)


def _n(x, attr=True):
    lst = NUM_A if attr else NUM
    return lst[x] if 0 <= x < len(lst) else str(x)


# ---------------------------------------------------------------- adatok
class Ctx:
    def __init__(self, m, p, matches, teams):
        self.m, self.p, self.teams = m, p, teams
        spoken, _ = _lex()
        self.say = {s: spoken.get(m[f"{s}_name"], m[f"{s}_name"]) for s in ("home", "away")}
        self.name = {s: m[f"{s}_name"] for s in ("home", "away")}
        self.id = {s: m[s] for s in ("home", "away")}
        self.matches = matches

    def art(self, side, cap=False):
        """A/az + kimondott csapatnév."""
        nm = self.say[side]
        a = "az" if nm[:1].lower() in VOWELS else "a"
        return f"{a.capitalize() if cap else a} {nm}"


def _form(ctx, side):
    tid, before = ctx.id[side], ctx.m["date"]
    ms = [x for x in ctx.matches if x["status"] == "FINISHED" and x.get("hg") is not None and x["date"] < before
          and tid in (x["home"], x["away"]) and x["comp"] == ctx.m["comp"]]
    ms = sorted(ms, key=lambda x: x["date"])[-5:]
    out = []
    for x in ms:
        gf, ga = (x["hg"], x["ag"]) if x["home"] == tid else (x["ag"], x["hg"])
        opp = x["away_name"] if x["home"] == tid else x["home_name"]
        out.append(("W" if gf > ga else "D" if gf == ga else "L", gf, ga, opp, x["home"] == tid))
    return out


def _h2h(ctx):
    a, b = ctx.id["home"], ctx.id["away"]
    ms = [x for x in ctx.matches if x["status"] == "FINISHED" and x.get("hg") is not None and x["date"] < ctx.m["date"]
          and {x["home"], x["away"]} == {a, b}]
    return sorted(ms, key=lambda x: x["date"])[-5:]


def _table(ctx):
    try:
        groups = json.loads((DATA_DIR / f"standings_{ctx.m['comp']}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    for g in groups:
        if g.get("type", "TOTAL") != "TOTAL":
            continue
        rows = g.get("table") or []
        ids = [r["team"]["id"] for r in rows]
        if ctx.id["home"] in ids and ctx.id["away"] in ids:
            return rows
    return []


def _scorers(ctx):
    try:
        data = json.loads((DATA_DIR / f"scorers_{ctx.m['comp']}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for sc in data:
        tid = (sc.get("team") or {}).get("id")
        for side in ("home", "away"):
            if tid == ctx.id[side] and side not in out and (sc.get("player") or {}).get("name"):
                out[side] = (sc["player"]["name"], sc.get("goals") or 0)
    return out if len(out) == 2 else {}


# ---------------------------------------------------------------- forgatókönyv (kép + szöveg)
def script(ctx):
    """[(képtípus, adatok, kimondott szöveg)]"""
    m, p = ctx.m, ctx.p
    loc = _loc(m["date"])
    diff = (loc.date() - datetime.now(TZ).date()).days
    tm = f"{loc.hour} óra {loc.minute}-kor" if loc.minute else f"{loc.hour} órakor"
    when = {0: "Ma", 1: "Holnap"}.get(diff) or (DAYS[loc.weekday()].capitalize() if diff < 7 else "")
    lead = f"{when} {tm}" if when else "Következik"
    out = [("title", {}, f"{lead} {ctx.say['home']} – {ctx.say['away']} {COMP_SAY.get(m['comp'], '')}. "
                         f"Mit mutatnak a számok?")]
    ph, pd, pa = (round(p[k] * 100) for k in ("p_home", "p_draw", "p_away"))
    hg, ag = (int(x) for x in p["score"].split("-"))
    out.append(("probs", {"p": (ph, pd, pa), "score": p["score"]},
                f"Modellünk szerint {ctx.say['home']}-győzelem: {ph} százalék. Döntetlen: {pd} százalék. "
                f"{ctx.say['away']}-győzelem: {pa} százalék. Legvalószínűbb eredmény: {_n(hg, False)}–{_n(ag, False)}."))
    rows = _table(ctx)
    if rows:
        pos = {r["team"]["id"]: r for r in rows}
        rh, ra = pos[ctx.id["home"]], pos[ctx.id["away"]]
        bits = []
        for side, r in sorted((("home", rh), ("away", ra)), key=lambda t: t[1]["position"]):
            o = ORD[r["position"]] if r["position"] < len(ORD) else f"{r['position']}."
            bits.append(f"{ctx.art(side, cap=True)} {o}, {r['points']} ponttal.")
        out.append(("table", {"rows": rows}, "A tabellán " + bits[0][0].lower() + bits[0][1:] + " " + bits[1]))
    fh, fa = _form(ctx, "home"), _form(ctx, "away")
    if len(fh) >= 3 and len(fa) >= 3:
        def desc(side, f):
            w, d, l = (sum(1 for x in f if x[0] == k) for k in "WDL")
            parts = [f"{_n(w)} győzelem"] if w else []
            if d:
                parts.append(f"{_n(d)} döntetlen")
            if l:
                parts.append(f"{_n(l)} vereség")
            lst = ", ".join(parts)
            return f"{ctx.art(side, cap=True)} utolsó {_n(len(f))} bajnokija: {lst}."
        out.append(("form", {"home": fh, "away": fa}, desc("home", fh) + " " + desc("away", fa)))
    sc = _scorers(ctx)
    hh = _h2h(ctx)
    if sc:
        out.append(("scorers", {"sc": sc},
                    f"{ctx.art('home', cap=True)} legjobb góllövője {sc['home'][0]}, {sc['home'][1]} góllal. "
                    f"{ctx.art('away', cap=True)} legjobbja {sc['away'][0]}, {sc['away'][1]} góllal."))
    elif len(hh) >= 2:
        a = ctx.id["home"]
        wh = sum(1 for x in hh if (x["hg"] > x["ag"] and x["home"] == a) or (x["ag"] > x["hg"] and x["away"] == a))
        dr = sum(1 for x in hh if x["hg"] == x["ag"])
        wa = len(hh) - wh - dr
        parts = []
        if wh:
            parts.append(f"{_n(wh)} {ctx.say['home']}-győzelem")
        if dr:
            parts.append(f"{_n(dr)} döntetlen")
        if wa:
            parts.append(f"{_n(wa)} {ctx.say['away']}-győzelem")
        lst = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " és " + parts[-1]
        out.append(("h2h", {"ms": hh}, f"Az utolsó {_n(len(hh))} egymás elleni meccs: {lst}."))
    out.append(("end", {}, "Részletek a goalscorelab.com oldalon. Statisztikai előrejelzés, nem fogadási tanács."))
    return out


# ---------------------------------------------------------------- képek
def _og():
    import og_images as og
    return og if og.AVAILABLE else None


def _base(og, kicker, idx, total):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (W, H), og.BG)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 150, W - 40, H - 300), radius=40, fill=og.PANEL, outline=og.LINE, width=2)
    logo = og._get_logo()
    if logo:
        im.paste(logo, (80, 190), logo)
    d.text((80, 330), kicker.upper(), font=og._font("Inter-Bold.otf", 38), fill=og.PITCH)
    # haladásjelző pöttyök
    x0 = W - 80 - (total * 30)
    for i in range(total):
        d.rounded_rectangle((x0 + i * 30, 218, x0 + i * 30 + 18, 236), radius=9,
                            fill=og.PITCH if i <= idx else og.LINE)
    return im, d


def _badge(og, d, x, y, tm, size):
    b = (tm or {}).get("badge")
    if not b:
        return
    d.rounded_rectangle((x, y, x + size, y + size), radius=size // 4, fill=b[1])
    d.text((x + size / 2, y + size / 2), b[0], font=og._font("Inter-Bold.otf", int(size * (0.3 if len(b[0]) > 2 else 0.36))),
           fill=b[2], anchor="mm")


def _wrap(d, text, font, maxw):
    words, cur, out = text.split(), "", []
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) > maxw and cur:
            out.append(cur); cur = w
        else:
            cur = t
    out.append(cur)
    return out


def _slide(og, kind, data, ctx, idx, total, path):
    m = ctx.m
    loc = _loc(m["date"])
    F = og._font
    kick = {"title": "Meccs-előzetes", "probs": "Modellünk esélyei", "table": "Tabella", "form": "Forma",
            "scorers": "Góllövők", "h2h": "Egymás ellen", "end": "GoalScoreLab"}[kind]
    im, d = _base(og, kick, idx, total)
    cx = W // 2
    if kind == "title":
        d.text((80, 400), f"{COMP.get(m['comp'], m['comp'])} · {HU_MONTH[loc.month - 1]} {loc.day}. {loc:%H:%M}",
               font=F("Inter-Medium.otf", 40), fill=og.MUTED)
        y = 560
        for side in ("home", "away"):
            _badge(og, d, cx - 90, y, ctx.teams.get(ctx.id[side]), 180)
            nm, f = og._fit(d, ctx.name[side], "Inter-Bold.otf", 92, W - 200, 50)
            d.text((cx, y + 250), nm, font=f, fill=og.INK, anchor="mm")
            if side == "home":
                d.text((cx, y + 390), "–", font=F("Inter-Bold.otf", 80), fill=og.MUTED, anchor="mm")
            y += 520
    elif kind == "probs":
        ph, pd, pa = data["p"]
        labels = [(ctx.name["home"], ph, og.C1), ("Döntetlen", pd, og.CX), (ctx.name["away"], pa, og.C2)]
        y = 470
        for lab, val, col in labels:
            nm, f = og._fit(d, lab, "Inter-Bold.otf", 50, 640, 30)
            d.text((90, y), nm, font=f, fill=og.INK)
            d.text((W - 90, y - 18), f"{val}%", font=F("Inter-Bold.otf", 96), fill=col, anchor="ra")
            d.rounded_rectangle((90, y + 110, W - 90, y + 150), radius=20, fill=og.LINE)
            d.rounded_rectangle((90, y + 110, 90 + max(40, (W - 180) * val / 100), y + 150), radius=20, fill=col)
            y += 260
        d.text((cx, y + 60), "Legvalószínűbb eredmény", font=F("Inter-Medium.otf", 40), fill=og.MUTED, anchor="mm")
        d.text((cx, y + 160), data["score"].replace("-", "–"), font=F("Inter-Bold.otf", 120), fill=og.INK, anchor="mm")
    elif kind == "table":
        rows = data["rows"]
        mine = [i for i, r in enumerate(rows) if r["team"]["id"] in ctx.id.values()]
        lo = max(0, min(min(mine), len(rows) - 8))
        hi = max(max(mine) + 1, lo + 8)
        if hi - lo > 8:  # a két csapat messze van: első 3 + a két csapat környéke
            pick = sorted(set(list(range(0, 3)) + [j for i in mine for j in (i - 1, i, i + 1) if 0 <= j < len(rows)]))[:9]
        else:
            pick = list(range(lo, min(hi, len(rows))))
        y = 440
        d.text((W - 90, y), "Pont", font=F("Inter-Medium.otf", 34), fill=og.MUTED, anchor="ra")
        d.text((W - 260, y), "M", font=F("Inter-Medium.otf", 34), fill=og.MUTED, anchor="ra")
        y += 70
        prev = None
        for i in pick:
            if prev is not None and i != prev + 1:
                d.text((cx, y + 20), "···", font=F("Inter-Bold.otf", 40), fill=og.MUTED, anchor="mm"); y += 70
            r = rows[i]
            hl = r["team"]["id"] in ctx.id.values()
            if hl:
                d.rounded_rectangle((70, y - 12, W - 70, y + 92), radius=18, fill=og.LINE)
            t = ctx.teams.get(r["team"]["id"]) or {}
            nm = t.get("name") or r["team"].get("shortName") or r["team"]["name"]
            d.text((100, y + 40), f"{r['position']}.", font=F("Inter-Bold.otf", 44), fill=og.MUTED, anchor="lm")
            _badge(og, d, 190, y + 8, t, 64)
            nm, f = og._fit(d, nm, "Inter-Bold.otf" if hl else "Inter-Medium.otf", 46, 480, 30)
            d.text((275, y + 40), nm, font=f, fill=og.INK, anchor="lm")
            d.text((W - 260, y + 40), str(r["playedGames"]), font=F("Inter-Medium.otf", 44), fill=og.MUTED, anchor="rm")
            d.text((W - 90, y + 40), str(r["points"]), font=F("Inter-Bold.otf", 50), fill=og.INK, anchor="rm")
            y += 112
            prev = i
    elif kind == "form":
        y = 450
        col = {"W": og.PITCH, "D": og.CX, "L": (229, 103, 94)}
        let = {"W": "Gy", "D": "D", "L": "V"}
        for side in ("home", "away"):
            _badge(og, d, 90, y, ctx.teams.get(ctx.id[side]), 90)
            nm, f = og._fit(d, ctx.name[side], "Inter-Bold.otf", 60, W - 320, 36)
            d.text((210, y + 45), nm, font=f, fill=og.INK, anchor="lm")
            y += 110
            for r, gf, ga, opp, home in data[side][::-1]:
                d.rounded_rectangle((90, y, 160, y + 60), radius=14, fill=col[r])
                d.text((125, y + 30), let[r], font=F("Inter-Bold.otf", 32), fill=og.BG, anchor="mm")
                on, f2 = og._fit(d, ("" if home else "@ ") + opp, "Inter-Medium.otf", 38, 600, 26)
                d.text((190, y + 30), on, font=f2, fill=og.INK, anchor="lm")
                d.text((W - 90, y + 30), f"{gf}–{ga}", font=F("Inter-Bold.otf", 42), fill=og.INK, anchor="rm")
                y += 74
            y += 36
        d.text((90, y + 4), "Gy = győzelem · D = döntetlen · V = vereség · @ = idegenben", font=F("Inter-Medium.otf", 30), fill=og.MUTED)
    elif kind == "scorers":
        y = 520
        for side in ("home", "away"):
            name, goals = data["sc"][side]
            _badge(og, d, cx - 70, y, ctx.teams.get(ctx.id[side]), 140)
            d.text((cx, y + 190), ctx.name[side], font=F("Inter-Medium.otf", 40), fill=og.MUTED, anchor="mm")
            nm, f = og._fit(d, name, "Inter-Bold.otf", 76, W - 200, 40)
            d.text((cx, y + 280), nm, font=f, fill=og.INK, anchor="mm")
            d.text((cx, y + 380), f"{goals} gól", font=F("Inter-Bold.otf", 64), fill=og.PITCH, anchor="mm")
            y += 560
    elif kind == "h2h":
        y = 470
        for x in data["ms"][::-1]:
            dl = _loc(x["date"])
            d.text((90, y), f"{dl.year}. {HU_MONTH[dl.month - 1]} {dl.day}.", font=F("Inter-Medium.otf", 34), fill=og.MUTED)
            line = f"{x['home_name']}  {x['hg']}–{x['ag']}  {x['away_name']}"
            ln, f = og._fit(d, line, "Inter-Bold.otf", 52, W - 180, 30)
            d.text((90, y + 50), ln, font=f, fill=og.INK)
            y += 170
    else:  # end
        f = F("Inter-Bold.otf", 84)
        y = 560
        for ln in _wrap(d, "A teljes elemzés:", f, W - 180):
            d.text((cx, y), ln, font=f, fill=og.INK, anchor="mm"); y += 110
        d.text((cx, y + 40), "goalscorelab.com", font=F("Inter-Bold.otf", 92), fill=og.PITCH, anchor="mm")
        y += 260
        for ln in _wrap(d, "Esélyek, tabellák, formagörbék és meccsbeszámolók minden meccshez.",
                        F("Inter-Medium.otf", 44), W - 220):
            d.text((cx, y), ln, font=F("Inter-Medium.otf", 44), fill=og.MUTED, anchor="mm"); y += 64
    d.text((cx, H - 350), FOOT, font=F("Inter-Medium.otf", 30), fill=og.MUTED, anchor="mm")
    im.save(path, "PNG")


# ---------------------------------------------------------------- hang
def ssml(text):
    _, pron = _lex()
    t = escape(text)
    keys = sorted((k for k in pron if k), key=len, reverse=True)
    if keys:
        rx = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(escape(k)) for k in keys) + r")(?!\w)")
        byesc = {escape(k): v for k, v in pron.items()}
        t = rx.sub(lambda mt: f'<sub alias="{escape(byesc[mt.group(0)], {chr(34): "&quot;"})}">{mt.group(0)}</sub>', t)
    return (f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='hu-HU'><voice name='{escape(VOICE)}'>"
            f"<prosody rate='+6%'>{t}</prosody></voice></speak>")


def _level(pcm):
    """Csúcs- és átlagos hangerő (dBFS) 16 bites mono PCM-ből."""
    a = array("h")
    a.frombytes(pcm[: len(pcm) // 2 * 2])
    if not a:
        return -120.0, -120.0, 0
    pk = max(abs(min(a)), abs(max(a)))
    step = max(1, len(a) // 200000)          # mintavétel a gyorsaságért
    sm = sum(x * x for x in a[::step]) / len(a[::step])
    db = lambda v: round(20 * math.log10(v / 32768), 1) if v > 0 else -120.0
    return db(pk), db(math.sqrt(sm)), pk


def _gain(pcm, g):
    a = array("h")
    a.frombytes(pcm[: len(pcm) // 2 * 2])
    for i, x in enumerate(a):
        a[i] = max(-32767, min(32767, int(x * g)))
    return a.tobytes()


def tts(text, path):
    """Egy mondatcsoport felolvasása nyers PCM-be (48 kHz, 16 bit, mono), hangerő-ellenőrzéssel és normalizálással.
    Visszaad: (hossz mp-ben, mérési adatok). Néma vagy hibás hang esetén kivételt dob (a poszt akkor képpel megy)."""
    sr = 48000
    if SILENT:
        n = int(sr * max(2.5, len(text) / 16.0))
        path.write_bytes(b"\0\0" * n)
        return n / sr, {"silent_test": True}
    url = f"https://{REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
    req = urllib.request.Request(url, data=ssml(text).encode("utf-8"), method="POST", headers={
        "Ocp-Apim-Subscription-Key": KEY, "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "raw-48khz-16bit-mono-pcm", "User-Agent": "goalscorelab"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            pcm, ctype = r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Azure Speech {e.code}: {e.read().decode('utf-8', 'replace')[:200]}") from None
    if pcm[:4] == b"RIFF":                    # ha mégis fejléces WAV jönne: a fejléc levágása
        j = pcm.find(b"data")
        pcm = pcm[j + 8:] if j >= 0 else pcm[44:]
    peak_db, rms_db, pk = _level(pcm)
    info = {"bytes": len(pcm), "sec": round(len(pcm) / 2 / sr, 2), "type": ctype[:40], "peak_db": peak_db,
            "rms_db": rms_db}
    if len(pcm) < sr:                         # fél mp-nél rövidebb: hibás válasz
        raise RuntimeError(f"Azure Speech: túl rövid hang ({info})")
    if rms_db < SILENT_RMS_DB:
        raise RuntimeError(f"Azure Speech: néma hang ({info})")
    g = min(VOICE_MAX_GAIN, VOICE_PEAK * 32767 / pk)
    if abs(g - 1) > 0.05:
        pcm = _gain(pcm, g)
    info["gain"] = round(g, 2)
    path.write_bytes(pcm)
    return len(pcm) / 2 / sr, info


def _voice_track(parts, starts, total, path):
    """A mondatok egy sávba, a képek kezdéséhez igazítva."""
    sr = 48000
    buf = bytearray(b"\0\0" * int(total * sr))
    for raw, st in zip(parts, starts):
        fr = raw.read_bytes()
        i = int((st + LEAD) * sr) * 2
        fr = fr[: max(0, len(buf) - i)]
        buf[i:i + len(fr)] = fr
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(bytes(buf))
    return _level(bytes(buf))[:2]


# ---------------------------------------------------------------- összeállítás
def build(match, pred, matches, teams, out_path):
    """Elkészíti a videót. Igaz, ha sikerült. Hiba esetén kivételt dob (a hívó kezeli)."""
    og = _og()
    ff = _ffmpeg()
    if not og or not ff:
        raise RuntimeError("hiányzik a Pillow vagy az ffmpeg")
    if not pred or pred.get("void") or not pred.get("score"):
        raise RuntimeError("nincs előrejelzés a meccshez")
    if match["status"] not in ("SCHEDULED", "TIMED") or _loc(match["date"]) <= datetime.now(TZ):
        raise RuntimeError("a meccs már elkezdődött (videó csak előzeteshez készül)")
    ctx = Ctx(match, pred, matches, teams)
    sc = script(ctx)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        imgs, wavs, durs, levels = [], [], [], []
        for i, (kind, data, text) in enumerate(sc):
            img = td / f"s{i}.png"
            _slide(og, kind, data, ctx, i, len(sc), img)
            wav = td / f"v{i}.pcm"
            ln, lv = tts(text, wav)
            levels.append(lv)
            imgs.append(img); wavs.append(wav); durs.append(round(LEAD + ln + GAP, 2))
        durs[-1] += 1.2   # a zárókép kicsit tovább marad
        starts = [sum(durs[:i]) for i in range(len(durs))]
        total = sum(durs) + FADE
        voice = td / "voice.wav"
        vpk, vrms = _voice_track(wavs, starts, total, voice)
        if not SILENT and vrms < SILENT_RMS_DB:
            raise RuntimeError(f"a beszédsáv néma (csúcs {vpk} dB, átlag {vrms} dB)")
        cmd = [ff, "-y", "-loglevel", "error"]
        for img, dur in zip(imgs, durs):
            cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur + FADE:.2f}", "-i", str(img)]
        cmd += ["-i", str(voice)]
        have_music = MUSIC.exists()
        if have_music:
            cmd += ["-stream_loop", "-1", "-i", str(MUSIC)]
        n = len(imgs)
        fc, last = [], "0:v"
        for i in range(1, n):
            lab = f"x{i}"
            fc.append(f"[{last}][{i}:v]xfade=transition=fade:duration={FADE}:offset={starts[i]:.2f}[{lab}]")
            last = lab
        fc.append(f"[{last}]format=yuv420p,setsar=1[vout]")
        if have_music:
            fc.append(f"[{n + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={MUSIC_VOL},"
                      f"afade=t=out:st={max(0, total - 1.5):.2f}:d=1.5[mus]")
            fc.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[vo][sc]")
            fc.append("[mus][sc]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=350[duck]")
            fc.append("[vo][duck]amix=inputs=2:duration=first:normalize=0[aout]")
        else:
            fc.append(f"[{n}:a]aformat=channel_layouts=stereo[aout]")
        cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.2f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-profile:v", "high", "-r", str(FPS),
                "-g", str(FPS * 2), "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart", str(out_path)]
        out_path.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not out_path.exists():
            raise RuntimeError("ffmpeg: " + (r.stderr or "")[-300:])
    return {"seconds": round(total, 1), "slides": [k for k, _, _ in sc], "text": " ".join(t for _, _, t in sc),
            "voice": {"peak_db": vpk, "rms_db": vrms, "parts": levels}}

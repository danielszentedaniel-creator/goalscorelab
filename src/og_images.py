"""Megosztási képek (1200×630) a meccsoldalakhoz: csapatok, időpont vagy eredmény, esélysáv.

A képeket minden futás újra elkészíti a docs/og/ mappába, de a repóba nem kerülnek be
(a workflow kihagyja őket a mentésből), így nem hízik tőlük a repó. Ha a Pillow nincs
telepítve, a modul csendben kimarad, és az oldalak az általános megosztási képet használják.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

from config import ROOT

W, H = 1200, 630
BG, PANEL, LINE = (13, 20, 17), (22, 32, 27), (39, 56, 48)
INK, MUTED, PITCH = (238, 243, 239), (143, 166, 154), (92, 196, 0)
C1, CX, C2 = (92, 196, 0), (201, 180, 88), (90, 169, 230)
TZ = ZoneInfo("Europe/Budapest")
FONT_DIR = ROOT / "fonts"
COMP_NEUTRAL = {"PL": "Premier League", "CL": "Champions League", "PD": "La Liga", "SA": "Serie A",
                "BL1": "Bundesliga", "FL1": "Ligue 1", "NB1": "NB I"}

try:
    from PIL import Image, ImageDraw, ImageFont
    AVAILABLE = (FONT_DIR / "Inter-Bold.otf").exists()
except ImportError:  # Pillow nélkül nincs egyedi kép
    AVAILABLE = False

_cache = {}


def _font(name, size):
    k = (name, size)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(str(FONT_DIR / name), size)
    return _cache[k]


def _fit(draw, text, name, size, max_w, min_size=34):
    while size > min_size and draw.textlength(text, font=_font(name, size)) > max_w:
        size -= 2
    f = _font(name, size)
    if draw.textlength(text, font=f) > max_w:  # még mindig hosszú: rövidítés
        while text and draw.textlength(text + "…", font=f) > max_w:
            text = text[:-1]
        text = text.rstrip() + "…"
    return text, f


_logo = None


def _get_logo():
    global _logo
    if _logo is None:
        p = ROOT / "static" / "assets" / "logo-dark.png"
        if p.exists():
            im = Image.open(p).convert("RGBA")
            h = 84
            _logo = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
        else:
            _logo = False
    return _logo


def render(m, pred, out_path, featured=False):
    """Egy meccs megosztási képe. m: normalizált meccs, pred: befagyasztott előrejelzés vagy None."""
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 40, W - 40, H - 40), radius=28, fill=PANEL, outline=LINE, width=2)
    logo = _get_logo()
    if logo:
        im.paste(logo, (72, 64), logo)
    dt = datetime.fromisoformat(m["date"].replace("Z", "+00:00")).astimezone(TZ)
    top = f'{COMP_NEUTRAL.get(m["comp"], m["comp"])} · {dt:%Y.%m.%d.}'
    f_top = _font("Inter-Medium.otf", 30)
    d.text((W - 80, 92), top, font=f_top, fill=MUTED, anchor="ra")
    if featured:
        d.text((80, 150), "★", font=_font("Inter-Bold.otf", 30), fill=PITCH)

    fin = m["status"] == "FINISHED" and m["hg"] is not None
    centre = f'{m["hg"]}–{m["ag"]}' if fin else f"{dt:%H:%M}"
    f_c = _font("Inter-Bold.otf", 104 if fin else 84)
    cw = d.textlength(centre, font=f_c)
    cy = 268
    d.text((W / 2, cy), centre, font=f_c, fill=INK if fin else PITCH, anchor="mm")
    side_w = (W - 160 - cw - 80) / 2
    hn, fh = _fit(d, m["home_name"], "Inter-Bold.otf", 60, side_w)
    an, fa = _fit(d, m["away_name"], "Inter-Bold.otf", 60, side_w)
    d.text((80, cy), hn, font=fh, fill=INK, anchor="lm")
    d.text((W - 80, cy), an, font=fa, fill=INK, anchor="rm")

    if pred and not pred.get("void"):
        ps = [pred["p_home"], pred["p_draw"], pred["p_away"]]
        x0, x1, y0, y1 = 80, W - 80, 400, 470
        total = x1 - x0
        widths = [round(total * p) for p in ps]
        widths[2] = total - widths[0] - widths[1]
        x = x0
        pick = {"1": 0, "X": 1, "2": 2}.get(pred.get("pick"), -1)
        for k, (wd, col, lab) in enumerate(zip(widths, (C1, CX, C2), ("1", "X", "2"))):
            r = (x, y0, x + wd, y1)
            d.rectangle(r, fill=col)
            if k == pick:
                d.rectangle(r, outline=INK, width=4)
            pct = f"{round(ps[k] * 100)}%"
            if wd > 90:
                d.text((x + wd / 2, (y0 + y1) / 2), pct, font=_font("Inter-Bold.otf", 34), fill=BG, anchor="mm")
            d.text((x + wd / 2, y1 + 32), lab, font=_font("Inter-Bold.otf", 28), fill=MUTED, anchor="mm")
            x += wd
        # lekerekített sarkok a sáv két végén
        mask = Image.new("L", (total, y1 - y0), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, total - 1, y1 - y0 - 1), radius=16, fill=255)
        bar = im.crop((x0, y0, x1, y1))
        bg = Image.new("RGB", bar.size, PANEL)
        im.paste(Image.composite(bar, bg, mask), (x0, y0))
    d.text((W - 80, 548), "goalscorelab.com", font=_font("Inter-Medium.otf", 28), fill=MUTED, anchor="rs")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, "PNG", optimize=True)

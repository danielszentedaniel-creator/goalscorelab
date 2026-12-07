"""Csapatmonogramok (a hivatalos címerek helyett): rövidítés + a klub színei.

A rövidítés a football-data.org „tla” mezője (pl. ARS), a szín a klub hivatalos színeiből
(„clubColors”, pl. „Red / White”) jön. Ahol ez nincs meg, kézi beállítás vagy a csapatnévből
számolt, mindig ugyanaz a szín.
"""
import hashlib
import unicodedata

COLOR_NAMES = {
    "red": "#d7192d", "white": "#f4f4f4", "blue": "#1f5fbf", "navy blue": "#132257", "navy": "#132257",
    "dark blue": "#16306b", "royal blue": "#2350b8", "sky blue": "#6cabdd", "light blue": "#6cabdd",
    "black": "#161616", "yellow": "#f5d000", "gold": "#c9a227", "green": "#1d8a3f", "dark green": "#145c2c",
    "orange": "#f07d00", "purple": "#5b2d8a", "violet": "#5b2d8a", "claret": "#7a1f3d", "maroon": "#6d1a2b",
    "burgundy": "#7a1f3d", "grey": "#8a8f94", "gray": "#8a8f94", "silver": "#a8adb3", "amber": "#f5a300",
    "brown": "#6b4423", "pink": "#e05a9a", "turquoise": "#1aa6a6", "cyan": "#1aa6a6", "teal": "#11817f",
}

# Kézi beállítások (ahol az adatforrás nem adja meg): név -> (rövidítés, háttér, betű)
MANUAL = {
    "Ferencváros": ("FTC", "#1d8a3f", "#ffffff"),
    "Újpest": ("UTE", "#5b2d8a", "#ffffff"),
    "Debrecen": ("DVS", "#c8102e", "#ffffff"),
    "Honvéd": ("HON", "#c8102e", "#ffffff"),
    "MTK": ("MTK", "#1f5fbf", "#ffffff"),
    "Vasas": ("VAS", "#c8102e", "#ffffff"),
    "ZTE": ("ZTE", "#1f5fbf", "#ffffff"),
    "Győri ETO": ("ETO", "#1d8a3f", "#ffffff"),
    "Paks": ("PAK", "#1d8a3f", "#ffffff"),
    "Puskás Akadémia": ("PAF", "#1f5fbf", "#f5d000"),
    "Nyíregyháza": ("NYI", "#1f5fbf", "#ffffff"),
    "Kisvárda": ("KIS", None, None),
}

# Közismert rövidítések, amelyek nem a csapatnévvel kezdődnek, mégis maradnak
KEEP_TLA = {"BVB"}

PALETTE = ["#2350b8", "#c8102e", "#1d8a3f", "#5b2d8a", "#f07d00", "#11817f", "#7a1f3d", "#16306b", "#6b4423", "#3c4a55"]


def _lum(hexc):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _abbr(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()
    words = [w for w in s.replace("-", " ").split() if w not in ("FC", "SC", "AC", "CF", "AFC", "1.", "SV", "TSG", "VFB", "VFL")]
    if not words:
        return s[:3]
    if len(words) >= 2 and len(words[0]) <= 3:
        return (words[0] + words[1])[:3]
    return words[0][:3]


def badge(name, tla=None, club_colors=None):
    """Visszaad: (rövidítés, háttérszín, betűszín)."""
    man = MANUAL.get(name)
    t = (tla or "").upper()[:3]
    words = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper().split()
    # a hivatalos kód csak akkor marad, ha a csapatnév valamelyik szavával kezdődik (pl. ARS), különben
    # a névből képezzük (ETR helyett TRO a Troyes-nál), hogy ránézésre érthető legyen
    if t and t not in KEEP_TLA and not any(w[:1] == t[:1] for w in words):
        t = ""
    abbr = (man[0] if man else None) or t or _abbr(name)
    bg = fg = None
    if man and man[1]:
        bg, fg = man[1], man[2]
    elif club_colors:
        cols = [COLOR_NAMES.get(c.strip().lower()) for c in club_colors.replace("&", "/").split("/")]
        cols = [c for c in cols if c]
        if cols:
            bg = cols[0]
            # fehér alapszín helyett a második szín legyen a háttér (a fehér kártya beleolvadna a sötét felületbe)
            if _lum(bg) > 0.8 and len(cols) > 1:
                bg, cols = cols[1], [cols[1], cols[0]] + cols[2:]
            fg = next((c for c in cols[1:] if _contrast(bg, c) >= 3), None)
    if not bg:
        bg = PALETTE[int(hashlib.md5(name.encode()).hexdigest(), 16) % len(PALETTE)]
    if not fg:
        fg = "#ffffff" if _contrast(bg, "#ffffff") >= _contrast(bg, "#111111") else "#111111"
    return abbr, bg, fg

"""Saját írású cikkek a cikkek/ mappából.

Egy cikk egy .md fájl, például cikkek/fradi-tavasz.md:

    cim: Magyar cím
    title: English title            (nem kötelező)
    datum: 2026-12-08               (ennél korábban nem jelenik meg; így előre is fel lehet tölteni)
    meccs: ferencvarosi-tc-budapest-honved-2026-12-03   (nem kötelező: meccsoldal címe)
    csapat: ferencvarosi-tc         (nem kötelező: csapatoldal címe, több is lehet vesszővel)
    leiras: Rövid összefoglaló      (nem kötelező; különben az első bekezdés eleje)
    description: Short summary      (nem kötelező)
    ---
    Magyar szöveg. Az üres sor új bekezdést kezd.

    ## Alcím
    - felsorolás
    **félkövér**, [link szövege](https://...)

    ===EN===
    English text (nem kötelező; ha hiányzik, az angol oldal a magyar cikkre mutat)
"""
import html
import re
import unicodedata
from datetime import date
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "cikkek"
E = lambda s: html.escape(str(s), quote=True)


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:80]


def _inline(s):
    s = E(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    def link(m):
        ext = ' rel="noopener" target="_blank"' if m.group(2).startswith("http") else ""
        return f'<a href="{m.group(2)}"{ext}>{m.group(1)}</a>'
    s = re.sub(r"\[([^\]]+)\]\(((?:https?://|/)[^)\s]+)\)", link, s)
    return s


def to_html(text):
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>"); para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + "</ul>"); items.clear()
    for line in text.splitlines():
        ln = line.strip()
        if not ln:
            flush()
        elif ln.startswith("#"):
            flush(); out.append(f"<h2>{_inline(ln.lstrip('#').strip())}</h2>")
        elif ln[:2] in ("- ", "* ", "• "):
            if para:
                flush()
            items.append(ln[2:].strip())
        else:
            if items:
                flush()
            para.append(ln)
    flush()
    return "".join(out)


def _plain(text):
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    t = re.sub(r"[#*]", "", t)
    for block in t.split("\n\n"):
        b = " ".join(block.split())
        if b and not b.startswith("- "):
            return b
    return " ".join(t.split())


def _short(s, n=155):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def parse(path):
    raw = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    head, sep, body = raw.partition("\n---\n")
    if not sep:
        return None
    meta = {}
    for ln in head.splitlines():
        k, _, v = ln.partition(":")
        if v.strip():
            meta[k.strip().lower()] = v.strip()
    hu, _, en = body.partition("===EN===")
    hu, en = hu.strip(), en.strip()
    title_hu = meta.get("cim") or meta.get("cím")
    if not title_hu or not hu:
        return None
    try:
        d = date.fromisoformat(meta.get("datum") or meta.get("dátum") or "")
    except ValueError:
        return None
    return {
        "slug": slugify(path.stem), "date": d.isoformat(), "title_hu": title_hu,
        "title_en": meta.get("title") if en else None,
        "desc_hu": _short(meta.get("leiras") or meta.get("leírás") or _plain(hu)),
        "desc_en": _short(meta.get("description") or _plain(en)) if en else None,
        "html_hu": to_html(hu), "html_en": to_html(en) if en else None,
        "match": meta.get("meccs") or None,
        "teams": [t.strip() for t in (meta.get("csapat") or "").split(",") if t.strip()],
        "words": len(hu.split()),
    }


def load(today):
    """A megjelenhető cikkek, legújabb elöl. today: 'YYYY-MM-DD' (helyi idő)."""
    out = []
    for f in sorted(DIR.glob("*.md")) if DIR.is_dir() else []:
        if f.name.lower().startswith(("readme", "minta", "_")):
            continue
        try:
            a = parse(f)
        except (OSError, UnicodeDecodeError) as exc:
            print("Cikk kihagyva:", f.name, exc)
            continue
        if a and a["date"] <= today:
            out.append(a)
        elif not a:
            print("Cikk kihagyva (hiányzó cím, dátum vagy '---' sor):", f.name)
    seen = set()
    out = [a for a in sorted(out, key=lambda a: (a["date"], a["slug"]), reverse=True)
           if not (a["slug"] in seen or seen.add(a["slug"]))]
    return out


def as_news(a):
    """A Hírek listába illeszthető elem."""
    return {"id": f"art-{a['slug']}", "date": a["date"] + "T07:00+01:00", "type": "article", "comp": None, "teams": [],
            "hu": f"{a['title_hu']} – {a['desc_hu']}",
            "en": (f"{a['title_en'] or a['title_hu']} – {a['desc_en']}" if a["html_en"]
                   else f"{a['title_hu']} (article in Hungarian)"),
            "link": {"a": a["slug"]}}

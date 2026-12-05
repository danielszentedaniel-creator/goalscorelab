"""Statikus (a Google által jól olvasható) oldalak generálása magyarul és angolul.

Oldalak:  /                     főoldal (élő alkalmazás, előre kirajzolt tartalommal)
          /csapatok/            csapatlista            /en/teams/
          /csapat/<nev>/        csapatoldal            /en/team/<name>/
          /hogyan-szamolunk/    módszertan             /en/methodology/
          /sitemap.xml, /robots.txt, /404.html
"""
import html
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from config import (BASE_URL, CLOUDFLARE_ANALYTICS_TOKEN, COMPETITIONS, GOATCOUNTER_CODE,
                    SITE_DIR, SITE_NAME, TEMPLATE_DIR, ZONES)

TZ = ZoneInfo("Europe/Budapest")
LANGS = ("hu", "en")
E = html.escape

PATHS = {
    "hu": {"home": "/", "teams": "/csapatok/", "team": "/csapat/{}/", "method": "/hogyan-szamolunk/"},
    "en": {"home": "/en/", "teams": "/en/teams/", "team": "/en/team/{}/", "method": "/en/methodology/"},
}

T = {
    "hu": {
        "matches": "Meccsek", "teams": "Csapatok", "method": "Hogyan számolunk?", "switch": "English",
        "tagline": "Focieredmények és statisztikai előrejelzések",
        "disclaimer": "Az előrejelzések statisztikai becslések, nem fogadási ajánlások.",
        "zones": {"title": "Bajnok", "top4": "Top 4", "top3": "Top 3", "releg": "Kiesés",
                  "top8": "Top 8", "advance": "Továbbjutás"},
        "pos": "Helyezés", "pts": "pont", "exp_pts": "várható pont a szezon végén",
        "season_odds": "Szezonvégi esélyek", "form": "Forma – utolsó 5 meccs",
        "averages": "Idei számok", "played": "Lejátszott meccs", "gf": "Lőtt gól / meccs",
        "ga": "Kapott gól / meccs", "home_rec": "Otthon (GY–D–V)", "away_rec": "Idegenben (GY–D–V)",
        "clean": "Kapott gól nélküli meccs", "strength": "A modell értékelése",
        "attack": "Támadóerő", "defence": "Védekezési gyengeség",
        "strength_note": "1,00 = átlagos csapat. Támadásnál a magasabb, védekezésnél az alacsonyabb érték a jobb.",
        "upcoming": "Következő meccsek", "trend": "Esélyek alakulása",
        "trend_empty": "A grafikon néhány nap adatgyűjtés után jelenik meg.",
        "acc": "A modell pontossága ennél a csapatnál",
        "acc_text": "{n} meccsből {h} kimenetelt talált el ({r}).",
        "no_upcoming": "Nincs kiírt meccs.", "W": "GY", "D": "D", "L": "V",
        "home": "Hazai", "draw": "Döntetlen", "away": "Vendég", "vs": "–",
        "team_desc": "{t}: forma, gólátlagok, következő meccsek statisztikai előrejelzéssel és szezonvégi esélyek.",
        "teams_title": "Csapatok", "teams_desc": "Az összes követett csapat: Premier League, Bajnokok Ligája, La Liga, Serie A, Bundesliga, Ligue 1.",
        "notfound": "Ez az oldal nem található.", "back": "Vissza a főoldalra",
        "months": ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.", "nov.", "dec."],
        "loading": "Betöltés…",
    },
    "en": {
        "matches": "Matches", "teams": "Teams", "method": "How it works", "switch": "Magyar",
        "tagline": "Football results and statistical forecasts",
        "disclaimer": "Forecasts are statistical estimates, not betting advice.",
        "zones": {"title": "Champion", "top4": "Top 4", "top3": "Top 3", "releg": "Relegation",
                  "top8": "Top 8", "advance": "Qualify"},
        "pos": "Position", "pts": "pts", "exp_pts": "expected points at season end",
        "season_odds": "Season-end chances", "form": "Form – last 5 matches",
        "averages": "This season", "played": "Matches played", "gf": "Goals scored / match",
        "ga": "Goals conceded / match", "home_rec": "Home (W–D–L)", "away_rec": "Away (W–D–L)",
        "clean": "Clean sheets", "strength": "Model rating",
        "attack": "Attack strength", "defence": "Defensive weakness",
        "strength_note": "1.00 = average team. Higher is better for attack, lower is better for defence.",
        "upcoming": "Upcoming matches", "trend": "How the chances changed",
        "trend_empty": "The chart appears after a few days of data collection.",
        "acc": "Model accuracy for this team",
        "acc_text": "Correct outcome in {h} of {n} matches ({r}).",
        "no_upcoming": "No scheduled matches.", "W": "W", "D": "D", "L": "L",
        "home": "Home", "draw": "Draw", "away": "Away", "vs": "–",
        "team_desc": "{t}: form, goal averages, upcoming matches with statistical forecasts and season-end chances.",
        "teams_title": "Teams", "teams_desc": "All tracked teams: Premier League, Champions League, La Liga, Serie A, Bundesliga, Ligue 1.",
        "notfound": "Page not found.", "back": "Back to the home page",
        "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "loading": "Loading…",
    },
}

ATTRIBUTION = "Football data provided by the Football-Data.org API"

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' "
           "height='32' rx='7' fill='%230d1411'/%3E%3Cpath d='M7 23 L12 15 L17 18 L25 8' stroke='%233ddc84' "
           "stroke-width='3' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='25' cy='8' "
           "r='3' fill='%23eef3ef'/%3E%3C/svg%3E")

CSS = """
:root{--bg:#0d1411;--panel:#16201b;--panel2:#1d2a23;--line:#273830;--ink:#eef3ef;--muted:#8fa69a;
--pitch:#3ddc84;--draw:#c9b458;--away:#5aa9e6;--bad:#e5675e}
*{box-sizing:border-box;margin:0;padding:0;min-width:0}
body{background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--pitch);text-decoration:none}a:hover{text-decoration:underline}
.top{border-bottom:1px solid var(--line);padding:calc(12px + env(safe-area-inset-top)) 16px 12px}
.top .in{max-width:760px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.brand{font:700 24px/1 "Barlow Condensed","Arial Narrow",sans-serif;text-transform:uppercase;letter-spacing:.5px;color:var(--ink)}
.brand span{color:var(--pitch)}.brand:hover{text-decoration:none}
.nav{display:flex;gap:14px;flex-wrap:wrap;font-size:14px}.nav a{color:var(--muted)}.nav a.on{color:var(--ink)}
main{max-width:760px;margin:0 auto;padding:22px 16px 40px}
h1{font:700 40px/1.05 "Barlow Condensed","Arial Narrow",sans-serif;letter-spacing:.3px;text-wrap:balance}
h2{font:600 20px/1.2 "Barlow Condensed","Arial Narrow",sans-serif;letter-spacing:.6px;text-transform:uppercase;
color:var(--muted);margin:30px 0 10px}
.sub{color:var(--muted);margin-top:6px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:10px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px}
.stat .v{font:700 30px/1 "Barlow Condensed","Arial Narrow",sans-serif;color:var(--pitch)}
.stat .l{font-size:13px;color:var(--muted);margin-top:6px}
.zrow{display:grid;grid-template-columns:110px 1fr 52px;gap:10px;align-items:center;margin:7px 0;font-size:14px}
.zbar{height:10px;background:var(--panel2);border-radius:5px;overflow:hidden}
.zbar i{display:block;height:100%;background:var(--pitch);border-radius:5px}.zbar i.bad{background:var(--bad)}
.zrow b{text-align:right;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;font-size:14px}
td,th{padding:9px 6px;border-bottom:1px solid var(--line);text-align:left}
th{font:600 12px "Barlow Condensed",sans-serif;letter-spacing:.6px;text-transform:uppercase;color:var(--muted)}
td.r,th.r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.res{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:6px;font-weight:700;font-size:12px}
.res.W{background:var(--pitch);color:#06210f}.res.D{background:var(--draw);color:#211c06}.res.L{background:var(--bad);color:#250705}
.bar{display:flex;height:20px;border-radius:6px;overflow:hidden;font:600 11px Inter,sans-serif;color:#0b140f;margin-top:8px}
.bar div{display:grid;place-items:center;white-space:nowrap}
.bar .h{background:var(--pitch)}.bar .d{background:var(--draw)}.bar .a{background:var(--away)}
.legend{display:flex;justify-content:space-between;font-size:11px;color:var(--muted);margin-top:3px}
.mt{display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--muted)}
.teams{columns:2 220px;column-gap:24px}.teams li{list-style:none;padding:5px 0;break-inside:avoid}
.prose p{margin:0 0 14px;max-width:68ch}.prose ul{margin:0 0 14px 20px;max-width:66ch}.prose li{margin:5px 0}
.prose h2{margin-top:34px}
.chart{width:100%;height:auto;max-height:300px;display:block}
.note{font-size:13px;color:var(--muted);margin-top:8px}
footer{max-width:760px;margin:0 auto;padding:20px 16px 40px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}
footer a{color:var(--muted);text-decoration:underline}
@media(max-width:520px){h1{font-size:32px}.zrow{grid-template-columns:90px 1fr 46px}}
"""


# ---------------------------------------------------------------- segédek
def num(x, lang, d=2):
    s = f"{x:.{d}f}"
    return s.replace(".", ",") if lang == "hu" else s


def pct(x):
    if x >= 0.995:
        return ">99%"
    if 0 < x < 0.005:
        return "<1%"
    return f"{round(x * 100)}%"


def fmt_date(iso, lang, with_time=True):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ)
    m = T[lang]["months"][d.month - 1]
    base = f"{m} {d.day}." if lang == "hu" else f"{d.day} {m}"
    return f"{base} {d:%H:%M}" if with_time else base


def comp_name(code, lang):
    return COMPETITIONS.get(code, {}).get(lang, code)


def analytics():
    out = ""
    if GOATCOUNTER_CODE:
        out += (f'<script data-goatcounter="https://{E(GOATCOUNTER_CODE)}.goatcounter.com/count" '
                'async src="//gc.zgo.at/count.js"></script>')
    if CLOUDFLARE_ANALYTICS_TOKEN:
        out += ("<script defer src='https://static.cloudflareinsights.com/beacon.min.js' "
                f"data-cf-beacon='{{\"token\": \"{E(CLOUDFLARE_ANALYTICS_TOKEN)}\"}}'></script>")
    return out


def head(lang, title, desc, path, alt_path, extra=""):
    alt_lang = "en" if lang == "hu" else "hu"
    hu_path, en_path = (path, alt_path) if lang == "hu" else (alt_path, path)
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{BASE_URL}{path}">
<link rel="alternate" hreflang="hu" href="{BASE_URL}{hu_path}">
<link rel="alternate" hreflang="en" href="{BASE_URL}{en_path}">
<link rel="alternate" hreflang="x-default" href="{BASE_URL}{hu_path}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{BASE_URL}{path}">
<meta property="og:locale" content="{'hu_HU' if lang == 'hu' else 'en_GB'}">
<meta property="og:locale:alternate" content="{'en_GB' if lang == 'hu' else 'hu_HU'}">
<meta name="theme-color" content="#0d1411">
<link rel="icon" href="{FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
{analytics()}{extra}"""


def page(lang, title, desc, path, alt_path, body, active="", jsonld=None):
    t = T[lang]
    p = PATHS[lang]
    nav = "".join(
        f'<a href="{p[k]}" class="{"on" if active == k else ""}">{E(t[lbl])}</a>'
        for k, lbl in (("home", "matches"), ("teams", "teams"), ("method", "method")))
    nav += f'<a href="{alt_path}" hreflang="{"en" if lang == "hu" else "hu"}">{t["switch"]}</a>'
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
{head(lang, title, desc, path, alt_path)}
<style>{CSS}</style>
{ld}
</head>
<body>
<header class="top"><div class="in">
<a class="brand" href="{p['home']}">GoalScore<span>Lab</span></a>
<nav class="nav">{nav}</nav>
</div></header>
<main>
{body}
</main>
<footer>{ATTRIBUTION} · {E(t['disclaimer'])} · <a href="{p['method']}">{E(t['method'])}</a></footer>
</body>
</html>
"""


def prob_bar(p, lang):
    t = T[lang]
    seg = lambda cls, v: f'<div class="{cls}" style="width:{max(v * 100, 4):.1f}%">{pct(v) if v >= 0.09 else ""}</div>'
    return (f'<div class="bar">{seg("h", p["p_home"])}{seg("d", p["p_draw"])}{seg("a", p["p_away"])}</div>'
            f'<div class="legend"><span>{t["home"]}</span><span>{t["draw"]}</span><span>{t["away"]}</span></div>')


def team_link(slug, name, lang):
    return f'<a href="{PATHS[lang]["team"].format(slug)}">{E(name)}</a>' if slug else E(name)


# ---------------------------------------------------------------- grafikon
def trend_svg(series, lang):
    """series: [(label, [(date, value 0..1)], color)] -> inline SVG vonaldiagram."""
    pts_all = [d for _, s, _ in series for d, _ in s]
    dates = sorted(set(pts_all))
    if len(dates) < 2:
        return f'<p class="note">{E(T[lang]["trend_empty"])}</p>'
    W, H, L, R, TP, B = 440, 210, 38, 10, 10, 24
    x = lambda d: L + (W - L - R) * dates.index(d) / (len(dates) - 1)
    y = lambda v: TP + (H - TP - B) * (1 - v)
    grid = "".join(f'<line x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#273830"/>'
                   f'<text x="{L - 6}" y="{y(v) + 4:.1f}" fill="#8fa69a" font-size="12" text-anchor="end">{int(v * 100)}%</text>'
                   for v in (0, .25, .5, .75, 1))
    first, last = dates[0], dates[-1]
    axis = (f'<text x="{L}" y="{H - 6}" fill="#8fa69a" font-size="12">{E(first[5:].replace("-", "."))}</text>'
            f'<text x="{W - R}" y="{H - 6}" fill="#8fa69a" font-size="12" text-anchor="end">{E(last[5:].replace("-", "."))}</text>')
    lines, legend = "", ""
    for i, (label, s, color) in enumerate(series):
        if not s:
            continue
        path = " ".join(f'{"M" if j == 0 else "L"}{x(d):.1f},{y(v):.1f}' for j, (d, v) in enumerate(s))
        lines += f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>'
        lines += f'<circle cx="{x(s[-1][0]):.1f}" cy="{y(s[-1][1]):.1f}" r="3.5" fill="{color}"/>'
        legend += f'<span style="color:{color};margin-right:14px">● {E(label)}</span>'
    return (f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{E(T[lang]["trend"])}">{grid}{axis}{lines}</svg><p class="note">{legend}</p>')


# ---------------------------------------------------------------- csapatoldal
def team_page(lang, team, ctx):
    t = T[lang]
    tid, name, slug = team["id"], team["name"], team["slug"]
    matches, hist, model = ctx["matches"], ctx["hist"], ctx["model"]
    season = [m for m in matches if m["date"] >= ctx["season_start"] and tid in (m["home"], m["away"])]
    done = [m for m in season if m["status"] == "FINISHED" and m["hg"] is not None]
    upcoming = [m for m in season if m["status"] in ("SCHEDULED", "TIMED")][:5]
    slugs = ctx["slugs"]

    def gfga(m):
        return (m["hg"], m["ag"]) if m["home"] == tid else (m["ag"], m["hg"])

    def res(m):
        gf, ga = gfga(m)
        return "W" if gf > ga else "D" if gf == ga else "L"

    comps = sorted(team["comps"], key=lambda c: list(COMPETITIONS).index(c))
    sub = " · ".join(E(comp_name(c, lang)) for c in comps)
    body = f'<h1>{E(name)}</h1><p class="sub">{sub}</p>'

    # Helyezés + szezonvégi esélyek sorozatonként
    for c in comps:
        f = ctx["forecast"].get(c)
        row = next((r for r in f["rows"] if r["id"] == tid), None) if f else None
        st = next((r for g in ctx["standings"].get(c, []) for r in g["rows"] if r.get("slug") == slug), None)
        if not row and not st:
            continue
        body += f'<h2>{E(comp_name(c, lang))}</h2><div class="card">'
        if st:
            body += (f'<div class="mt"><span>{t["pos"]}: <b style="color:var(--ink)">{st["pos"]}.</b> · '
                     f'{st["pts"]} {t["pts"]}</span>')
            body += (f'<span>{num(row["pts_exp"], lang, 1)} {t["exp_pts"]}</span>' if row else "<span></span>")
            body += "</div>"
        if row:
            for (zk, _, _), v in zip(ZONES.get(c, []), row["zones"]):
                body += (f'<div class="zrow"><span>{E(t["zones"][zk])}</span><div class="zbar"><i class="{"bad" if zk == "releg" else ""}" '
                         f'style="width:{v * 100:.1f}%"></i></div><b>{pct(v)}</b></div>')
            # trend
            fh = ctx["fhist"].get(c, {})
            colors = ["#3ddc84", "#5aa9e6", "#e5675e"]
            series = []
            for zi, (zk, _, _) in enumerate(ZONES.get(c, [])):
                s = [(d, vals[str(tid)][zi + 1]) for d, vals in sorted(fh.items()) if str(tid) in vals]
                if any(v > 0.004 for _, v in s):
                    series.append((t["zones"][zk], s, colors[zi % 3]))
            body += f'<h3 class="note" style="margin-top:14px">{E(t["trend"])}</h3>' + trend_svg(series, lang)
        body += "</div>"

    # Forma
    if done:
        body += f'<h2>{E(t["form"])}</h2><div class="card"><table><tbody>'
        for m in reversed(done[-5:]):
            gf, ga = gfga(m)
            home = m["home"] == tid
            opp_id = m["away"] if home else m["home"]
            opp = m["away_name"] if home else m["home_name"]
            body += (f'<tr><td style="width:36px"><span class="res {res(m)}">{t[res(m)]}</span></td>'
                     f'<td>{"" if home else "@ "}{team_link(slugs.get(opp_id), opp, lang)}<div class="note" style="margin:0">'
                     f'{E(comp_name(m["comp"], lang))} · {fmt_date(m["date"], lang, False)}</div></td>'
                     f'<td class="r"><b>{gf}–{ga}</b></td></tr>')
        body += "</tbody></table></div>"

        # Idei számok
        n = len(done)
        gf_t = sum(gfga(m)[0] for m in done); ga_t = sum(gfga(m)[1] for m in done)
        rec = lambda ms: "–".join(str(sum(1 for m in ms if res(m) == k)) for k in "WDL")
        home_m = [m for m in done if m["home"] == tid]; away_m = [m for m in done if m["away"] == tid]
        clean = sum(1 for m in done if gfga(m)[1] == 0)
        stats = [(n, t["played"]), (num(gf_t / n, lang), t["gf"]), (num(ga_t / n, lang), t["ga"]),
                 (rec(home_m), t["home_rec"]), (rec(away_m), t["away_rec"]), (clean, t["clean"])]
        body += f'<h2>{E(t["averages"])}</h2><div class="grid">' + "".join(
            f'<div class="card stat"><div class="v">{v}</div><div class="l">{E(l)}</div></div>' for v, l in stats) + "</div>"

    # Modell értékelése
    if tid in model.att:
        body += (f'<h2>{E(t["strength"])}</h2><div class="grid">'
                 f'<div class="card stat"><div class="v">{num(model.att[tid], lang)}</div><div class="l">{t["attack"]}</div></div>'
                 f'<div class="card stat"><div class="v">{num(model.dfn[tid], lang)}</div><div class="l">{t["defence"]}</div></div>'
                 f'</div><p class="note">{E(t["strength_note"])}</p>')

    # Következő meccsek
    body += f'<h2>{E(t["upcoming"])}</h2>'
    if not upcoming:
        body += f'<p class="note">{E(t["no_upcoming"])}</p>'
    for m in upcoming:
        p = hist.get(m["id"])
        body += (f'<div class="card"><div class="mt"><span>{E(comp_name(m["comp"], lang))}</span>'
                 f'<span>{fmt_date(m["date"], lang)}</span></div>'
                 f'<div style="font-weight:600;margin-top:6px">{team_link(slugs.get(m["home"]), m["home_name"], lang)} – '
                 f'{team_link(slugs.get(m["away"]), m["away_name"], lang)}'
                 f'{f" · <span style=color:var(--muted)>{E(p["score"])}</span>" if p else ""}</div>'
                 f'{prob_bar(p, lang) if p else ""}</div>')

    # Pontosság ennél a csapatnál
    judged = [m for m in done if hist.get(m["id"], {}).get("result")]
    if judged:
        h = sum(1 for m in judged if hist[m["id"]]["result"]["hit"])
        body += (f'<h2>{E(t["acc"])}</h2><p>{E(t["acc_text"].format(n=len(judged), h=h, r=pct(h / len(judged))))}</p>')

    p_self = PATHS[lang]["team"].format(slug)
    p_alt = PATHS["en" if lang == "hu" else "hu"]["team"].format(slug)
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "SportsTeam", "name": name, "sport": "Soccer", "url": BASE_URL + p_self},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL + PATHS[lang]["home"]},
            {"@type": "ListItem", "position": 2, "name": t["teams"], "item": BASE_URL + PATHS[lang]["teams"]},
            {"@type": "ListItem", "position": 3, "name": name, "item": BASE_URL + p_self}]}]}
    title = f"{name} – {'statisztika és előrejelzés' if lang == 'hu' else 'stats and forecasts'} | {SITE_NAME}"
    return page(lang, title, t["team_desc"].format(t=name), p_self, p_alt, body, "teams", jsonld)


def teams_index(lang, ctx):
    t = T[lang]
    body = f'<h1>{E(t["teams_title"])}</h1><p class="sub">{E(t["teams_desc"])}</p>'
    for c in COMPETITIONS:
        rows = [r for g in ctx["standings"].get(c, []) for r in g["rows"] if r.get("slug")]
        if not rows:
            rows = sorted(({"team": tm["name"], "slug": tm["slug"]} for tm in ctx["teams"].values() if c in tm["comps"]),
                          key=lambda r: r["team"])
        if not rows:
            continue
        body += f'<h2>{E(comp_name(c, lang))}</h2><ul class="teams">' + "".join(
            f'<li>{team_link(r["slug"], r["team"], lang)}</li>' for r in rows) + "</ul>"
    alt = PATHS["en" if lang == "hu" else "hu"]["teams"]
    return page(lang, f'{t["teams_title"]} | {SITE_NAME}', t["teams_desc"], PATHS[lang]["teams"], alt, body, "teams")


METHOD = {
    "hu": ("Hogyan számolunk?", "A GoalScoreLab statisztikai modelljének közérthető leírása: Poisson-modell, szezon-szimuláció és nyilvános pontosságmérés.", """
<h1>Hogyan számolunk?</h1>
<p class="sub">Röviden: a csapatok eddigi góljaiból becsüljük meg, mennyi gól várható a következő meccseken, és ebből számolunk esélyeket.</p>
<div class="prose">
<h2>1. Támadóerő és védekezés</h2>
<p>Minden csapatnak két száma van: egy <b>támadóerő</b> (mennyivel lő több gólt az átlagnál) és egy <b>védekezési gyengeség</b> (mennyivel kap többet az átlagnál). Az 1,00 jelenti az átlagos csapatot. Ezeket a számokat a modell az elmúlt két szezon összes követett meccséből tanulja meg.</p>
<ul>
<li><b>A friss meccsek többet számítanak.</b> Egy fél évvel korábbi meccs már csak fele akkora súllyal szól bele, így a modell követi a forma változását.</li>
<li><b>A hazai pálya előnyét</b> is a modell méri, nem mi írjuk be kézzel.</li>
<li><b>Kevés adatnál óvatosság:</b> egy feljutott vagy ritkán szereplő csapatot a modell az átlag felé húz, amíg nincs róla elég adat.</li>
<li><b>Bajnokságok között is tanul:</b> mivel a Bajnokok Ligájában különböző országok csapatai találkoznak, a modell a bajnokságok erősségét is össze tudja mérni.</li>
</ul>
<h2>2. Egy meccs előrejelzése</h2>
<p>A két csapat számaiból kijön, hány gól várható mindkét oldalon (pl. 1,6 és 1,1). Ebből a <b>Poisson-eloszlás</b> segítségével kiszámoljuk minden lehetséges végeredmény valószínűségét (0–0, 1–0, 2–1…). Az alacsony gólszámú eredményeket egy ismert korrekcióval (Dixon–Coles) pontosítjuk, mert a valóságban a 0–0 és az 1–1 kicsit gyakoribb, mint amit az egyszerű modell mondana.</p>
<p>Az oldalon látható <b>hazai / döntetlen / vendég</b> esély ezeknek az összege, a „várható eredmény” pedig a legvalószínűbb pontos végeredmény.</p>
<h2>3. Szezonvégi esélyek</h2>
<p>A bajnokság hátralévő összes meccsét a modell több ezerszer lejátssza a gépen. Ha egy csapat a lejátszások 74%-ában végzett az élen, akkor 74% a bajnoki esélye. Ugyanígy számoljuk a nemzetközi helyeket és a kiesést is.</p>
<h2>4. Nyilvános pontosság</h2>
<p>Minden előrejelzés <b>a meccs kezdésekor befagy</b>, utólag nem módosítható. A „Pontosság” fülön mindenki láthatja, hány százalékban talált a modell. Viszonyításképp: aki mindig a hazai csapatot jósolja, kb. 45%-ot ér el, a jó statisztikai modellek 50–55% körül teljesítenek. A pontos végeredmény 10% körüli aránya is jónak számít.</p>
<p>A <b>Brier-pontszám</b> azt méri, mennyire voltak jók a megadott esélyek (nem csak a „győztes”). 0 lenne a tökéletes, a teljesen véletlenszerű becslés kb. 0,67.</p>
<h2>5. Amit a modell nem tud</h2>
<ul>
<li>Nem ismeri a sérüléseket, eltiltásokat, edzőváltást vagy a csapatok motivációját.</li>
<li>Nem lát xG-t, lövésszámot vagy játékosadatot, csak a végeredményeket.</li>
<li>A foci nagyon véletlenszerű sport: egy 70%-os esély 10-ből 3 alkalommal nem jön be.</li>
</ul>
<h2>Adatok</h2>
<p>Az eredmények a football-data.org-tól származnak, az oldal 10 percenként automatikusan frissül. Az előrejelzések statisztikai becslések, nem fogadási ajánlások.</p>
</div>"""),
    "en": ("How it works", "A plain-language explanation of the GoalScoreLab model: Poisson forecasts, season simulation and public accuracy tracking.", """
<h1>How it works</h1>
<p class="sub">In short: we estimate how many goals each team is likely to score from their past results, and turn that into probabilities.</p>
<div class="prose">
<h2>1. Attack and defence ratings</h2>
<p>Every team has two numbers: an <b>attack strength</b> (how much more than average it scores) and a <b>defensive weakness</b> (how much more than average it concedes). 1.00 is an average team. The model learns these from every tracked match of the last two seasons.</p>
<ul>
<li><b>Recent matches count more.</b> A match from six months ago carries half the weight, so the model follows changes in form.</li>
<li><b>Home advantage</b> is measured by the model, not set by hand.</li>
<li><b>Caution with little data:</b> promoted or rarely seen teams are pulled towards average until there is enough evidence.</li>
<li><b>Learning across leagues:</b> Champions League matches connect teams from different countries, so the model can compare league strength.</li>
</ul>
<h2>2. Forecasting a match</h2>
<p>The two teams' ratings give the expected goals for each side (e.g. 1.6 and 1.1). Using the <b>Poisson distribution</b> we compute the probability of every possible score (0–0, 1–0, 2–1…). Low scores get a standard correction (Dixon–Coles), because 0–0 and 1–1 happen slightly more often than the simple model predicts.</p>
<p>The <b>home / draw / away</b> chances shown on the site are sums of these, and the “expected score” is the single most likely result.</p>
<h2>3. Season-end chances</h2>
<p>The model plays out every remaining league match thousands of times. If a team finishes first in 74% of the simulations, its title chance is 74%. European places and relegation are calculated the same way.</p>
<h2>4. Public accuracy</h2>
<p>Every forecast is <b>frozen at kick-off</b> and can't be changed afterwards. Anyone can see the hit rate on the “Accuracy” tab. For reference: always picking the home team gets about 45%; good statistical models reach 50–55%. Getting around 10% of exact scores right is also considered good.</p>
<p>The <b>Brier score</b> measures how good the probabilities were, not just the pick. 0 would be perfect; random guessing scores about 0.67.</p>
<h2>5. What the model doesn't know</h2>
<ul>
<li>Injuries, suspensions, managerial changes or motivation.</li>
<li>xG, shots or player data – only final scores.</li>
<li>Football is highly random: a 70% chance fails 3 times out of 10.</li>
</ul>
<h2>Data</h2>
<p>Results come from football-data.org and the site updates automatically every 10 minutes. Forecasts are statistical estimates, not betting advice.</p>
</div>"""),
}


def method_page(lang):
    title, desc, body = METHOD[lang]
    alt = PATHS["en" if lang == "hu" else "hu"]["method"]
    return page(lang, f"{title} | {SITE_NAME}", desc, PATHS[lang]["method"], alt, body, "method")


def not_found():
    t = T["hu"]
    body = f'<h1>404</h1><p class="sub">{t["notfound"]} · {T["en"]["notfound"]}</p><p style="margin-top:16px"><a href="/">{t["back"]}</a> · <a href="/en/">{T["en"]["back"]}</a></p>'
    return page("hu", f"404 | {SITE_NAME}", t["notfound"], "/404.html", "/404.html", body)


# ---------------------------------------------------------------- főoldal (alkalmazás)
def prerender(lang, payload):
    """Előre kirajzolt meccslista: a Google és a JavaScript nélküli látogatók ezt látják."""
    t = T[lang]
    up = [m for m in payload["matches"] if m["status"] in ("SCHEDULED", "TIMED")][:20]
    out = f'<h1 style="font:700 28px/1.1 \'Barlow Condensed\',sans-serif;margin:8px 4px 4px">{E(t["tagline"])}</h1>'
    for m in up:
        p = m.get("prediction")
        out += (f'<div class="card"><div class="top"><span>{E(comp_name(m["comp"], lang))}</span>'
                f'<span>{fmt_date(m["date"], lang)}</span></div><div class="row">'
                f'<div class="team"><span>{team_link(m.get("home_slug"), m["home_name"], lang)}</span></div>'
                f'<div class="score time">{"–" if not p else E(p["score"])}</div>'
                f'<div class="team r"><span>{team_link(m.get("away_slug"), m["away_name"], lang)}</span></div></div></div>')
    return out


def app_page(lang, payload):
    tpl = (TEMPLATE_DIR / "app.html").read_text(encoding="utf-8")
    p = PATHS[lang]
    alt = PATHS["en" if lang == "hu" else "hu"]["home"]
    desc = ("Premier League, Bajnokok Ligája és a top európai bajnokságok: eredmények, statisztikai előrejelzések, "
            "szezonvégi esélyek és nyilvános pontosságmérés." if lang == "hu" else
            "Premier League, Champions League and Europe's top leagues: results, statistical forecasts, "
            "season-end chances and public accuracy tracking.")
    title = f"{SITE_NAME} – {T[lang]['tagline']}"
    jsonld = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": BASE_URL + p["home"],
              "inLanguage": lang}
    extra = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>'
    return (tpl.replace("{{LANG}}", lang)
               .replace("{{HEAD}}", head(lang, title, desc, p["home"], alt, extra))
               .replace("{{PRERENDER}}", prerender(lang, payload))
               .replace("{{ALT_HOME}}", alt)
               .replace("{{ATTRIBUTION}}", ATTRIBUTION))


# ---------------------------------------------------------------- összeállítás
def build(payload, matches, teams, model, hist, fhist, season_start, now):
    from run import write_if_changed
    active = {tid: t for tid, t in teams.items() if t["comps"]}
    ctx = {"matches": matches, "hist": hist, "model": model, "forecast": payload["forecast"],
           "standings": payload["standings"], "fhist": fhist, "season_start": season_start,
           "teams": active, "slugs": {tid: t["slug"] for tid, t in active.items()}}
    changed = 0
    urls = []
    for lang in LANGS:
        p = PATHS[lang]
        files = {
            p["home"]: app_page(lang, payload),
            p["teams"]: teams_index(lang, ctx),
            p["method"]: method_page(lang),
        }
        for team in active.values():
            files[p["team"].format(team["slug"])] = team_page(lang, team, ctx)
        for path, text in files.items():
            changed += write_if_changed(SITE_DIR / path.strip("/") / "index.html", text)
        if lang == "hu":
            urls = list(files)
    changed += write_if_changed(SITE_DIR / "404.html", not_found())

    # sitemap.xml – magyar és angol változat párosítva
    def en_of(hu_path):
        for k in ("home", "teams", "method"):
            if hu_path == PATHS["hu"][k]:
                return PATHS["en"][k]
        return "/en/team/" + hu_path.split("/")[2] + "/"
    items = []
    for hu in urls:
        en = en_of(hu)
        alts = (f'<xhtml:link rel="alternate" hreflang="hu" href="{BASE_URL}{hu}"/>'
                f'<xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}{en}"/>')
        items += [f"<url><loc>{BASE_URL}{hu}</loc>{alts}</url>", f"<url><loc>{BASE_URL}{en}</loc>{alts}</url>"]
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
               'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(items) + "\n</urlset>\n")
    changed += write_if_changed(SITE_DIR / "sitemap.xml", sitemap)
    changed += write_if_changed(SITE_DIR / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n")
    return changed

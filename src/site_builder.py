"""Statikus (a Google által jól olvasható) oldalak generálása magyarul és angolul.

Oldalak:  /                     főoldal (élő alkalmazás, előre kirajzolt tartalommal)
          /csapatok/            csapatlista            /en/teams/
          /csapat/<nev>/        csapatoldal            /en/team/<name>/
          /hogyan-szamolunk/    módszertan             /en/methodology/
          /meccs/<nev>/         meccsoldal             /en/match/<name>/
          /sitemap.xml, /robots.txt, /404.html
"""
import html
import json
import re
import shutil
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config import (BASE_URL, TIPS_API_URL, CLOUDFLARE_ANALYTICS_TOKEN, COMPETITIONS, GOATCOUNTER_CODE, ROOT,
                    SITE_DIR, SITE_NAME, TEMPLATE_DIR, ZONES)
import texts_article
import texts_auto

TZ = ZoneInfo("Europe/Budapest")
LANGS = ("hu", "en")
E = html.escape

LEAGUE_SLUG = {"PL": "premier-league", "CL": "champions-league", "PD": "la-liga", "SA": "serie-a",
               "BL1": "bundesliga", "FL1": "ligue-1", "DED": "eredivisie", "PPL": "primeira-liga",
               "ELC": "championship", "BSA": "brasileirao", "NB1": "nb-i"}

PATHS = {
    "hu": {"home": "/", "teams": "/csapatok/", "team": "/csapat/{}/", "method": "/hogyan-szamolunk/", "match": "/meccs/{}/",
           "league": "/bajnoksag/{}/", "about": "/rolunk/", "news": "/aktualitasok/",
           "articles": "/cikkek/", "article": "/cikkek/{}/"},
    "en": {"home": "/en/", "teams": "/en/teams/", "team": "/en/team/{}/", "method": "/en/methodology/", "match": "/en/match/{}/",
           "league": "/en/league/{}/", "about": "/en/about/", "news": "/en/news/",
           "articles": "/en/articles/", "article": "/en/article/{}/"},
}

T = {
    "hu": {
        "matches": "Meccsek", "teams": "Csapatok", "method": "Hogyan számolunk?", "switch": "English",
        "method_short": "Módszer", "news": "Hírek", "news_title": "Aktualitások – focihírek számokban", "news_h1": "Aktualitások",
        "news_desc": "Friss focihírek a statisztikák nyelvén: meglepetések, éllovasváltások, sorozatok és nagy változások a szezonvégi esélyekben.",
        "news_intro": "Rövid hírek, amelyeket a GoalScoreLab programja ír automatikusan az eredményekből, a tabellákból és az előrejelzésekből. Minden szám a saját adatainkból származik.",
        "team_news": "Hírek a csapatról", "more": "Tovább",
        "news_types": {"upset": "Meglepetés", "featured": "Kiemelt", "preview": "Kiemelt", "leader": "Éllovas", "table": "Tabella",
                       "forecast": "Esélyek", "streak": "Sorozat", "weekly": "Heti összefoglaló",
                       "morning": "Mai meccsek", "evening": "Ez történt ma", "scorers": "Góllövőlista", "report": "Beszámoló", "article": "Cikk", "community": "Látogatók"},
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
        "teams_title": "Csapatok", "teams_desc": "Az összes követett csapat bajnokságonként.",
        "notfound": "Ez az oldal nem található.", "back": "Vissza a főoldalra",
        "months": ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.", "nov.", "dec."],
        "loading": "Betöltés…",
        "squad": "Keret", "coach": "Vezetőedző", "age": "éves", "scorers": "Legjobb góllövők",
        "goals": "gól", "assists": "gólpassz", "pos_gk": "Kapusok", "pos_def": "Védők", "pos_mid": "Középpályások",
        "pos_fwd": "Támadók", "about": "Röviden", "preview": "Elemzés", "result": "Végeredmény",
        "featured": "Kiemelt meccs", "analysis": "Kiemelt elemzés", "featured_list": "Kiemelt meccsek",
        "forecast": "Előrejelzés", "xg": "Várható gólok", "top_scores": "Legvalószínűbb végeredmények",
        "over25": "2,5 gól felett", "btts": "Mindkét csapat betalál", "h2h": "Egymás elleni meccsek",
        "key_players": "Kulcsjátékosok", "details": "Részletek", "venue": "Helyszín",
        "match_desc": "{h} – {a} ({d}): statisztikai előrejelzés, esélyek, forma, egymás elleni mérleg.",
        "round": "{n}. forduló", "live_note": "A meccs folyamatban van. Az állás késhet, mert az oldal általában 30–60 percenként frissül.",
        "frozen": "Az előrejelzés a kezdéskor befagyott, utólag nem módosult.",
        "about_nav": "Rólunk", "leagues": "Bajnokságok", "generated": "Ezt az elemzést a GoalScoreLab programja automatikusan készítette a meccsadatokból.",
        "season_matches": "Idei meccsek", "upcoming_round": "Következő meccsek", "recent": "Legutóbbi eredmények",
        "table": "Tabella", "league_title": "{c} – tabella, előrejelzések és szezonvégi esélyek",
        "league_desc": "{c}: aktuális tabella, a következő meccsek statisztikai előrejelzése, szezonvégi esélyek és góllövőlista.",
        "pick_note": "Az előrejelzés a legvalószínűbb kimenetelen (hazai / döntetlen / vendég) belül a legvalószínűbb eredmény, ezért eltérhet a lista első helyétől.",
        "backfilled": "Visszamenőleges teszt: ezt az előrejelzést a modell utólag, csak a meccs előtti adatokból számolta.",
    },
    "en": {
        "matches": "Matches", "teams": "Teams", "method": "How it works", "switch": "Magyar",
        "tagline": "Football results and statistical forecasts",
        "method_short": "Method", "news": "News", "news_title": "Football news in numbers", "news_h1": "News",
        "news_desc": "Football news told through statistics: upsets, new leaders, streaks and big swings in season-end chances.",
        "news_intro": "Short news items written automatically by GoalScoreLab from results, tables and forecasts. Every number comes from our own data.",
        "team_news": "Team news", "more": "More",
        "news_types": {"upset": "Upset", "featured": "Featured", "preview": "Featured", "leader": "New leader", "table": "Table",
                       "forecast": "Chances", "streak": "Streak", "weekly": "Weekly round-up",
                       "morning": "Today's matches", "evening": "Today's round-up", "scorers": "Top scorers", "report": "Match report", "article": "Article", "community": "Visitors"},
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
        "teams_title": "Teams", "teams_desc": "All tracked teams by competition.",
        "notfound": "Page not found.", "back": "Back to the home page",
        "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "loading": "Loading…",
        "squad": "Squad", "coach": "Head coach", "age": "yrs", "scorers": "Top scorers",
        "goals": "goals", "assists": "assists", "pos_gk": "Goalkeepers", "pos_def": "Defenders", "pos_mid": "Midfielders",
        "pos_fwd": "Forwards", "about": "Summary", "preview": "Preview", "result": "Final score",
        "featured": "Featured match", "analysis": "In-depth analysis", "featured_list": "Featured matches",
        "forecast": "Forecast", "xg": "Expected goals", "top_scores": "Most likely scores",
        "over25": "Over 2.5 goals", "btts": "Both teams to score", "h2h": "Head to head",
        "key_players": "Key players", "details": "Details", "venue": "Venue",
        "match_desc": "{h} vs {a} ({d}): statistical forecast, probabilities, form and head-to-head record.",
        "round": "Matchday {n}", "live_note": "The match is in progress. The score may lag behind, as the site usually updates every 30–60 minutes.",
        "frozen": "The forecast was frozen at kick-off and has not been changed since.",
        "about_nav": "About", "leagues": "Leagues", "generated": "This analysis was generated automatically by GoalScoreLab from match data.",
        "season_matches": "This season's matches", "upcoming_round": "Upcoming matches", "recent": "Recent results",
        "table": "Table", "league_title": "{c} – table, forecasts and season-end chances",
        "league_desc": "{c}: current table, statistical forecasts for upcoming matches, season-end chances and top scorers.",
        "pick_note": "The forecast is the most likely score within the most likely outcome (home / draw / away), so it can differ from the top of this list.",
        "backfilled": "Back-test: this forecast was calculated afterwards, using only data from before the match.",
    },
}

ATTRIBUTION = "Football data provided by the Football-Data.org API"


def comps_for(lang):
    """A sorozatok sorrendje: a magyar oldalon az NB I áll elöl."""
    codes = list(COMPETITIONS)
    if lang == "hu" and "NB1" in codes:
        codes.remove("NB1")
        codes.insert(0, "NB1")
    return codes


def attribution(lang):
    """Adatforrások megnevezése (az NB I adatai a Highlightlytól jönnek)."""
    extra = ""
    if "NB1" in COMPETITIONS:
        extra = " · " + ("NB I adatok: Highlightly" if lang == "hu" else "NB I data: Highlightly")
    return ATTRIBUTION + extra

LOGO = '<img src="/assets/logo-dark.png" alt="GoalScoreLab" width="640" height="196">'

# Közös fejléc: a főoldal és a többi oldal pontosan ugyanezt használja, így váltáskor semmi nem ugrik
HEADER_CSS = """
html{scrollbar-gutter:stable}
.site{border-bottom:1px solid var(--line);background:var(--bg)}
.site .hin{max-width:1240px;margin:0 auto;padding:calc(12px + env(safe-area-inset-top)) 20px 12px;display:flex;align-items:center;gap:28px}
.site .logo{flex:none;line-height:0}.site .logo img{height:50px;width:auto;display:block}
.site .mnav{display:flex;gap:4px;flex:1 1 auto;min-width:0}
.site .mnav a{padding:8px 13px;border-radius:10px;color:var(--muted);font:500 14.5px/1.2 Inter,system-ui,sans-serif;text-decoration:none;white-space:nowrap}
.site .mnav a:hover{color:var(--ink);text-decoration:none}
.site .mnav a.on{background:var(--panel2);color:var(--ink);font-weight:600}
.site .mnav .sm{display:none}
.site .langsw{margin-left:auto}
@media(max-width:760px){.site .hin{flex-wrap:wrap;gap:6px 12px;padding:calc(10px + env(safe-area-inset-top)) 14px 0}
  .site .logo img{height:38px}
  .site .mnav{order:3;flex:1 0 100%;gap:0;overflow-x:auto;scrollbar-width:none;margin:0 -6px}
  .site .mnav::-webkit-scrollbar{display:none}
  .site .mnav a{border-radius:0;background:none;padding:10px 9px 12px;font-size:14px}
  .site .mnav a.on{background:none;box-shadow:inset 0 -2px var(--pitch)}
  .site .mnav .lg{display:none}.site .mnav .sm{display:inline}}
.sitefoot{border-top:1px solid var(--line);margin-top:32px}
.sitefoot .fin{max-width:1240px;margin:0 auto;padding:20px 20px calc(40px + env(safe-area-inset-bottom));font-size:12.5px;line-height:1.6;color:var(--muted)}
.sitefoot p{margin:0 0 8px}.sitefoot a{color:var(--muted);text-decoration:underline;text-underline-offset:2px}.sitefoot a:hover{color:var(--ink)}
"""

NAV_ITEMS = (("home", "matches", None), ("news", "news", None), ("teams", "teams", None), ("method", "method", "method_short"))


def site_header(lang, active, hu_path, en_path):
    t, p = T[lang], PATHS[lang]
    links = ""
    for k, lbl, short in NAV_ITEMS:
        txt = (f'<span class="lg">{E(t[lbl])}</span><span class="sm">{E(t[short])}</span>' if short else E(t[lbl]))
        links += f'<a href="{p[k]}"{" class=on aria-current=page" if active == k else ""}>{txt}</a>'
    return (f'<header class="site"><div class="hin"><a class="logo" href="{p["home"]}" aria-label="GoalScoreLab">{LOGO}</a>'
            f'<nav class="mnav" aria-label="{"Fő menü" if lang == "hu" else "Main menu"}">{links}</nav>'
            f'{lang_switch(lang, hu_path, en_path)}</div></header>')


def site_footer(lang):
    """Közös lábléc a főoldalhoz és minden más oldalhoz."""
    t, p = T[lang], PATHS[lang]
    leagues = " · ".join(f'<a href="{p["league"].format(LEAGUE_SLUG.get(c, c.lower()))}">{E(comp_name(c, lang))}</a>'
                         for c in comps_for(lang))
    return (f'<footer class="sitefoot"><div class="fin"><p>{E(t["leagues"])}: {leagues}</p>'
            f'<p>{attribution(lang)} · {E(t["disclaimer"])}</p>'
            f'<p><a href="{p["teams"]}">{E(t["teams"])}</a> · <a href="{p["news"]}">{E(t["news"])}</a> · '
            f'<a href="{p["method"]}">{E(t["method"])}</a> · <a href="{p["about"]}">{E(t["about_nav"])}</a></p></div></footer>')


def badge_html(team, small=False):
    b = (team or {}).get("badge")
    if not b:
        return ""
    return (f'<span class="bdg{" sm" if small else ""}" aria-hidden="true" style="background:{b[1]};color:{b[2]}">{E(b[0])}</span>')

CSS = """
:root{--bg:#080d0b;--panel:#0f1813;--panel2:#17231d;--line:#1c2a23;--ink:#eef3ef;--muted:#9fb3a8;
--pitch:#7ad63a;--draw:#c9b458;--dbar:#6d7a73;--away:#4aa3f0;--bad:#e5675e}
*{box-sizing:border-box;margin:0;padding:0;min-width:0}
body{background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--pitch);text-decoration:none}a:hover{text-decoration:underline}
.tlink{color:var(--ink);text-decoration:underline;text-decoration-color:rgba(122,214,58,.45);text-underline-offset:3px}
.tlink:hover{color:var(--pitch)}
.more{display:inline-block;margin-top:8px;font-size:13px;font-weight:600}
.scores{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;margin-top:6px}
.scores div{background:var(--panel2);border-radius:12px;padding:10px 4px;text-align:center}
.scores b{display:block;font:700 20px/1 "Barlow Condensed",sans-serif}.scores span{font-size:12px;color:var(--muted)}
.vs{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:16px;margin:16px 0 6px;
  padding:20px 22px;background:radial-gradient(120% 140% at 0% 0%,#15291c 0%,var(--panel) 60%);border:1px solid #24372d;border-radius:22px}
.vs .t{display:flex;align-items:center;gap:12px}.vs .t.r{justify-content:flex-end}
.bdg{flex:none;display:inline-grid;place-items:center;width:40px;height:40px;border-radius:12px;font:700 12px Inter,sans-serif;letter-spacing:.3px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.18)}
.bdg.sm{width:28px;height:28px;border-radius:8px;font-size:9.5px}
.vs .t{font:700 26px/1.1 "Barlow Condensed",sans-serif;overflow-wrap:anywhere}.vs .t.r{text-align:right}
.vs .t a{color:var(--ink);text-decoration:none}.vs .t a:hover{color:var(--pitch)}
.vs .s{font:700 36px/1 "Barlow Condensed",sans-serif;color:var(--pitch);white-space:nowrap;text-align:center;padding:0 4px}
@media(max-width:520px){.vs{gap:10px;padding:16px 12px}.vs .t{font-size:20px;flex-direction:column;gap:6px;text-align:center}.vs .t.r{flex-direction:column;justify-content:center;text-align:center}
  .vs .t.long{font-size:17px}.vs .s{font-size:28px}.bdg{width:36px;height:36px}.vs .t.r .bdg{order:-1}}
.sq{columns:2 240px;column-gap:24px;font-size:14px}.sq li{list-style:none;padding:4px 0;break-inside:avoid}
.sq li span{color:var(--muted);font-size:12px}
.sqh{font:600 13px Inter,sans-serif;color:var(--muted);margin:12px 0 4px;column-span:all}
main{max-width:820px;margin:0 auto;padding:28px 20px 48px}
h1{font:700 40px/1.05 "Barlow Condensed","Arial Narrow",sans-serif;letter-spacing:.3px;text-wrap:balance}
h2{font:600 20px/1.2 "Barlow Condensed","Arial Narrow",sans-serif;letter-spacing:.6px;text-transform:uppercase;
color:var(--muted);margin:30px 0 10px}
.sub{color:var(--muted);margin-top:6px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:16px 18px;margin-bottom:12px}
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
@media(max-width:420px){table{font-size:13px}td,th{padding:8px 4px}th{letter-spacing:.2px}}
.res{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:6px;font-weight:700;font-size:12px}
.res.W{background:var(--pitch);color:#06210f}.res.D{background:var(--draw);color:#211c06}.res.L{background:var(--bad);color:#250705}
.bar{display:flex;gap:3px;height:8px;border-radius:999px;overflow:hidden;margin-top:12px}
.bar .h{background:var(--pitch)}.bar .d{background:var(--dbar)}.bar .a{background:var(--away)}
.legend{display:flex;justify-content:space-between;font-size:12.5px;color:var(--muted);margin-top:8px}
.legend b{color:var(--ink);font-size:15px;margin-right:4px}.legend .pk{color:var(--ink)}.legend .pk b{color:var(--pitch)}
.mt{display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--muted)}
.teams{columns:2 220px;column-gap:24px;padding:0}.teams li{list-style:none;padding:5px 0;break-inside:avoid;display:flex;align-items:center;gap:10px}
.prose p{margin:0 0 14px;max-width:68ch}.prose ul{margin:0 0 14px 20px;max-width:66ch}.prose li{margin:5px 0}
.prose h2{margin-top:34px}
.feat{display:inline-block;margin:10px 0 0;padding:4px 12px;border-radius:999px;background:rgba(122,214,58,.14);color:var(--pitch);font-weight:700;font-size:13px;letter-spacing:.4px;text-transform:uppercase}
.article h3{margin:22px 0 8px;font-size:18px}.article h3:first-child{margin-top:4px}
table.cmp{width:100%;margin:4px 0 16px}table.cmp th{font-size:13px}table.cmp td:first-child{color:var(--muted)}
.flist a{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid var(--line);color:inherit;text-decoration:none}
.flist a:last-child{border-bottom:0}.flist b{color:var(--pitch)}
.news .nh{display:flex;justify-content:space-between;gap:10px;font-size:12px;color:var(--muted);margin-bottom:6px}
.news .tag{font-weight:700;color:var(--pitch);text-transform:uppercase;letter-spacing:.4px;font-size:11px}
.news.upset .tag{color:#e8b04a}.news.table .tag,.news.leader .tag{color:#5aa9e6}.news p{margin:0;line-height:1.5}
.news .more{display:inline-block;margin-top:8px;font-size:13px;font-weight:600;color:var(--pitch)}
.chart{width:100%;height:auto;max-height:300px;display:block}
.note{font-size:13px;color:var(--muted);margin-top:8px}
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


def tips_head():
    if not TIPS_API_URL:
        return ""
    return f'<meta name="gsl-tips" content="{E(TIPS_API_URL)}"><script defer src="/assets/tips.js?v=1"></script>'


def tip_box(m):
    """Közösségi tipp doboz (csak ha be van állítva a Worker, és a meccs nem maradt el)."""
    if not TIPS_API_URL or m["status"] in ("POSTPONED", "CANCELLED", "SUSPENDED"):
        return ""
    return f'<div class="ctip" data-id="{int(m["id"])}" data-ko="{E(m["date"])}"></div>'


def head(lang, title, desc, path, alt_path, extra="", og=None):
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
<meta property="og:image" content="{BASE_URL}{og or "/assets/og-image.png"}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/icon-32.png">
<link rel="apple-touch-icon" href="/assets/icon-180.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
{analytics()}{tips_head()}{extra}"""


FLAG_HU = ('<svg width="18" height="12" viewBox="0 0 6 4" aria-hidden="true"><rect width="6" height="4" fill="#fff"/>'
           '<rect width="6" height="1.34" fill="#CD2A3E"/><rect y="2.66" width="6" height="1.34" fill="#436F4D"/></svg>')
FLAG_EN = ('<svg width="18" height="12" viewBox="0 0 60 40" aria-hidden="true"><rect width="60" height="40" fill="#012169"/>'
           '<path d="M0,0 L60,40 M60,0 L0,40" stroke="#fff" stroke-width="8"/>'
           '<path d="M0,0 L60,40 M60,0 L0,40" stroke="#C8102E" stroke-width="3"/>'
           '<path d="M30,0 V40 M0,20 H60" stroke="#fff" stroke-width="12"/>'
           '<path d="M30,0 V40 M0,20 H60" stroke="#C8102E" stroke-width="7"/></svg>')
LANGSW_CSS = (".langsw{display:inline-flex;border:1px solid var(--line);border-radius:999px;overflow:hidden;flex:none}"
              ".langsw a{display:flex;align-items:center;gap:6px;padding:5px 10px;font:600 12px Inter,sans-serif;"
              "color:var(--muted);text-decoration:none;min-height:30px}"
              ".langsw a svg{border-radius:2px;flex:none}"
              ".langsw a.on{background:var(--panel2);color:var(--ink);box-shadow:inset 0 -2px var(--pitch)}"
              ".langsw a:not(.on):hover{color:var(--ink)}"
              "@media(max-width:520px){.langsw a{padding:5px 8px}.langsw a span{display:none}}")


def lang_switch(lang, hu_path, en_path):
    """HU | EN kapcsoló zászlókkal; az aktuális nyelv kiemelve."""
    a = lambda code, href, flag: (f'<a href="{href}" hreflang="{code}" lang="{code}" class="{"on" if code == lang else ""}"'
                                  f'{" aria-current=\"true\"" if code == lang else ""}>{flag}<span>{code.upper()}</span></a>')
    return f'<div class="langsw" role="group" aria-label="Nyelv / Language">{a("hu", hu_path, FLAG_HU)}{a("en", en_path, FLAG_EN)}</div>'


def page(lang, title, desc, path, alt_path, body, active="", jsonld=None, noindex=False, og=None):
    t = T[lang]
    p = PATHS[lang]
    hu_path, en_path = (path, alt_path) if lang == "hu" else (alt_path, path)
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    league_links = " · ".join(f'<a href="{p["league"].format(LEAGUE_SLUG.get(c, c.lower()))}">{E(comp_name(c, lang))}</a>'
                              for c in comps_for(lang))
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
{head(lang, title, desc, path, alt_path, '<meta name="robots" content="noindex,follow">' if noindex else "", og)}
<style>{CSS}{LANGSW_CSS}{HEADER_CSS}</style>
{ld}
</head>
<body>
{site_header(lang, active, hu_path, en_path)}
<main>
{body}
</main>
{site_footer(lang)}
</body>
</html>
"""


def prob_bar(p, lang):
    t = T[lang]
    seg = lambda cls, v: f'<div class="{cls}" style="width:{max(v * 100, 3):.1f}%"></div>'
    lab = lambda k, v, txt: f'<span{" class=pk" if p.get("pick") == k else ""}><b>{pct(v)}</b>{E(txt)}</span>'
    return (f'<div class="bar" aria-hidden="true">{seg("h", p["p_home"])}{seg("d", p["p_draw"])}{seg("a", p["p_away"])}</div>'
            f'<div class="legend">{lab("1", p["p_home"], t["home"])}{lab("X", p["p_draw"], t["draw"])}{lab("2", p["p_away"], t["away"])}</div>')


def team_link(slug, name, lang):
    return f'<a class="tlink" href="{PATHS[lang]["team"].format(slug)}">{E(name)}</a>' if slug else E(name)


def match_link(m, lang, text):
    return f'<a href="{PATHS[lang]["match"].format(m["slug"])}">{text}</a>' if m.get("slug") else text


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


# ---------------------------------------------------------------- közös számítások
def _gfga(m, tid):
    return (m["hg"], m["ag"]) if m["home"] == tid else (m["ag"], m["hg"])


def _res(m, tid):
    gf, ga = _gfga(m, tid)
    return "W" if gf > ga else "D" if gf == ga else "L"


def team_form(tid, matches, before=None, n=5):
    done = [m for m in matches if m["status"] == "FINISHED" and m["hg"] is not None
            and tid in (m["home"], m["away"]) and (before is None or m["date"] < before)]
    return "".join(_res(m, tid) for m in done[-n:])


def standing_of(ctx, comp, slug):
    return next((r for g in ctx["standings"].get(comp, []) for r in g["rows"] if r.get("slug") == slug), None)


def pos_group(position):
    p = (position or "").lower()
    if "keeper" in p:
        return "gk"
    if "back" in p or "defen" in p:
        return "def"
    if "midfield" in p:
        return "mid"
    return "fwd"


def age_of(dob, now):
    try:
        d = datetime.fromisoformat(dob[:10])
        return now.year - d.year - ((now.month, now.day) < (d.month, d.day))
    except (TypeError, ValueError):
        return None


def squad_html(lang, sq, now):
    t = T[lang]
    if not sq or not sq.get("squad"):
        return ""
    groups = {"gk": [], "def": [], "mid": [], "fwd": []}
    for pl in sq["squad"]:
        groups[pos_group(pl.get("position"))].append(pl)
    out = f'<h2>{E(t["squad"])}</h2><div class="card">'
    if sq.get("coach"):
        out += f'<p class="note" style="margin:0 0 6px">{E(t["coach"])}: <b style="color:var(--ink)">{E(sq["coach"])}</b></p>'
    out += '<ul class="sq">'
    for k in ("gk", "def", "mid", "fwd"):
        if not groups[k]:
            continue
        out += f'<li class="sqh">{E(t["pos_" + k])}</li>'
        for pl in groups[k]:
            a = age_of(pl.get("dateOfBirth"), now)
            extra = " · ".join(x for x in (f"{a} {t['age']}" if a else "", pl.get("nationality") or "") if x)
            out += f'<li>{E(pl.get("name") or "")} <span>{E(extra)}</span></li>'
    return out + "</ul></div>"


def plural(word, n, lang):
    """Angolban egyes szám 1-nél ('1 goal'); a magyarban a szám után mindig egyes szám áll."""
    return word[:-1] if lang == "en" and n == 1 and word.endswith("s") else word


def scorers_html(lang, rows, limit=5, title=None):
    t = T[lang]
    if not rows:
        return ""
    rows = sorted(rows, key=lambda r: (-r["goals"], -r["assists"]))[:limit]
    out = f'<h2>{E(title or t["scorers"])}</h2><div class="card"><table><tbody>'
    for r in rows:
        out += (f'<tr><td>{E(r["name"] or "")}<div class="note" style="margin:0">{E(comp_name(r["comp"], lang))}</div></td>'
                f'<td class="r"><b>{r["goals"]}</b> {plural(t["goals"], r["goals"], lang)}</td>'
                f'<td class="r">{r["assists"]} {plural(t["assists"], r["assists"], lang)}</td></tr>')
    return out + "</tbody></table></div>"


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
    body = f'<h1 style="display:flex;align-items:center;gap:14px">{badge_html(team)}<span>{E(name)}</span></h1><p class="sub">{sub}</p>'

    # Automatikus összefoglaló (a fő bajnokság alapján)
    league = next((c for c in comps if c != "CL"), comps[0] if comps else None)
    info = {"name": name, "comp": comp_name(league, lang) if league else "", "form": team_form(tid, matches)}
    st0 = standing_of(ctx, league, slug) if league else None
    if st0:
        info.update(pos=st0["pos"], pts=st0["pts"])
    if tid in model.att:
        info.update(att=model.att[tid], dfn=model.dfn[tid])
    f0 = ctx["forecast"].get(league) if league else None
    r0 = next((r for r in f0["rows"] if r["id"] == tid), None) if f0 else None
    if r0:
        bits = [f'{t["zones"][zk]}: {pct(v)}' for (zk, _, _), v in zip(ZONES.get(league, []), r0["zones"]) if v >= 0.01]
        if bits:
            info["zone_text"] = (("Szezonvégi esélyei: " if lang == "hu" else "Season-end chances: ") + ", ".join(bits) + ".")
    summary = texts_auto.team_summary(lang, info)
    if summary:
        body += f'<div class="card" style="margin-top:16px"><p>{E(summary)}</p></div>'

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
            colors = ["#5cc400", "#5aa9e6", "#e5675e"]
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
                     f'<td class="r"><b>{match_link(m, lang, f"{gf}–{ga}")}</b></td></tr>')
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
                 f'{prob_bar(p, lang) if p else ""}'
                 f'{match_link(m, lang, E(t["details"]) + " →").replace("<a ", "<a class=more ") if m.get("slug") else ""}</div>')

    # Idei meccsek (belső linkek a meccsoldalakra)
    if done:
        body += f'<h2>{E(t["season_matches"])}</h2><div class="card"><table><tbody>'
        for m in reversed(done):
            gf, ga = _gfga(m, tid)
            home = m["home"] == tid
            opp_id = m["away"] if home else m["home"]
            opp = m["away_name"] if home else m["home_name"]
            body += (f'<tr><td style="width:36px"><span class="res {_res(m, tid)}">{t[_res(m, tid)]}</span></td>'
                     f'<td>{"" if home else "@ "}{team_link(slugs.get(opp_id), opp, lang)}<div class="note" style="margin:0">'
                     f'{E(comp_name(m["comp"], lang))} · {fmt_date(m["date"], lang, False)}</div></td>'
                     f'<td class="r"><b>{match_link(m, lang, f"{gf}–{ga}")}</b></td></tr>')
        body += "</tbody></table></div>"

    # Játékosok
    ta = [a for a in ctx.get("articles", []) if slug in a["teams"]][:3]
    if ta:
        body += f'<h2>{E(ART_T[lang]["on_team"])}</h2>' + article_cards(lang, ta)
    tn = [n for n in ctx["news"] if tid in (n.get("teams") or []) and n.get("type") != "article"][:5]
    if tn:
        body += f'<h2>{E(t["team_news"])}</h2>' + news_html(lang, tn)
    body += scorers_html(lang, ctx["scorers"].get(tid, []))
    body += squad_html(lang, ctx["squads"].get(tid), ctx["now"])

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
    thin = len(done) < 3 and not ctx["squads"].get(tid)
    return page(lang, title, t["team_desc"].format(t=name), p_self, p_alt, body, "teams", jsonld, noindex=thin)


def news_link(n, lang):
    lk = n.get("link") or {}
    if lk.get("m"):
        return PATHS[lang]["match"].format(lk["m"])
    if lk.get("t"):
        return PATHS[lang]["team"].format(lk["t"])
    if lk.get("a"):
        return PATHS[lang]["article"].format(lk["a"])
    return None


def news_html(lang, items, with_comp=True):
    t = T[lang]
    out = ""
    for n in items:
        href = news_link(n, lang)
        when = fmt_date(n["date"], lang, False)
        comp = (E(comp_name(n["comp"], lang)) + " · ") if with_comp and n.get("comp") in COMPETITIONS else ""
        out += (f'<div class="card news {E(n["type"])}"><div class="nh"><span class="tag">{E(t["news_types"].get(n["type"], ""))}</span>'
                f'<span>{comp}{E(when)}</span></div><p>{E(n.get(lang) or n["hu"])}</p>'
                + (f'<a class="more" href="{href}">{E(t["more"])} →</a>' if href else "") + "</div>")
    return out


def news_page(lang, ctx):
    t = T[lang]
    items = ctx["news"][:150]
    arts = ctx.get("articles") or []
    a_t = ART_T[lang]
    top = (f'<h2>{E(a_t["list"])}</h2>' + article_cards(lang, arts[:3]) +
           f'<p class="note"><a href="{PATHS[lang]["articles"]}">{E(a_t["all"])} →</a></p><h2>{E(t["news_h1"])}</h2>') if arts else ""
    items = [n for n in items if n.get("type") != "article"]
    body = (f'<h1>{E(t["news_h1"])}</h1><p class="sub">{E(t["news_intro"])}</p>' + top +
            (news_html(lang, items) if items else f'<div class="card"><p>{"Még nincs hír." if lang == "hu" else "No news yet."}</p></div>'))
    p_self, p_alt = PATHS[lang]["news"], PATHS["en" if lang == "hu" else "hu"]["news"]
    jsonld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": t["news_title"], "url": BASE_URL + p_self,
              "inLanguage": lang}
    return page(lang, f'{t["news_title"]} | {SITE_NAME}', t["news_desc"], p_self, p_alt, body, "news", jsonld,
                noindex=not items)


ART_T = {
    "hu": {"list": "Cikkek", "list_desc": "A GoalScoreLab saját cikkei: elemzések, vélemények és érdekességek a focistatisztikák világából.",
           "kind": "Cikk", "all": "Összes cikk", "none": "Még nincs cikk.", "about_match": "A cikkhez kapcsolódó meccs",
           "about_team": "Kapcsolódó csapat", "on_match": "Cikk erről a meccsről", "on_team": "Cikkek a csapatról"},
    "en": {"list": "Articles", "list_desc": "GoalScoreLab's own articles: analysis, opinion and curiosities from the world of football statistics.",
           "kind": "Article", "all": "All articles", "none": "No articles yet.", "about_match": "Match covered in this article",
           "about_team": "Related team", "on_match": "Article about this match", "on_team": "Articles about this team",
           "hu_only": "This article is currently available in Hungarian only.", "read_hu": "Read it in Hungarian"},
}


def article_cards(lang, arts):
    a_t = ART_T[lang]
    out = ""
    for a in arts:
        title = (a["title_en"] or a["title_hu"]) if lang == "en" and a["html_en"] else a["title_hu"]
        desc = a["desc_en"] if lang == "en" and a["html_en"] else a["desc_hu"]
        note = "" if lang == "hu" or a["html_en"] else " (HU)"
        out += (f'<div class="card news article"><div class="nh"><span class="tag">{E(a_t["kind"])}</span>'
                f'<span>{E(fmt_date(a["date"] + "T12:00:00+00:00", lang, False))}</span></div>'
                f'<p><b><a href="{PATHS[lang]["article"].format(a["slug"])}">{E(title)}{note}</a></b></p>'
                f'<p class="note" style="margin:6px 0 0">{E(desc)}</p></div>')
    return out


def articles_index(lang, ctx):
    a_t = ART_T[lang]
    arts = ctx["articles"]
    body = (f'<h1>{E(a_t["list"])}</h1><p class="sub">{E(a_t["list_desc"])}</p>' +
            (article_cards(lang, arts) or f'<div class="card"><p>{E(a_t["none"])}</p></div>'))
    p_self, p_alt = PATHS[lang]["articles"], PATHS["en" if lang == "hu" else "hu"]["articles"]
    jsonld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": a_t["list"], "url": BASE_URL + p_self,
              "inLanguage": lang}
    return page(lang, f'{a_t["list"]} | {SITE_NAME}', a_t["list_desc"], p_self, p_alt, body, "news", jsonld, noindex=not arts)


def article_page(lang, a, ctx):
    a_t = ART_T[lang]
    p_self, p_alt = PATHS[lang]["article"].format(a["slug"]), PATHS["en" if lang == "hu" else "hu"]["article"].format(a["slug"])
    hu_only = lang == "en" and not a["html_en"]
    title = a["title_hu"] if lang == "hu" or hu_only else (a["title_en"] or a["title_hu"])
    desc = a["desc_hu"] if lang == "hu" or hu_only else a["desc_en"]
    when = fmt_date(a["date"] + "T12:00:00+00:00", lang, False)
    body = (f'<p class="sub"><a href="{PATHS[lang]["articles"]}">{E(a_t["kind"])}</a> · {E(when)} · {SITE_NAME}</p>'
            f'<h1 style="margin-top:6px">{E(title)}</h1>')
    if hu_only:
        body += (f'<div class="card prose"><p>{E(a_t["hu_only"])}</p><p>{E(desc)}</p>'
                 f'<p><a href="{p_alt}" hreflang="hu" lang="hu">{E(a_t["read_hu"])} →</a></p></div>')
    else:
        body += f'<div class="card prose article">{a["html_hu"] if lang == "hu" else a["html_en"]}</div>'
    m = ctx["match_by_slug"].get(a.get("match") or "")
    ev = None
    if m:
        H, A = m["home_name"], m["away_name"]
        res = f' {m["hg"]}–{m["ag"]}' if m["status"] == "FINISHED" and m["hg"] is not None else ""
        body += (f'<h2>{E(a_t["about_match"])}</h2><div class="card"><p>{match_link(m, lang, E(f"{H} – {A}{res}"))}</p>'
                 f'<p class="note" style="margin:4px 0 0">{E(comp_name(m["comp"], lang))} · {fmt_date(m["date"], lang)}</p></div>')
        ev = BASE_URL + PATHS[lang]["match"].format(m["slug"]) + "#event"
    tms = [ctx["teams_by_slug"][sl] for sl in a["teams"] if sl in ctx["teams_by_slug"]]
    if tms:
        body += f'<h2>{E(a_t["about_team"])}</h2><ul class="teams">' + "".join(
            f'<li>{badge_html(tm, True)}{team_link(tm["slug"], tm["name"], lang)}</li>' for tm in tms) + "</ul>"
    others = [x for x in ctx["articles"] if x["slug"] != a["slug"]][:3]
    if others:
        body += f'<h2>{E(a_t["list"])}</h2>' + article_cards(lang, others)
    body += f'<p style="margin-top:16px"><a href="{PATHS[lang]["articles"]}">{E(a_t["all"])} →</a></p>'
    art = {"@type": "Article", "headline": title[:110], "description": desc, "datePublished": a["date"],
           "inLanguage": "hu" if hu_only else lang, "mainEntityOfPage": BASE_URL + p_self,
           "author": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL},
           "publisher": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL,
                         "logo": {"@type": "ImageObject", "url": BASE_URL + "/assets/icon-180.png"}},
           "image": BASE_URL + "/assets/og-image.png"}
    if ev:
        art["about"] = {"@id": ev}
    jsonld = {"@context": "https://schema.org", "@graph": [art, {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL + PATHS[lang]["home"]},
        {"@type": "ListItem", "position": 2, "name": a_t["list"], "item": BASE_URL + PATHS[lang]["articles"]},
        {"@type": "ListItem", "position": 3, "name": title, "item": BASE_URL + p_self}]}]}
    text = page(lang, f"{title}{' (in Hungarian)' if hu_only else ''} | {SITE_NAME}", desc, p_self, p_alt, body, "news",
                jsonld, noindex=hu_only)
    if not a["html_en"]:   # csak magyar cikk: ne hivatkozzunk angol változatra
        text = re.sub(r'<link rel="alternate" hreflang="en" href="[^"]*">\n', "", text)
    return text


def teams_index(lang, ctx):
    t = T[lang]
    body = f'<h1>{E(t["teams_title"])}</h1><p class="sub">{E(t["teams_desc"])}</p>'
    for c in comps_for(lang):
        rows = [r for g in ctx["standings"].get(c, []) for r in g["rows"] if r.get("slug")]
        if not rows:
            rows = sorted(({"team": tm["name"], "slug": tm["slug"]} for tm in ctx["teams"].values() if c in tm["comps"]),
                          key=lambda r: r["team"])
        if not rows:
            continue
        body += f'<h2><a href="{PATHS[lang]["league"].format(LEAGUE_SLUG.get(c, c.lower()))}">{E(comp_name(c, lang))}</a></h2><ul class="teams">' + "".join(
            f'<li>{badge_html(ctx["teams_by_slug"].get(r["slug"]), True)}{team_link(r["slug"], r["team"], lang)}</li>' for r in rows) + "</ul>"
    alt = PATHS["en" if lang == "hu" else "hu"]["teams"]
    return page(lang, f'{t["teams_title"]} | {SITE_NAME}', t["teams_desc"], PATHS[lang]["teams"], alt, body, "teams")


# ---------------------------------------------------------------- meccsoldal
def feature_blocks(lang, m, ctx, feat, info, pv=None):
    """Kiemelt meccs: cikkszerű elemzés adatai és szövege."""
    import featured as featured_mod
    from config import ZONES
    t = T[lang]
    matches, ss = ctx["matches"], ctx["season_start"]
    fin = m["status"] == "FINISHED" and m["hg"] is not None
    i = {"home": m["home_name"], "away": m["away_name"], "why": [w for w in feat.get("why", []) if w != "derby"],
         "derby": featured_mod.derby_name(m["comp"], m["home_name"], m["away_name"]),
         "pred": info.get("pred"), "result": info.get("result"),
         "h_pos": info.get("h_pos"), "h_pts": info.get("h_pts"), "a_pos": info.get("a_pos"), "a_pts": info.get("a_pts"),
         "zone_labels": t["zones"]}
    if m["comp"] != "CL":
        i["h_stats"] = texts_article.side_stats(matches, m["home"], m["comp"], ss, m["date"])
        i["a_stats"] = texts_article.side_stats(matches, m["away"], m["comp"], ss, m["date"])
        i["h_home"] = texts_article.side_stats(matches, m["home"], m["comp"], ss, m["date"], "home")
        i["a_away"] = texts_article.side_stats(matches, m["away"], m["comp"], ss, m["date"], "away")
    i["h_streak"] = texts_article.streak(matches, m["home"], m["date"])
    i["a_streak"] = texts_article.streak(matches, m["away"], m["date"])
    zones = ZONES.get(m["comp"], [])
    fh = ctx["fhist"].get(m["comp"], {})
    mday = fmt_iso_day(m["date"])
    days = sorted(fh)
    before = [d for d in days if d < mday]
    # a tét: a meccs előtti utolsó szezon-előrejelzés szerint
    if zones and m["comp"] != "CL":
        snap = fh.get(before[-1]) if before else None
        if not fin and ctx["forecast"].get(m["comp"]):
            cur = {r["id"]: r["zones"] for r in ctx["forecast"][m["comp"]]["rows"]}
            zh, za = cur.get(m["home"]), cur.get(m["away"])
        elif snap:
            zh = (snap.get(str(m["home"])) or [None])[1:] or None
            za = (snap.get(str(m["away"])) or [None])[1:] or None
        else:
            zh = za = None
        if zh and za:
            i["h_zones"] = {k: v for (k, _, _), v in zip(zones, zh)}
            i["a_zones"] = {k: v for (k, _, _), v in zip(zones, za)}
        if fin and before:
            after = [d for d in days if d >= mday]
            if after:
                b, a = fh[before[-1]], fh[after[0]]
                for side, tid in (("h", m["home"]), ("a", m["away"])):
                    vb, va = b.get(str(tid)), a.get(str(tid))
                    if vb and va:
                        k = max(range(len(zones)), key=lambda j: abs(va[j + 1] - vb[j + 1]))
                        i[f"{side}_move"] = (t["zones"].get(zones[k][0], zones[k][0]), vb[k + 1], va[k + 1])
    # góllövők: a két legjobb csapatonként, a csapat bajnoki góljainak arányával
    for side, tid in (("h", m["home"]), ("a", m["away"])):
        rows = [r for r in ctx["scorers"].get(tid, []) if r["comp"] == m["comp"] and r["goals"] >= 2]
        rows = sorted(rows, key=lambda r: (-r["goals"], -(r.get("assists") or 0)))[:2]
        gf = (i.get(f"{side}_stats") or {}).get("gf")
        i[f"{side}_scorers"] = [dict(r, share=(r["goals"] / gf if gf else None)) for r in rows]
    return texts_article.feature_article(lang, i, pv)


def fmt_iso_day(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ).date().isoformat()


def render_blocks(blocks, t, lang):
    out = f'<h2>{E(t["analysis"])}</h2><div class="card prose article">'
    for kind, val in blocks:
        if kind == "h":
            out += f"<h3>{E(val)}</h3>"
        elif kind == "p":
            out += f"<p>{E(val)}</p>"
        elif kind == "table":
            head, *rows = val
            out += ('<div style="overflow-x:auto"><table class="cmp"><thead><tr>' + "".join(
                f'<th{" class=r" if j else ""}>{E(c)}</th>' for j, c in enumerate(head)) + "</tr></thead><tbody>" +
                "".join("<tr>" + "".join(f'<td{" class=r" if j else ""}>{E(c)}</td>' for j, c in enumerate(r)) + "</tr>"
                        for r in rows) + "</tbody></table></div>")
    return out + (f'<p class="note">{E(t["generated"])} <a href="{PATHS[lang]["method"]}">{E(t["method"])}</a></p></div>')


def report_html(lang, m, det, p):
    import texts_report
    try:
        title, blocks = texts_report.report(lang, m, det, p)
    except Exception as exc:  # hiányos adat: a beszámoló kimarad, az oldal többi része elkészül
        print("Beszámoló kihagyva:", m["id"], exc)
        return ""
    out = (f'<h2>{"Meccsbeszámoló" if lang == "hu" else "Match report"}</h2><div class="card prose article">'
           f"<h3>{E(title)}</h3>")
    for kind, val in blocks:
        if kind == "p":
            out += f"<p>{E(val)}</p>"
        elif kind == "note":
            out += f'<p class="note">{E(val)}</p>'
        elif kind == "table":
            head, *rows = val
            out += ('<div style="overflow-x:auto"><table class="cmp"><thead><tr>' + "".join(
                f'<th{" class=r" if j else ""}>{E(c)}</th>' for j, c in enumerate(head)) + "</tr></thead><tbody>" +
                "".join("<tr>" + "".join(f'<td{" class=r" if j else ""}>{E(c)}</td>' for j, c in enumerate(r)) + "</tr>"
                        for r in rows) + "</tbody></table></div>")
    src = ("A beszámolót a program írta a meccs adataiból (gólok, lapok, statisztika)."
           if lang == "hu" else "This report was written automatically from the match data (goals, cards, statistics).")
    return out + f'<p class="note">{E(src)} <a href="{PATHS[lang]["method"]}">{E(T[lang]["method"])}</a></p></div>'


VIDEO_JS = ("<script>document.addEventListener('click',function(e){var b=e.target.closest('.vplay');if(!b)return;"
            "e.preventDefault();var f=document.createElement('iframe');f.src=b.dataset.embed;f.title=b.dataset.title||'';"
            "f.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';f.allowFullscreen=true;"
            "f.referrerPolicy='strict-origin-when-cross-origin';f.loading='lazy';b.replaceWith(f);});</script>")
VIDEO_CSS = ("<style>.vids{display:grid;gap:14px}.vid{padding:0;overflow:hidden}.vid .vbox{position:relative;"
             "aspect-ratio:16/9;background:#000}.vid iframe,.vid .vplay{position:absolute;inset:0;width:100%;height:100%;border:0}"
             ".vid .vplay{cursor:pointer;padding:0;background:#000 center/cover no-repeat;display:flex;align-items:center;"
             "justify-content:center}.vid .vplay span{width:68px;height:48px;border-radius:14px;background:rgba(0,0,0,.72);"
             "display:flex;align-items:center;justify-content:center}.vid .vplay span:after{content:'';border-left:20px solid #fff;"
             "border-top:12px solid transparent;border-bottom:12px solid transparent;margin-left:4px}"
             ".vid .vt{padding:10px 14px 12px;font-size:14px}.vid .vt small{display:block;color:var(--muted);margin-top:3px}</style>")


def videos_html(lang, mid):
    import highlights
    items = highlights.load(mid)
    if not items:
        return ""
    hu = lang == "hu"
    cat = {"match-highlights": ("Összefoglaló", "Highlights"), "goal-clip": ("Gól", "Goal"),
           "post-match-content": ("Meccs után", "After the match")}
    out = f'<h2>{"Videós összefoglaló" if hu else "Video highlights"}</h2>{VIDEO_CSS}<div class="vids">'
    for h in items:
        src = h.get("channel") or (h.get("source") or "").capitalize()
        label = cat.get(h["category"], ("Videó", "Video"))[0 if hu else 1]
        if h.get("embed"):
            bg = f' style="background-image:url({E(h["img"])})"' if h.get("img") else ""
            box = (f'<div class="vbox"><button type="button" class="vplay" data-embed="{E(h["embed"])}" data-title="{E(h["title"])}"'
                   f' aria-label="{E(("Lejátszás: " if hu else "Play: ") + h["title"])}"{bg}><span></span></button></div>')
        else:
            box = ""
        out += (f'<div class="card vid">{box}<div class="vt"><a href="{E(h["url"])}" rel="noopener nofollow" target="_blank">'
                f'{E(h["title"] or label)}</a><small>{E(label)} · {E(src)}'
                + (" · a lejátszás a videó oldaláról tölt be" if hu and box else " · plays from the video site" if box else "")
                + "</small></div></div>")
    note = ("A videókat a jogtulajdonosok tették közzé; az oldal csak beágyazza őket. Egyes videók egyes országokban nem érhetők el."
            if hu else "Videos are published by their rights holders; this site only embeds them. Some may be unavailable in some countries.")
    return out + f'</div><p class="note">{E(note)}</p>{VIDEO_JS}'


# A meccsoldal sablonjának változata. Ha a sablon változik (pl. új blokk), növeld: a már archivált
# (nem frissülő) meccsoldalak egyszer újragenerálódnak, így a régi oldalak is megkapják az új részeket.
MATCH_PAGE_VERSION = 32
MATCH_PAGE_MARK = f"<!-- gsl-match-v{MATCH_PAGE_VERSION} -->"
# A cikk-adatban a „dateModified” helyére a build() írja be a valódi utolsó változás napját.
DATEMOD_TOKEN = "@@DATEMOD@@"


def related_matches_html(lang, m, ctx):
    """Belső linkek: a forduló többi meccse és a két csapat következő meccsei (csak létező meccsoldalra)."""
    t = T[lang]
    hu = lang == "hu"
    slugs, matches = ctx["slugs"], ctx["matches"]
    d0 = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))

    def when(x):
        return datetime.fromisoformat(x["date"].replace("Z", "+00:00"))

    def row(x, note):
        fin = x["status"] == "FINISHED" and x.get("hg") is not None
        right = f'{x["hg"]}–{x["ag"]}' if fin else fmt_date(x["date"], lang)
        return (f'<tr><td>{match_link(x, lang, E(x["home_name"] + " – " + x["away_name"]))}'
                f'<div class="note" style="margin:0">{E(note)}</div></td><td class="r">{E(right)}</td></tr>')

    def table(rows):
        return '<div class="card"><table><tbody>' + "".join(rows) + "</tbody></table></div>"

    out = ""
    # a forduló többi meccse: ugyanaz a bajnokság és forduló (forduló nélkül: ±3 nap)
    same = [x for x in matches if x is not m and x.get("slug") and x["comp"] == m["comp"]
            and x["status"] != "CANCELLED"
            and ((x.get("matchday") == m.get("matchday") and x.get("stage") == m.get("stage")
                  and abs((when(x) - d0).days) <= 10) if m.get("matchday")
                 else abs((when(x) - d0).total_seconds()) <= 3 * 86400)]
    same.sort(key=lambda x: x["date"])
    if same:
        out += (f'<h2>{"A forduló többi meccse" if hu else "Other matches this round"}</h2>'
                + table(row(x, fmt_date(x["date"], lang, False)) for x in same[:12]))
    # a két csapat következő meccsei (ennél a meccsnél későbbiek)
    rows, seen = [], {id(x) for x in same}
    for tid, nm in ((m["home"], m["home_name"]), (m["away"], m["away_name"])):
        nxt = sorted((x for x in matches if x.get("slug") and x is not m and id(x) not in seen
                      and x["date"] > m["date"] and tid in (x["home"], x["away"]) and x["status"] != "CANCELLED"),
                     key=lambda x: x["date"])[:2]
        for x in nxt:
            seen.add(id(x))
            rows.append(row(x, f'{nm} · {comp_name(x["comp"], lang)} · {fmt_date(x["date"], lang, False)}'))
    if rows:
        out += f'<h2>{"A csapatok következő meccsei" if hu else "Next matches of both teams"}</h2>' + table(rows)
    return out


def match_page(lang, m, ctx):
    t = T[lang]
    hist, model, matches, slugs = ctx["hist"], ctx["model"], ctx["matches"], ctx["slugs"]
    H, A = m["home_name"], m["away_name"]
    hs, as_ = slugs.get(m["home"]), slugs.get(m["away"])
    p = hist.get(m["id"])
    fin = m["status"] == "FINISHED" and m["hg"] is not None
    live = m["status"] in ("IN_PLAY", "PAUSED", "LIVE")
    comp = comp_name(m["comp"], lang)
    rnd = ""
    if m.get("matchday"):
        rnd = (f'{m["matchday"]}. forduló' if lang == "hu" else f'Matchday {m["matchday"]}')
    # számok a szöveghez
    season = [x for x in matches if x["date"] >= ctx["season_start"] and x["date"] < m["date"]
              and x["status"] == "FINISHED" and x["hg"] is not None]
    hh = [x for x in season if x["home"] == m["home"]]
    aa = [x for x in season if x["away"] == m["away"]]
    info = {"home": H, "away": A, "comp": comp, "round": rnd, "when": fmt_date(m["date"], lang),
            "venue": m.get("venue"), "pred": p,
            "h_form": team_form(m["home"], matches, m["date"]), "a_form": team_form(m["away"], matches, m["date"])}
    if m["comp"] != "CL":
        for side, sl in (("h", hs), ("a", as_)):
            st = standing_of(ctx, m["comp"], sl)
            if st:
                info[f"{side}_pos"], info[f"{side}_pts"] = st["pos"], st["pts"]
    if len(hh) >= 3 and len(aa) >= 3:
        info.update(h_gf_home=sum(x["hg"] for x in hh) / len(hh), h_ga_home=sum(x["ag"] for x in hh) / len(hh),
                    a_gf_away=sum(x["ag"] for x in aa) / len(aa), a_ga_away=sum(x["hg"] for x in aa) / len(aa))
    h2h = []
    for x in matches:
        if x["date"] < m["date"] and x["status"] == "FINISHED" and x["hg"] is not None and \
                {x["home"], x["away"]} == {m["home"], m["away"]}:
            gh, ga = _gfga(x, m["home"])
            h2h.append({"winner": "h" if gh > ga else "a" if gh < ga else "d",
                        "score": f'{x["home_name"]} {x["hg"]}–{x["ag"]} {x["away_name"]}',
                        "date": fmt_date(x["date"], lang, False), "m": x})
    info["h2h"] = h2h
    tops = None
    if not fin and m["home"] in model.att and m["away"] in model.att:
        from model import rest_days
        hr, ar = rest_days(ctx["ridx"], m["home"], m["date"]), rest_days(ctx["ridx"], m["away"], m["date"])
        tops, info["over25"], info["btts"] = model.top_scores(m["home"], m["away"], 5, m.get("stage") == "FINAL", hr, ar, comp=m["comp"])
    if fin:
        info["result"] = (m["hg"], m["ag"])
    feat = ctx["featured"].get(m["id"])
    pv = dict(texts_auto.match_preview(lang, info, labeled=True)) if feat else None
    paras = texts_auto.match_preview(lang, info)
    article = feature_blocks(lang, m, ctx, feat, info, pv) if feat else []

    # oldal
    pending = (not fin and not live and m["status"] not in ("POSTPONED", "CANCELLED")
               and (ctx["now"] - datetime.fromisoformat(m["date"].replace("Z", "+00:00"))).total_seconds() > 2.5 * 3600)
    centre = (f'{m["hg"]}–{m["ag"]}' if (fin or live) and m["hg"] is not None else "?–?" if pending
              else fmt_date(m["date"], lang).split(" ")[-1])
    body = (f'<p class="sub">{E(comp)}{" · " + E(rnd) if rnd else ""} · {fmt_date(m["date"], lang)}</p>'
            f'<h1 style="font-size:30px;margin-top:6px">{E(H)} – {E(A)}</h1>'
            f'<div class="vs"><div class="t{" long" if max(map(len, H.split())) > 9 else ""}">{badge_html(ctx["teams"].get(m["home"]))}{team_link(hs, H, lang)}</div><div class="s">{E(centre)}</div>'
            f'<div class="t r{" long" if max(map(len, A.split())) > 9 else ""}">{team_link(as_, A, lang)}{badge_html(ctx["teams"].get(m["away"]))}</div></div>')
    if feat:
        body += f'<p class="feat">★ {E(t["featured"])}</p>'
    if live:
        body += f'<p class="note">{E(t["live_note"])}</p>'
    if pending:
        body += ('<p class="note">' + ("Az eredmény még nem érkezett meg az adatforrástól. Amint megjön, az oldal automatikusan frissül."
                 if lang == "hu" else "The result has not arrived from the data source yet. The page will update automatically once it does.") + "</p>")
    det = None
    if fin:
        import texts_report
        det = texts_report.load(m["id"])
        if det:
            sl = texts_report.scorers_line(lang, m, det)
            if sl:
                body += f'<p class="note" style="text-align:center">{E(sl)}</p>'
            body += report_html(lang, m, det, p)
        body += videos_html(lang, m["id"])
    if article and fin:
        body += render_blocks(article, t, lang)
    if p and not p.get("void"):
        body += (f'<h2>{E(t["forecast"])}</h2><div class="card"><div class="mt"><span>{E(t["forecast"])}: '
                 f'<b style="color:var(--ink)">{E(p["score"])}</b></span><span>{E(t["xg"])}: '
                 f'{num(p["xg_home"], lang)}–{num(p["xg_away"], lang)}</span></div>{prob_bar(p, lang)}')
        if tops:
            body += (f'<p class="note" style="margin-top:14px">{E(t["top_scores"])}</p><div class="scores">' +
                     "".join(f'<div><b>{E(sc)}</b><span>{pct(v)}</span></div>' for sc, v in tops) + "</div>"
                     f'<div class="mt" style="margin-top:10px"><span>{E(t["over25"])}: <b style="color:var(--ink)">{pct(info["over25"])}</b></span>'
                     f'<span>{E(t["btts"])}: <b style="color:var(--ink)">{pct(info["btts"])}</b></span></div>'
                     f'<p class="note">{E(t["pick_note"])}</p>')
        if fin and p.get("result"):
            ok = p["result"]["hit"]
            verdict = ("✓ " + ("Talált" if lang == "hu" else "Correct")) if ok else ("✗ " + ("Nem talált" if lang == "hu" else "Wrong"))
            body += (f'<p style="margin-top:12px"><b style="color:{"var(--pitch)" if ok else "var(--bad)"}">{verdict}</b>'
                     f'{" · " + E(texts_auto.miss_text(lang, p["miss"], H, A)) if not ok and p.get("miss") else ""}</p>')
        body += f'<p class="note">{E(t["backfilled"] if p.get("backfilled") else t["frozen"]) if fin or live else ""}</p></div>'
    tb = tip_box(m)
    if tb:
        body += (f'<h2>{"Látogatók tippjei" if lang == "hu" else "Visitor picks"}</h2><div class="card">{tb}'
                 f'<p class="note" style="margin-top:10px">' + ("Regisztráció nélkül, névtelenül: csak a tippek száma látszik. A tippelés a kezdéskor lezárul."
                 if lang == "hu" else "Anonymous, no sign-up: only the number of picks is shown. Picking closes at kick-off.") + "</p></div>")
    if not article:
        body += (f'<h2>{E(t["preview"])}</h2><div class="card prose">' + "".join(f"<p>{E(x)}</p>" for x in paras) +
                 f'<p class="note">{E(t["generated"])} <a href="{PATHS[lang]["method"]}">{E(t["method"])}</a></p></div>')
    if article and not fin:
        body += render_blocks(article, t, lang)
    # forma
    rows = ""
    for tid, nm, sl in ((m["home"], H, hs), (m["away"], A, as_)):
        f = team_form(tid, matches, m["date"])
        rows += (f'<tr><td>{team_link(sl, nm, lang)}</td><td class="r">' +
                 "".join(f'<span class="res {c}" style="margin-left:4px">{t[c]}</span>' for c in f) + "</td></tr>")
    body += f'<h2>{E(t["form"])}</h2><div class="card"><table><tbody>{rows}</tbody></table></div>'
    if h2h:
        body += f'<h2>{E(t["h2h"])}</h2><div class="card"><table><tbody>' + "".join(
            f'<tr><td>{E(x["date"])}<div class="note" style="margin:0">{E(comp_name(x["m"]["comp"], lang))}</div></td>'
            f'<td class="r">{match_link(x["m"], lang, E(x["score"]))}</td></tr>' for x in reversed(h2h[-6:])) + "</tbody></table></div>"
    body += related_matches_html(lang, m, ctx)
    # kulcsjátékosok
    kp = [dict(r, name=f'{r["name"]} ({nm})') for tid, nm in ((m["home"], H), (m["away"], A))
          for r in sorted(ctx["scorers"].get(tid, []), key=lambda r: -r["goals"])[:2]]
    body += scorers_html(lang, kp, 4, t["key_players"])
    ma = [a for a in ctx.get("articles", []) if a.get("match") == m.get("slug")]
    if ma:
        body += f'<h2>{E(ART_T[lang]["on_match"])}</h2>' + article_cards(lang, ma)

    p_self = PATHS[lang]["match"].format(m["slug"])
    p_alt = PATHS["en" if lang == "hu" else "hu"]["match"].format(m["slug"])
    status = ("https://schema.org/EventScheduled")
    start = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))
    ev_id = BASE_URL + p_self + "#event"
    home_t, away_t = {"@type": "SportsTeam", "name": H}, {"@type": "SportsTeam", "name": A}
    venue = m.get("venue") or (f"{H} hazai pályája" if lang == "hu" else f"{H} home ground")
    event = {"@type": "SportsEvent", "@id": ev_id, "name": f"{H} – {A}", "sport": "Soccer",
             "description": t["match_desc"].format(h=H, a=A, d=fmt_date(m["date"], lang, False)),
             "startDate": start.isoformat(), "endDate": (start + timedelta(hours=2)).isoformat(),
             "eventStatus": status, "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
             "url": BASE_URL + p_self, "location": {"@type": "Place", "name": venue, "address": venue},
             "homeTeam": home_t, "awayTeam": away_t, "competitor": [home_t, away_t], "performer": [home_t, away_t],
             "organizer": {"@type": "SportsOrganization", "name": comp,
                           "url": BASE_URL + PATHS[lang]["league"].format(LEAGUE_SLUG.get(m["comp"], m["comp"].lower()))}}
    graph_extra = []
    if article:
        graph_extra.append({"@type": "Article", "headline": f"{H} – {A}: " + ("elemzés" if lang == "hu" else "match analysis"),
                            "datePublished": feat.get("decided"), "dateModified": DATEMOD_TOKEN,
                            "inLanguage": lang, "about": {"@id": ev_id},
                            "author": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL},
                            "publisher": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL},
                            "mainEntityOfPage": BASE_URL + p_self})
    jsonld = {"@context": "https://schema.org", "@graph": [event] + graph_extra + [{"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL + PATHS[lang]["home"]},
        {"@type": "ListItem", "position": 2, "name": comp, "item": BASE_URL + PATHS[lang]["home"]},
        {"@type": "ListItem", "position": 3, "name": f"{H} – {A}", "item": BASE_URL + p_self}]}]}
    d = fmt_date(m["date"], lang, False)
    # Cím és leírás a keresőkhöz: lejátszott meccsnél rögtön a végeredmény, előtte az esélyek
    hu = lang == "hu"
    score = f'{m["hg"]}–{m["ag"]}' if fin and m["hg"] is not None else None
    if score:
        goals = (m["hg"] + m["ag"]) > 0
        what = (("gólok, statisztikák, beszámoló" if goals else "statisztikák, beszámoló") if det else "eredmény, statisztikák") \
            if hu else (("goals, stats, match report" if goals else "stats, match report") if det else "result and stats")
        title = f"{H} – {A} {score}: {what} ({d}) | {SITE_NAME}" if hu else f"{H} vs {A} {score}: {what} ({d}) | {SITE_NAME}"
        desc = f"{H} – {A} {score} ({d})." if hu else f"{H} {score} {A} ({d})."
        if det:
            import texts_report
            sl = texts_report.scorers_line(lang, m, det)
            if sl:
                desc += " " + sl
        desc += (" Statisztikák, meccsbeszámoló, és hogy mit várt a statisztikai modell." if hu
                 else " Stats, match report and what the statistical model expected.")
    else:
        title = (f"{H} – {A} előrejelzés, esélyek, statisztikák ({d}) | {SITE_NAME}" if hu
                 else f"{H} vs {A} prediction and stats ({d}) | {SITE_NAME}")
        desc = t["match_desc"].format(h=H, a=A, d=d)
        if p and not p.get("void"):
            ph, pd, pa = (round(p[k] * 100) for k in ("p_home", "p_draw", "p_away"))
            desc += (f" A modell esélyei: hazai {ph}%, döntetlen {pd}%, vendég {pa}%." if hu
                     else f" Model probabilities: home {ph}%, draw {pd}%, away {pa}%.")
    thin = not p and not fin
    og = f'/og/{m["slug"]}.png' if m["slug"] in ctx.get("og", ()) else None
    body += MATCH_PAGE_MARK
    return page(lang, title, desc, p_self, p_alt, body, "home", jsonld, noindex=thin, og=og)


# ---------------------------------------------------------------- bajnokságoldal
def league_page(lang, code, ctx):
    t = T[lang]
    cname = comp_name(code, lang)
    slugs, hist = ctx["slugs"], ctx["hist"]
    ms = [m for m in ctx["matches"] if m["comp"] == code and m["date"] >= ctx["season_start"]]
    up = [m for m in ms if m["status"] in ("SCHEDULED", "TIMED")][:10]
    done = [m for m in ms if m["status"] == "FINISHED" and m["hg"] is not None][-10:]
    f = ctx["forecast"].get(code)
    groups = ctx["standings"].get(code, [])
    body = f'<h1>{E(t["league_title"].format(c=cname))}</h1>'
    # automatikus bevezető
    intro = []
    rows = groups[0]["rows"] if groups else []
    if len(rows) >= 2:
        a, b = rows[0], rows[1]
        gap = a["pts"] - b["pts"]
        if lang == "hu":
            intro.append(f'{texts_auto.art(cname, True)} {cname} élén {a["team"]} áll {a["pts"]} ponttal, {gap} ponttal megelőzve {b["team"]} csapatát.'
                         if gap else f'{texts_auto.art(cname, True)} {cname} élén {a["team"]} és {b["team"]} holtversenyben áll, {a["pts"]} ponttal.')
        else:
            intro.append(f'{a["team"]} lead {texts_auto.the(cname)} on {a["pts"]} points, {gap} clear of {b["team"]}.'
                         if gap else f'{a["team"]} and {b["team"]} are level at the top of {texts_auto.the(cname)} on {a["pts"]} points.')
    if f and f["rows"]:
        z = ZONES.get(code, [])
        if z:
            top = max(f["rows"], key=lambda r: r["zones"][0])
            zl = t["zones"][z[0][0]]
            goal_en = {"title": "to win the title", "top8": "to finish in the top 8", "top4": "to finish in the top 4",
                       "top3": "to finish in the top 3", "advance": "to qualify"}.get(z[0][0], f"to finish in the {zl} zone")
            intro.append((f'A modell szerint {top["team"]} esélye a legnagyobb ({zl}: {pct(top["zones"][0])}).') if lang == "hu"
                         else f'The model rates {top["team"]} as most likely {goal_en} ({pct(top["zones"][0])}).')
            rel = [i for i, (k, _, _) in enumerate(z) if k == "releg"]
            if rel:
                cands = sorted(f["rows"], key=lambda r: -r["zones"][rel[0]])[:3]
                names = ", ".join(r["team"] for r in cands)
                intro.append(f'A kiesés legnagyobb esélyesei: {names}.' if lang == "hu" else f'Most at risk of relegation: {names}.')
    if intro:
        body += f'<div class="card" style="margin-top:16px"><p>{E(" ".join(intro))}</p></div>'
    # kiemelt meccsek (a következők és az elmúlt hét)
    lo = (ctx["now"] - timedelta(days=7)).isoformat()
    fl = [x for x in ms if x["id"] in ctx["featured"] and x.get("slug") and x.get("page_active") and x["date"] >= lo[:19]]
    if fl:
        body += f'<h2>{E(t["featured_list"])}</h2><div class="card flist">' + "".join(
            match_link(x, lang, f'<span>{E(x["home_name"])} – {E(x["away_name"])}</span>'
                       f'<b>{E(str(x["hg"]) + "–" + str(x["ag"])) if x["status"] == "FINISHED" and x["hg"] is not None else fmt_date(x["date"], lang)}</b>')
            for x in fl[:6]) + "</div>"
    # következő meccsek
    if up:
        body += f'<h2>{E(t["upcoming_round"])}</h2>'
        for m in up:
            p = hist.get(m["id"])
            body += (f'<div class="card"><div class="mt"><span>{fmt_date(m["date"], lang)}</span>'
                     f'<span>{E(p["score"]) if p else ""}</span></div>'
                     f'<div style="font-weight:600;margin-top:6px">{team_link(slugs.get(m["home"]), m["home_name"], lang)} – '
                     f'{team_link(slugs.get(m["away"]), m["away_name"], lang)}</div>{prob_bar(p, lang) if p else ""}'
                     f'{match_link(m, lang, E(t["details"]) + " →").replace("<a ", "<a class=more ") if m.get("slug") else ""}</div>')
    # tabella
    for g in groups:
        body += (f'<h2>{E(t["table"])}{" · " + E(g["group"]) if g.get("group") else ""}</h2><div class="card" style="overflow-x:auto">'
                 f'<table><thead><tr><th>#</th><th>{E(t["teams"])}</th><th class="r">M</th><th class="r">+/-</th><th class="r">P</th></tr></thead><tbody>' +
                 "".join(f'<tr><td>{r["pos"]}</td><td>{team_link(r.get("slug"), r["team"], lang)}</td><td class="r">{r["p"]}</td>'
                         f'<td class="r">{r["gf"] - r["ga"]:+d}</td><td class="r"><b>{r["pts"]}</b></td></tr>' for r in g["rows"]) +
                 "</tbody></table></div>")
    # szezonvégi esélyek
    if f:
        zs = ZONES.get(code, [])
        body += (f'<h2>{E(t["season_odds"])}</h2><div class="card" style="overflow-x:auto"><table><thead><tr><th>{E(t["teams"])}</th>'
                 f'<th class="r">{E(t["exp_pts"].split(" ")[0].capitalize() if lang == "hu" else "Exp. pts")}</th>' +
                 "".join(f'<th class="r">{E(t["zones"][k])}</th>' for k, _, _ in zs) + "</tr></thead><tbody>" +
                 "".join(f'<tr><td>{team_link(r.get("slug"), r["team"], lang)}</td><td class="r">{num(r["pts_exp"], lang, 1)}</td>' +
                         "".join(f'<td class="r">{pct(v)}</td>' for v in r["zones"]) + "</tr>" for r in f["rows"]) +
                 "</tbody></table></div>")
        if f.get("unscheduled"):
            u = f["unscheduled"]
            body += ('<p class="note">' + E(f"A hátralévő meccsek közül {u} párosítását és helyszínét még nem tették közzé. "
                     "Ezeket a modell semleges pályán számolja, amíg ki nem írják őket, ezért az esélyek kicsit bizonytalanabbak."
                     if lang == "hu" else f"The fixtures and venues of {u} remaining matches have not been published yet. "
                     "Until they are, the model counts them as played on neutral ground, so these chances are a little less certain.") + "</p>")
    # góllövők
    sc = [dict(r, name=f'{r["name"]} ({ctx["teams"].get(tid, {}).get("name", "")})') for tid, lst in ctx["scorers"].items()
          for r in lst if r["comp"] == code]
    body += scorers_html(lang, sc, 15)
    # legutóbbi eredmények
    if done:
        body += f'<h2>{E(t["recent"])}</h2><div class="card"><table><tbody>'
        for m in reversed(done):
            score = f'{m["hg"]}–{m["ag"]}'
            body += (f'<tr><td>{team_link(slugs.get(m["home"]), m["home_name"], lang)} – '
                     f'{team_link(slugs.get(m["away"]), m["away_name"], lang)}'
                     f'<div class="note" style="margin:0">{fmt_date(m["date"], lang, False)}</div></td>'
                     f'<td class="r"><b>{match_link(m, lang, score)}</b></td></tr>')
        body += "</tbody></table></div>"
    sl = LEAGUE_SLUG.get(code, code.lower())
    p_self, p_alt = PATHS[lang]["league"].format(sl), PATHS["en" if lang == "hu" else "hu"]["league"].format(sl)
    jsonld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": SITE_NAME, "item": BASE_URL + PATHS[lang]["home"]},
        {"@type": "ListItem", "position": 2, "name": cname, "item": BASE_URL + p_self}]}
    short = f"{cname} tabella és előrejelzés" if lang == "hu" else f"{cname} table and predictions"
    return page(lang, f'{short} | {SITE_NAME}', t["league_desc"].format(c=cname),
                p_self, p_alt, body, "", jsonld)


ABOUT = {
    "hu": ("Rólunk", "Ki és miért készíti a GoalScoreLab-ot.", """
<h1>Rólunk</h1>
<div class="prose" style="margin-top:16px">
<p>A GoalScoreLab mögött egy focirajongó áll, aki szereti egy helyen, egyben átlátni a dolgokat. Az eredmények, a tabellák, a forma és az esélyek általában szét vannak szórva több oldalon. Ez az oldal azért készült, hogy mindez egy helyen, áttekinthetően legyen elérhető.</p>
<p>Az oldal a legnépszerűbb bajnokságokat követi: a Premier League-et, a Bajnokok Ligáját, a La Ligát, a Serie A-t, a Bundesligát, a Ligue 1-et és az NB I-et. Minden meccsre statisztikai előrejelzés készül, és a szezon végéig hátralévő meccsek alapján a végső helyezések esélyeit is kiszámoljuk.</p>
<h2>Amire figyelünk</h2>
<ul>
<li><b>Átláthatóság:</b> a <a href="/hogyan-szamolunk/">Hogyan számolunk?</a> oldalon közérthetően leírjuk a módszert.</li>
<li><b>Őszinteség:</b> minden előrejelzés a meccs kezdésekor befagy, és a „Pontosság” fülön bárki láthatja, milyen arányban talált a modell.</li>
<li><b>Függetlenség:</b> az oldal nem fogadási oldal, nem ajánl fogadóirodát, és az előrejelzések statisztikai becslések, nem tanácsok.</li>
<li><b>Frissesség:</b> az adatok a nap folyamán automatikusan frissülnek, általában 30–60 percenként.</li>
</ul>
<p>Az adatok forrása a football-data.org. Az NB I adatai és a meccsbeszámolók részletei (gólok, lapok, statisztikák) a Highlightlytól származnak.</p>
<h2>Adatvédelem</h2>
<p>Az oldal nem kér regisztrációt, és nem gyűjt személyes adatot. A látogatottságot a GoatCounter méri, süti és személyes azonosítás nélkül.</p>
<p>A közösségi tippelés névtelen. A böngésződ egy véletlenszerű azonosítót kap, amelyet csak a te eszközöd tárol (a böngésző helyi tárhelyén). Ez biztosítja, hogy egy meccsre egy tipped legyen, amit kezdésig módosíthatsz. A szerveren csak a meccs azonosítója, ez a véletlen azonosító, a tipp és az időpont kerül tárolásra: név, e-mail-cím vagy IP-cím nem. Az oldalon csak az összesített számok jelennek meg. A böngésző adatainak törlésével az azonosító is törlődik.</p>
<p>Kapcsolat: <a href="mailto:goalscorelab@gmail.com">goalscorelab@gmail.com</a></p>
</div>"""),
    "en": ("About", "Who makes GoalScoreLab and why.", """
<h1>About</h1>
<div class="prose" style="margin-top:16px">
<p>GoalScoreLab is made by a football fan who likes to see everything together, in one place. Results, tables, form and probabilities are usually scattered across many sites – this site brings them together in one clear view.</p>
<p>It follows the most popular competitions: the Premier League, the Champions League, La Liga, Serie A, the Bundesliga, Ligue 1 and Hungary's NB I. Every match gets a statistical forecast, and the remaining fixtures are simulated to estimate how the season will end.</p>
<h2>What we care about</h2>
<ul>
<li><b>Transparency:</b> the <a href="/en/methodology/">How it works</a> page explains the method in plain language.</li>
<li><b>Honesty:</b> every forecast is frozen at kick-off, and anyone can check the hit rate on the “Accuracy” tab.</li>
<li><b>Independence:</b> this is not a betting site, it recommends no bookmakers, and forecasts are statistical estimates, not advice.</li>
<li><b>Freshness:</b> data updates automatically throughout the day, usually every 30–60 minutes.</li>
</ul>
<p>Data sources: football-data.org. Hungary's NB I data and the details used in match reports (goals, cards, statistics) come from Highlightly.</p>
<h2>Privacy</h2>
<p>The site needs no sign-up and collects no personal data. Visits are counted by GoatCounter, without cookies or personal identification.</p>
<p>Visitor picks are anonymous. Your browser gets a random identifier that is stored only on your device (in the browser's local storage). It makes sure you have one pick per match, which you can change until kick-off. The server stores only the match ID, this random identifier, the pick and the time: no name, email or IP address. Only totals are shown on the site. Clearing your browser data removes the identifier.</p>
<p>Contact: <a href="mailto:goalscorelab@gmail.com">goalscorelab@gmail.com</a></p>
</div>"""),
}


def about_page(lang):
    title, desc, body = ABOUT[lang]
    return page(lang, f"{title} | {SITE_NAME}", desc, PATHS[lang]["about"], PATHS["en" if lang == "hu" else "hu"]["about"], body)


from texts_method import method as method_text  # noqa: E402

def method_page(lang):
    from model import load_params
    title, desc, body = method_text(lang, load_params())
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
                f'<div class="score time">{match_link(m, lang, "–" if not p else E(p["score"]))}</div>'
                f'<div class="team r"><span>{team_link(m.get("away_slug"), m["away_name"], lang)}</span></div></div></div>')
    return out


def app_footer(lang):
    return site_footer(lang)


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
               .replace("{{LANGSW_CSS}}", LANGSW_CSS)
               .replace("{{FOOTER}}", app_footer(lang))
               .replace("{{HEADER_CSS}}", HEADER_CSS)
               .replace("{{HEADER}}", site_header(lang, "home", PATHS["hu"]["home"], PATHS["en"]["home"])))


# ---------------------------------------------------------------- összeállítás
def copy_static():
    """A static/ mappa (logó, ikonok, megosztási kép) másolása a kész oldalba."""
    n = 0
    src = ROOT / "static"
    for f in src.rglob("*") if src.exists() else []:
        if f.is_file():
            dst = SITE_DIR / f.relative_to(src)
            if not dst.exists() or dst.read_bytes() != f.read_bytes():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dst)
                n += 1
    return n


def settle_datemod(f, text, today):
    """A „dateModified” csak valódi tartalmi változáskor lép a mai napra (különben marad a régi dátum)."""
    if DATEMOD_TOKEN not in text:
        return text
    if f.exists():
        old = f.read_text(encoding="utf-8")
        mm = re.search(r'"dateModified": "(\d{4}-\d{2}-\d{2})"', old)
        if mm and text.replace(DATEMOD_TOKEN, mm.group(1)) == old:
            return old
    return text.replace(DATEMOD_TOKEN, today)


def build(payload, matches, teams, model, hist, fhist, season_start, now, scorers=None, squads=None, featured=None, news=None,
          articles=None):
    from run import load_json, write_if_changed
    from model import rest_days_index
    active = {tid: t for tid, t in teams.items() if t["comps"]}
    ctx = {"matches": matches, "hist": hist, "model": model, "forecast": payload["forecast"],
           "standings": payload["standings"], "fhist": fhist, "season_start": season_start,
           "teams": active, "slugs": {tid: t["slug"] for tid, t in teams.items()},
           "scorers": scorers or {}, "squads": squads or {}, "now": now, "ridx": rest_days_index(matches),
           "featured": {int(k): v for k, v in (featured or {}).items() if v.get("on")}, "news": news or [],
           "teams_by_slug": {tm["slug"]: tm for tm in teams.values()}, "articles": articles or [],
           "match_by_slug": {m["slug"]: m for m in matches if m.get("slug")}}
    changed = copy_static()
    # megosztási képek (nem kerülnek a repóba; Pillow nélkül kimaradnak)
    ctx["og"] = set()
    try:
        import og_images
        if og_images.AVAILABLE:
            for m in matches:
                if m.get("slug") and m.get("page_active"):
                    og_images.render(m, hist.get(m["id"]), SITE_DIR / "og" / f'{m["slug"]}.png', m["id"] in ctx["featured"])
                    ctx["og"].add(m["slug"])
    except Exception as exc:  # a kép nem kötelező: hiba esetén az általános képet használjuk
        print("Megosztási képek kihagyva:", exc)
        ctx["og"] = set()
    today = now.astimezone(TZ).date().isoformat()
    lm_path = ROOT / "data" / "lastmod.json"
    lastmod = load_json(lm_path, {})
    pairs = []   # (hu_path, en_path, indexelhető?)
    for kind in ("home", "news", "teams", "method", "about", "articles"):
        pairs.append((PATHS["hu"][kind], PATHS["en"][kind], kind))
    for a in ctx["articles"]:
        pairs.append((PATHS["hu"]["article"].format(a["slug"]), PATHS["en"]["article"].format(a["slug"]), ("article", a)))
    for c in COMPETITIONS:
        sl = LEAGUE_SLUG.get(c, c.lower())
        pairs.append((PATHS["hu"]["league"].format(sl), PATHS["en"]["league"].format(sl), ("league", c)))
    for team in active.values():
        pairs.append((PATHS["hu"]["team"].format(team["slug"]), PATHS["en"]["team"].format(team["slug"]), ("team", team)))
    for m in matches:
        if m.get("page_active"):
            pairs.append((PATHS["hu"]["match"].format(m["slug"]), PATHS["en"]["match"].format(m["slug"]), ("match", m)))

    sitemap_items = []
    for hu, en, kind in pairs:
        indexable = True
        idx = {}
        for lang, path in (("hu", hu), ("en", en)):
            if kind == "home":
                text = app_page(lang, payload)
            elif kind == "teams":
                text = teams_index(lang, ctx)
            elif kind == "method":
                text = method_page(lang)
            elif kind == "about":
                text = about_page(lang)
            elif kind == "news":
                text = news_page(lang, ctx)
            elif kind == "articles":
                text = articles_index(lang, ctx)
            elif kind[0] == "article":
                text = article_page(lang, kind[1], ctx)
            elif kind[0] == "league":
                text = league_page(lang, kind[1], ctx)
            elif kind[0] == "team":
                text = team_page(lang, kind[1], ctx)
            else:
                text = match_page(lang, kind[1], ctx)
            text = settle_datemod(SITE_DIR / path.strip("/") / "index.html", text, today)
            if write_if_changed(SITE_DIR / path.strip("/") / "index.html", text):
                changed += 1
                lastmod[path] = today
            idx[lang] = 'name="robots" content="noindex' not in text
            if not idx[lang]:
                indexable = False
        if indexable:
            sitemap_items.append((hu, en))
        elif isinstance(kind, tuple) and kind[0] == "article" and idx.get("hu"):
            sitemap_items.append((hu, None))   # csak magyarul elérhető cikk
    # archív meccsoldalak (már nem frissülnek, de a sitemapben maradnak)
    active_slugs = {m["slug"] for m in matches if m.get("page_active")}
    for m in matches:
        if m.get("slug") and m["slug"] not in active_slugs and (SITE_DIR / "meccs" / m["slug"] / "index.html").exists():
            sitemap_items.append((PATHS["hu"]["match"].format(m["slug"]), PATHS["en"]["match"].format(m["slug"])))
            # régebbi sablonnal készült archív oldal: egyszer újrageneráljuk (cím, leírás, belső linkek)
            for lg in ("hu", "en"):
                path = PATHS[lg]["match"].format(m["slug"])
                f = SITE_DIR / path.strip("/") / "index.html"
                if f.exists() and MATCH_PAGE_MARK not in f.read_text(encoding="utf-8"):
                    text = settle_datemod(f, match_page(lg, m, ctx), today)
                    if write_if_changed(f, text):
                        changed += 1
                        lastmod[path] = today
            # archív oldal: a megosztási képe már nem készül el, ezért az általános képre állítjuk
            for lg in ("hu", "en"):
                f = SITE_DIR / PATHS[lg]["match"].format(m["slug"]).strip("/") / "index.html"
                if f.exists():
                    txt = f.read_text(encoding="utf-8")
                    if f'/og/{m["slug"]}.png' in txt:
                        f.write_text(txt.replace(f'/og/{m["slug"]}.png', "/assets/og-image.png"), encoding="utf-8")
                        changed += 1
    # elavult csapatoldalak törlése (pl. névjavítás után megváltozott URL); a 404-oldal irányít tovább
    known = {t["slug"] for t in teams.values()}
    for base in (SITE_DIR / PATHS["hu"]["team"].format("x").strip("/").rsplit("/", 1)[0],
                 SITE_DIR / PATHS["en"]["team"].format("x").strip("/").rsplit("/", 1)[0]):
        if base.is_dir():
            for d in base.iterdir():
                if d.is_dir() and d.name not in known and set(p.name for p in d.iterdir()) <= {"index.html"}:
                    for f in d.iterdir():
                        f.unlink()
                    d.rmdir()
                    changed += 1
    # törölt (vagy átnevezett) cikkek oldalai
    live_arts = {a["slug"] for a in ctx["articles"]}
    for lg in ("hu", "en"):
        base = SITE_DIR / PATHS[lg]["article"].format("x").strip("/").rsplit("/", 1)[0]
        if base.is_dir():
            for d in base.iterdir():
                if d.is_dir() and d.name not in live_arts and set(p.name for p in d.iterdir()) <= {"index.html"}:
                    for f in d.iterdir():
                        f.unlink()
                    d.rmdir()
                    changed += 1
    changed += write_if_changed(SITE_DIR / "404.html", not_found())
    write_if_changed(lm_path, json.dumps(lastmod, ensure_ascii=False, separators=(",", ":"), sort_keys=True))

    items = []
    for hu, en in sitemap_items:
        alts = (f'<xhtml:link rel="alternate" hreflang="hu" href="{BASE_URL}{hu}"/>'
                f'<xhtml:link rel="alternate" hreflang="en" href="{BASE_URL}{en}"/>') if en else ""
        for path in (hu, en) if en else (hu,):
            lm = lastmod.get(path)
            items.append(f"<url><loc>{BASE_URL}{path}</loc>{f'<lastmod>{lm}</lastmod>' if lm else ''}{alts}</url>")
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
               'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(items) + "\n</urlset>\n")
    changed += write_if_changed(SITE_DIR / "sitemap.xml", sitemap)
    changed += write_if_changed(SITE_DIR / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n")
    return changed

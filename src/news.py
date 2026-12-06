"""Aktualitások: rövid hírek, amelyeket a program a saját adataiból ír (HU + EN).

Hírtípusok: meglepetés-eredmény, kiemelt meccs előzetese és eredménye, új éllovas, kiesőzóna,
nagy változás a szezonvégi esélyekben, sorozatok (győzelmi sorozat, véget ért veretlenség),
heti összefoglaló. Minden hír egyszer készül el (azonosító alapján), és archívumba kerül
(data/news.json). Az első futás nem árasztja el a rovatot: csak a friss eseményekből ír.
"""
from datetime import datetime, timedelta

from config import ZONES
from featured import derby_name
from texts_auto import az

KEEP = 400            # ennyi hírt őrzünk meg
RECENT_DAYS = 3       # ennyi napon belüli meccsekből írunk hírt
UPSET_P = 0.20        # győzelem: a tényleges kimenetel esélye ez alatt -> meglepetés
UPSET_P_DRAW = 0.17   # döntetlen: ez alatt (a döntetlen esélye ritkán megy 20% alá)
SWING = 0.10          # ekkora változás a szezonvégi esélyben már hír

ZONE_TXT = {
    "title": ("bajnoki esélye", "title chance"),
    "top4": ("esélye az első négy helyre", "top-4 chance"),
    "top3": ("esélye a dobogóra", "chance of a top-3 finish"),
    "top8": ("esélye az első nyolc helyre", "top-8 chance"),
    "advance": ("továbbjutási esélye", "chance of going through"),
    "releg": ("kiesési esélye", "relegation risk"),
}


HU_M = ["jan.", "febr.", "márc.", "ápr.", "máj.", "jún.", "júl.", "aug.", "szept.", "okt.", "nov.", "dec."]
EN_M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _when(dt, lang):
    from zoneinfo import ZoneInfo
    d = dt.astimezone(ZoneInfo("Europe/Budapest"))
    return f"{HU_M[d.month - 1]} {d.day}. {d:%H:%M}" if lang == "hu" else f"{d.day} {EN_M[d.month - 1]}, {d:%H:%M}"


def _dt(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def _p(x):
    return f"{round(x * 100)}%"


def _ord_en(n):
    return f"{n}{'st' if n % 10 == 1 and n % 100 != 11 else 'nd' if n % 10 == 2 and n % 100 != 12 else 'rd' if n % 10 == 3 and n % 100 != 13 else 'th'}"


def _streak_before(matches, tid, before):
    """(győzelmi sorozat, veretlen sorozat) a megadott időpont előtt, minden sorozatot nézve."""
    ms = sorted((m for m in matches if m["date"] < before and m["status"] == "FINISHED" and m["hg"] is not None
                 and tid in (m["home"], m["away"])), key=lambda m: m["date"], reverse=True)
    wins = unb = 0
    w_on = u_on = True
    for m in ms:
        gf, ga = (m["hg"], m["ag"]) if m["home"] == tid else (m["ag"], m["hg"])
        if w_on and gf > ga:
            wins += 1
        else:
            w_on = False
        if u_on and gf >= ga:
            unb += 1
        else:
            u_on = False
        if not w_on and not u_on:
            break
    return wins, unb


def update(news, state, matches, hist, featured, pos_by_comp, fhist, teams, now, today):
    """news: hírlista (helyben bővül), state: előző állapot (éllovasok, kiesőzóna). Visszaad: új hírek száma."""
    have = {n["id"] for n in news}
    first_run = not state
    added = []

    def add(nid, when, kind, comp, team_ids, hu, en, link=None):
        if nid in have:
            return
        have.add(nid)
        added.append({"id": nid, "date": when, "type": kind, "comp": comp, "teams": team_ids,
                      "hu": hu, "en": en, "link": link})

    lo = (now - timedelta(days=RECENT_DAYS)).isoformat()
    name = lambda tid: teams.get(tid, {}).get("name", "?")
    tslug = lambda tid: teams.get(tid, {}).get("slug")

    # 1. lejátszott meccsek: meglepetések, kiemelt meccsek eredménye, sorozatok
    for m in matches:
        if m["status"] != "FINISHED" or m["hg"] is None or m["date"] < lo[:19]:
            continue
        H, A, hg, ag = m["home_name"], m["away_name"], m["hg"], m["ag"]
        when = (_dt(m["date"]) + timedelta(hours=2)).isoformat(timespec="minutes")
        link = {"m": m["slug"]} if m.get("slug") else None
        p = hist.get(m["id"])
        res = 0 if hg > ag else 1 if hg == ag else 2
        score = f"{hg}–{ag}"
        if p and not p.get("void"):
            pr = [p["p_home"], p["p_draw"], p["p_away"]][res]
            if m["id"] in featured:
                ok = p.get("result", {}).get("hit")
                d = derby_name(m["comp"], H, A)
                add(f"fres-{m['id']}", when, "featured", m["comp"], [m["home"], m["away"]],
                    f"Véget ért a kiemelt meccs{' (' + d[0] + ')' if d else ''}: {H} – {A} {score}. "
                    f"A modell előrejelzése {'bejött' if ok else 'nem jött be'} (előrejelzés: {p['score']}).",
                    f"Featured match{' (' + d[1] + ')' if d else ''} finished: {H} {score} {A}. "
                    f"The model {'got it right' if ok else 'got it wrong'} (forecast: {p['score']}).", link)
            if pr < (UPSET_P_DRAW if res == 1 else UPSET_P):
                if res == 1:
                    hu = f"Meglepetés: {H} és {A} döntetlenre végzett ({score}). A modell csak {_p(pr)} esélyt adott a döntetlenre."
                    en = f"Upset: {H} and {A} drew {score}. The model gave a draw only a {_p(pr)} chance."
                else:
                    W, L = (H, A) if res == 0 else (A, H)
                    hu = f"Meglepetés: {W} legyőzte {L} csapatát ({H} – {A} {score}). A modell csak {_p(pr)} esélyt adott erre."
                    en = f"Upset: {W} beat {L} ({H} {score} {A}). The model gave this only a {_p(pr)} chance."
                add(f"upset-{m['id']}", when, "upset", m["comp"], [m["home"], m["away"]], hu, en, link)
        # sorozatok (a meccs előtti állapothoz képest)
        for tid, opp, gf, ga in ((m["home"], A, hg, ag), (m["away"], H, ag, hg)):
            wins, unb = _streak_before(matches, tid, m["date"])
            T = name(tid)
            if gf > ga and wins + 1 in (5, 7, 10, 15, 20):
                add(f"wins-{m['id']}-{tid}", when, "streak", m["comp"], [tid],
                    f"{T} sorozatban {wins + 1} meccset nyert meg: legutóbb {opp} ellen ({gf}–{ga}).",
                    f"{T} have won {wins + 1} in a row, the latest against {opp} ({gf}–{ga}).", {"t": tslug(tid)})
            if gf < ga and unb >= 8:
                add(f"unb-{m['id']}-{tid}", when, "streak", m["comp"], [tid],
                    f"Véget ért {T} {unb} meccses veretlenségi sorozata: {opp} ellen kikapott ({gf}–{ga}).",
                    f"{T}'s {unb}-match unbeaten run is over after a {gf}–{ga} defeat to {opp}.", {"t": tslug(tid)})

    # 2. kiemelt meccsek előzetese (amikor a meccs kiemelt lesz)
    by_id = {m["id"]: m for m in matches}
    for mid, f in featured.items():
        m = by_id.get(mid)
        if not m or m["status"] not in ("SCHEDULED", "TIMED") or not m.get("slug"):
            continue
        d = derby_name(m["comp"], m["home_name"], m["away_name"])
        dt = _dt(m["date"])
        add(f"fpre-{mid}", now.isoformat(timespec="minutes"), "preview", m["comp"], [m["home"], m["away"]],
            f"Kiemelt meccs érkezik{' – ' + d[0] if d else ''}: {m['home_name']} – {m['away_name']} ({_when(dt, 'hu')}). "
            "Részletes elemzés a meccsoldalon.",
            f"Featured match coming up{' – the ' + d[1] if d and not d[1].startswith(('Der ', 'Le ', 'El ')) else ' – ' + d[1] if d else ''}: "
            f"{m['home_name']} vs {m['away_name']} ({_when(dt, 'en')}). Full preview on the match page.",
            {"m": m["slug"], "kick": dt.isoformat()})

    # 3. tabella: új éllovas, kiesőzóna (az előző futáshoz képest)
    leaders, zone_sets = state.get("leaders", {}), state.get("releg", {})
    for comp, pos in pos_by_comp.items():
        if comp == "CL" or not pos:
            continue
        top = [t for t, (p, _) in pos.items() if p == 1]
        if top:
            t = top[0]
            if not first_run and str(leaders.get(comp)) != str(t) and leaders.get(comp) is not None:
                add(f"lead-{comp}-{t}-{today}", now.isoformat(timespec="minutes"), "leader", comp, [t],
                    f"Új éllovas: {name(t)} került a tabella élére ({pos[t][1]} pont).",
                    f"New leaders: {name(t)} have gone top of the table ({pos[t][1]} points).", {"t": tslug(t)})
            leaders[comp] = t
        rz = [z for z in ZONES.get(comp, []) if z[0] == "releg"]
        if rz:
            _, lo_p, hi_p = rz[0]
            cur = sorted(str(t) for t, (p, _) in pos.items() if lo_p <= p <= hi_p)
            prev = zone_sets.get(comp)
            if prev is not None and not first_run:
                for t in set(cur) - set(prev):
                    tid = int(t)
                    add(f"rin-{comp}-{t}-{today}", now.isoformat(timespec="minutes"), "table", comp, [tid],
                        f"{name(tid)} kiesőhelyre csúszott, jelenleg {az(pos[tid][0])} {pos[tid][0]}. helyen áll.",
                        f"{name(tid)} have dropped into the relegation zone ({_ord_en(pos[tid][0])}).", {"t": tslug(tid)})
                for t in set(prev) - set(cur):
                    tid = int(t)
                    if tid in pos:
                        add(f"rout-{comp}-{t}-{today}", now.isoformat(timespec="minutes"), "table", comp, [tid],
                            f"{name(tid)} kikerült a kiesőzónából, jelenleg {az(pos[tid][0])} {pos[tid][0]}. helyen áll.",
                            f"{name(tid)} have climbed out of the relegation zone ({_ord_en(pos[tid][0])}).", {"t": tslug(tid)})
            zone_sets[comp] = cur
    state["leaders"], state["releg"] = leaders, zone_sets

    # 4. nagy változás a szezonvégi esélyekben (tegnap -> ma)
    for comp, days in fhist.items():
        ds = sorted(days)
        if len(ds) < 2 or ds[-1] != today:
            continue
        a, b = days[ds[-2]], days[ds[-1]]
        zones = ZONES.get(comp, [])
        for tid_s, vb in b.items():
            va = a.get(tid_s)
            if not va:
                continue
            best = None
            for j, (zk, _, _) in enumerate(zones):
                if zk in ("top4", "top3", "top8") and comp != "CL" and "title" in [z[0] for z in zones] and vb[1] >= .5:
                    continue
                diff = vb[j + 1] - va[j + 1]
                if abs(diff) >= SWING and (best is None or abs(diff) > abs(best[1])):
                    best = (zk, diff, va[j + 1], vb[j + 1])
            if best:
                zk, diff, x, y = best
                tid = int(tid_s)
                hu_z, en_z = ZONE_TXT.get(zk, (zk, zk))
                add(f"swing-{comp}-{tid}-{today}", now.isoformat(timespec="minutes"), "forecast", comp, [tid],
                    f"{name(tid)} {hu_z} {_p(x)}-ról {_p(y)}-ra {'nőtt' if diff > 0 else 'csökkent'}.",
                    f"{name(tid)}'s {en_z} has {'risen' if diff > 0 else 'fallen'} from {_p(x)} to {_p(y)}.",
                    {"t": tslug(tid)})

    # 5. heti összefoglaló (hétfőn, az előző hét meccseiből)
    if now.weekday() == 0:
        wk_lo, wk_hi = (now - timedelta(days=7)).isoformat()[:10], now.isoformat()[:10]
        done = [m for m in matches if wk_lo <= m["date"][:10] < wk_hi and m["status"] == "FINISHED"
                and hist.get(m["id"], {}).get("result") and not hist[m["id"]].get("backfilled")]
        if len(done) >= 10:
            hits = sum(1 for m in done if hist[m["id"]]["result"]["hit"])
            def pr_of(m):
                p, r = hist[m["id"]], (0 if m["hg"] > m["ag"] else 1 if m["hg"] == m["ag"] else 2)
                return [p["p_home"], p["p_draw"], p["p_away"]][r]
            big = min(done, key=pr_of)
            add(f"week-{wk_hi}", now.replace(hour=8, minute=0).isoformat(timespec="minutes"), "weekly", None, [],
                f"Heti összefoglaló: a modell az elmúlt hét {len(done)} meccséből {hits} esetben jól jósolta meg a kimenetelt "
                f"({_p(hits / len(done))}). A hét legnagyobb meglepetése: {big['home_name']} – {big['away_name']} "
                f"{big['hg']}–{big['ag']} (a modell szerint {_p(pr_of(big))} esélye volt).",
                f"Weekly round-up: the model called {hits} of last week's {len(done)} matches correctly ({_p(hits / len(done))}). "
                f"Biggest upset: {big['home_name']} {big['hg']}–{big['ag']} {big['away_name']} "
                f"(a {_p(pr_of(big))} chance according to the model).",
                {"m": big["slug"]} if big.get("slug") else None)

    news.extend(added)
    news.sort(key=lambda n: (n["date"], n["id"]), reverse=True)
    del news[KEEP:]
    return len(added)

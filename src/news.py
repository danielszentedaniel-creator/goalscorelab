"""Aktualitások: rövid hírek, amelyeket a program a saját adataiból ír (HU + EN).

Hírtípusok: meglepetés-eredmény, kiemelt meccs előzetese és eredménye, új éllovas, kiesőzóna,
nagy változás a szezonvégi esélyekben, sorozatok (győzelmi sorozat, véget ért veretlenség),
heti összefoglaló. Minden hír egyszer készül el (azonosító alapján), és archívumba kerül
(data/news.json). Az első futás nem árasztja el a rovatot: csak a friss eseményekből ír.
"""
import json
from datetime import datetime, timedelta

from config import ZONES
from featured import derby_name
from texts_auto import az

KEEP = 400            # ennyi hírt őrzünk meg
RECENT_DAYS = 3       # ennyi napon belüli meccsekből írunk hírt
UPSET_P = 0.20        # győzelem: a tényleges kimenetel esélye ez alatt -> meglepetés
UPSET_P_DRAW = 0.17   # döntetlen: ez alatt (a döntetlen esélye ritkán megy 20% alá)
MAX_SCORER_NEWS = 6   # ennél több góllövő-hír egy futásban = lista-újraszinkron, kihagyjuk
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


def _local(dt):
    from zoneinfo import ZoneInfo
    return dt.astimezone(ZoneInfo("Europe/Budapest"))


def _daily(add, matches, hist, featured, now, name):
    loc = _local(now)
    day = loc.date().isoformat()
    todays = [m for m in matches if _local(_dt(m["date"])).date().isoformat() == day
              and m["status"] not in ("POSTPONED", "CANCELLED")]
    # reggeli előzetes (6 órától, naponta egyszer)
    upcoming = [m for m in todays if m["status"] in ("SCHEDULED", "TIMED") and hist.get(m["id"]) and _dt(m["date"]) > now]
    if 6 <= loc.hour < 15 and upcoming:
        def fav(m):
            p = hist[m["id"]]
            return max((p["p_home"], m["home_name"], m["away_name"], "h"), (p["p_away"], m["away_name"], m["home_name"], "a"))
        best = max(upcoming, key=lambda m: fav(m)[0])
        bp, bt, bo, side = fav(best)
        close = min(upcoming, key=lambda m: abs(hist[m["id"]]["p_home"] - hist[m["id"]]["p_away"]))
        cp = hist[close["id"]]
        feats = [m for m in upcoming if m["id"] in featured]
        hu = (f"Ma {len(upcoming)} meccset rendeznek a követett bajnokságokban. "
              f"A nap legnagyobb esélyese {bt} ({_p(bp)}) {'otthon' if side == 'h' else 'idegenben'} {bo} ellen. ")
        en = (f"{len(upcoming)} games in the tracked competitions. "
              f"Biggest favourite of the day: {bt} ({_p(bp)}) {'at home to' if side == 'h' else 'away at'} {bo}. ")
        if close["id"] != best["id"]:
            hu += (f"A legkiegyenlítettebb: {close['home_name']} – {close['away_name']} "
                   f"({_p(cp['p_home'])} / {_p(cp['p_draw'])} / {_p(cp['p_away'])}). ")
            en += (f"Closest call: {close['home_name']} vs {close['away_name']} "
                   f"({_p(cp['p_home'])} / {_p(cp['p_draw'])} / {_p(cp['p_away'])}). ")
        if feats:
            f0 = feats[0]
            hu += f"Kiemelt meccs: {f0['home_name']} – {f0['away_name']} ({_when(_dt(f0['date']), 'hu').split('. ')[-1]})."
            en += f"Featured: {f0['home_name']} vs {f0['away_name']} ({_when(_dt(f0['date']), 'en').split(', ')[-1]})."
        add(f"morning-{day}", loc.replace(hour=6, minute=0, second=0, microsecond=0).isoformat(timespec="minutes"),
            "morning", None, [], hu.strip(), en.strip(), {"m": f0["slug"]} if feats and feats[0].get("slug") else None)
    # esti összefoglaló: ha a nap minden meccse véget ért, vagy 23:30 után
    done = [m for m in todays if m["status"] == "FINISHED" and m["hg"] is not None]
    open_ = [m for m in todays if m["status"] not in ("FINISHED",)]
    if done and (not open_ or (loc.hour == 23 and loc.minute >= 30)):
        goals = sum(m["hg"] + m["ag"] for m in done)
        big = max(done, key=lambda m: (abs(m["hg"] - m["ag"]), m["hg"] + m["ag"]))
        W, L = ((big["home_name"], big["away_name"]) if big["hg"] >= big["ag"] else (big["away_name"], big["home_name"]))
        sc = f"{max(big['hg'], big['ag'])}–{min(big['hg'], big['ag'])}"
        ev = [m for m in done if hist.get(m["id"], {}).get("result")]
        hits = sum(1 for m in ev if hist[m["id"]]["result"]["hit"])
        hu = (f"Ma {len(done)} meccs ért véget, összesen {goals} gól esett "
              f"(meccsenként {str(round(goals / len(done), 1)).replace('.', ',')}). ")
        en = (f"{len(done)} matches finished with {goals} goals in total "
              f"({round(goals / len(done), 1)} per game). ")
        if big["hg"] != big["ag"]:
            hu += f"A nap legnagyobb győzelme: {big['home_name']} – {big['away_name']} {big['hg']}–{big['ag']}. "
            en += f"Biggest win: {big['home_name']} {big['hg']}–{big['ag']} {big['away_name']}. "
        if ev:
            hu += f"A modell {len(ev)} meccsből {hits} kimenetelét találta el."
            en += f"The model called {hits} of {len(ev)} outcomes correctly."
        add(f"evening-{day}", now.isoformat(timespec="minutes"), "evening", None, [], hu.strip(), en.strip(), None)


SCORER_MILESTONES = (5, 10, 15, 20, 25, 30, 35, 40)


def _scorers(add, state, now, first_run, tslug):
    """Góllövőlista: mérföldkövek (5., 10., 15. gól…) és új éllovas. Az adatforrás néha régebbi listát ad,
    ezért játékosonként a legnagyobb ismert gólszámot tartjuk meg."""
    import json
    from config import COMPETITIONS, DATA_DIR
    known, leaders = state.setdefault("scorers", {}), state.setdefault("scorer_leaders", {})
    pending = []
    real_add, add = add, (lambda *a, **k: pending.append((a, k)))
    for comp in COMPETITIONS:
        try:
            rows = json.loads((DATA_DIR / f"scorers_{comp}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        k = known.setdefault(comp, {})
        best = {}
        for r in rows:
            pl, tm = r.get("player") or {}, r.get("team") or {}
            if not pl.get("id"):
                continue
            pid, g = str(pl["id"]), r.get("goals") or 0
            pname, tname = pl.get("name") or "?", tm.get("shortName") or tm.get("name") or ""
            old = k.get(pid, 0)
            if g > old:
                if not first_run and old:
                    for ms in SCORER_MILESTONES:
                        if old < ms <= g:
                            add(f"goals-{comp}-{pid}-{ms}", now.isoformat(timespec="minutes"), "scorers", comp, [tm.get("id")],
                                f"{pname} ({tname}) elérte a {ms}. gólját a szezonban, jelenleg {g} gólnál tart.",
                                f"{pname} ({tname}) has reached {ms} goals this season and now has {g}.",
                                {"t": tslug(tm.get("id"))} if tslug(tm.get("id")) else None)
                k[pid] = g
            best[pid] = (max(g, k.get(pid, 0)), pname, tname, tm.get("id"))
        if best:
            top = max(best.items(), key=lambda kv: kv[1][0])
            pid, (g, pname, tname, tid) = top
            sole = sum(1 for v in best.values() if v[0] == g) == 1
            if sole and leaders.get(comp) != pid:
                if not first_run and leaders.get(comp) is not None and g >= 3:
                    add(f"sleader-{comp}-{pid}-{now.date().isoformat()}", now.isoformat(timespec="minutes"), "scorers", comp,
                        [tid], f"Új éllovas a góllövőlistán: {pname} ({tname}) {g} góllal egyedül vezet.",
                        f"New top scorer: {pname} ({tname}) leads the scoring charts outright with {g} goals.",
                        {"t": tslug(tid)} if tslug(tid) else None)
                leaders[comp] = pid
    # Ha egyszerre túl sok góllövő-hír jönne (pl. hosszabb kimaradás után frissült a lista), nem árasztjuk el a
    # rovatot: az állapotot átvesszük, de ezekből most nem írunk hírt.
    if len(pending) > MAX_SCORER_NEWS:
        print(f"Góllövő-hírek kihagyva: {len(pending)} egyszerre (lista-újraszinkron)")
        return
    for a, k in pending:
        real_add(*a, **k)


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
        # meccsbeszámoló (kiemelt és NB I meccsek, ha megvannak a részletes adatok)
        if m["id"] in featured or m["comp"] == "NB1":
            try:
                import texts_report
                det = texts_report.load(m["id"])
                if det:
                    th, _ = texts_report.report("hu", m, det, p)
                    te, _ = texts_report.report("en", m, det, p)
                    sh, se = texts_report.scorers_line("hu", m, det), texts_report.scorers_line("en", m, det)
                    add(f"rep-{m['id']}", when, "report", m["comp"], [m["home"], m["away"]],
                        f"{th}. {sh}".strip(), f"{te}. {se}".strip(), link)
            except Exception as exc:  # hiányos adat: ez a hír kimarad
                print("Beszámoló-hír kihagyva:", m["id"], exc)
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
    # Ha a modell beállításai változtak, aznap nem írunk ilyen hírt: az eltérést a modell okozná, nem a meccsek.
    from model import load_params
    sig = json.dumps(load_params(), sort_keys=True)
    if state.get("model_sig") != sig:
        state["model_sig"], state["model_changed"] = sig, today
    for comp, days in fhist.items():
        ds = sorted(days)
        if len(ds) < 2 or ds[-1] != today or state.get("model_changed") == today:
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

    # 6. napi hírek: reggeli előzetes, esti összefoglaló; góllövőlista
    _daily(add, matches, hist, featured, now, name)
    _scorers(add, state, now, "scorers" not in state, tslug)

    news.extend(added)
    news.sort(key=lambda n: (n["date"], n["id"]), reverse=True)
    del news[KEEP:]
    return len(added)

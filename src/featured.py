"""Kiemelt meccsek kiválasztása (rangadók, derbik, bajnoki és kiesési csaták, BL-kieséses meccsek).

A döntés meccsenként egyszer születik meg, a kezdés előtt legfeljebb FEATURED_LOOKAHEAD_DAYS nappal,
és utána nem változik (data/featured.json). Így a cikk a lefújás után is kiemelt marad.
"""
from datetime import datetime, timedelta

from config import CITY_DERBY_TEAMS, DERBIES, FEATURED_LOOKAHEAD_DAYS, FEATURED_PER_WEEK

KO_STAGES = {"PLAYOFFS", "LAST_16", "QUARTER_FINALS", "SEMI_FINALS", "FINAL", "ROUND_OF_16", "KNOCKOUT_ROUND_PLAY_OFFS"}


def _dt(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def derby_name(comp, h, a):
    for x, y, hu, en in DERBIES:
        if {x, y} == {h, a}:
            return hu, en
    c = CITY_DERBY_TEAMS.get(comp)
    if c and h in c[0] and a in c[0]:
        return c[1], c[2]
    return None


def score_match(m, pos, zones, strength_rank, pred):
    """Pontszám és indokok. pos: {team_id: (helyezés, pont)}, zones: {team_id: {zóna: esély}}."""
    sc, why = 0.0, []
    if derby_name(m["comp"], m["home_name"], m["away_name"]):
        sc += 3; why.append("derby")
    if m["comp"] == "CL":
        if m.get("stage") in KO_STAGES:
            sc += 3; why.append("ko")
        rh, ra = strength_rank.get(m["home"], 99), strength_rank.get(m["away"], 99)
        if rh <= 8 and ra <= 8:
            sc += 3; why.append("giants")
        elif rh <= 16 and ra <= 16:
            sc += 1.5
    else:
        ph, pa = pos.get(m["home"]), pos.get(m["away"])
        if ph and pa:
            if ph[0] <= 2 and pa[0] <= 2:
                sc += 4; why.append("top")
            elif ph[0] <= 4 and pa[0] <= 4:
                sc += 3; why.append("top")
            elif ph[0] <= 6 and pa[0] <= 6:
                sc += 1.5
        zh, za = zones.get(m["home"], {}), zones.get(m["away"], {})
        if zh.get("title", 0) >= .10 and za.get("title", 0) >= .10:
            sc += 1.5; why.append("title")
        if zh.get("releg", 0) >= .25 and za.get("releg", 0) >= .25:
            sc += 2.5; why.append("releg")
    if pred and abs(pred["p_home"] - pred["p_away"]) < .08:
        sc += .5
    return sc, why


def update(matches, featured, now, pos_by_comp, zones_by_comp, strength_rank, hist):
    """Új döntések a következő napok meccseire. featured: {match_id(str): {...}} – helyben bővül."""
    horizon = now + timedelta(days=FEATURED_LOOKAHEAD_DAYS)
    week_count = {}
    for mid, f in featured.items():
        if f.get("on"):
            week_count[(f["comp"], f["week"])] = week_count.get((f["comp"], f["week"]), 0) + 1
    cands = []
    for m in matches:
        if str(m["id"]) in featured or m["status"] not in ("SCHEDULED", "TIMED"):
            continue
        d = _dt(m["date"])
        if not (now <= d <= horizon):
            continue
        sc, why = score_match(m, pos_by_comp.get(m["comp"], {}), zones_by_comp.get(m["comp"], {}),
                              strength_rank, hist.get(m["id"]))
        iso = d.isocalendar()
        cands.append((sc, m, why, f"{iso[0]}-{iso[1]:02d}"))
    # a legerősebb jelöltek kapják a heti kereteket
    cands.sort(key=lambda c: (-c[0], c[1]["date"], c[1]["id"]))
    changed = False
    for sc, m, why, week in cands:
        on = sc >= 3 and week_count.get((m["comp"], week), 0) < FEATURED_PER_WEEK
        if on:
            week_count[(m["comp"], week)] = week_count.get((m["comp"], week), 0) + 1
        # csak a kiemelt meccseket rögzítjük véglegesen; a többi később még bekerülhet
        if on:
            featured[str(m["id"])] = {"on": True, "comp": m["comp"], "week": week, "why": why,
                                      "decided": now.date().isoformat()}
            changed = True
    return changed

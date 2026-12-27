"""Szezon-előrejelzés: a hátralévő meccsek sokszori szimulációja (Monte Carlo).

Eredmény csapatonként: várható pontszám és az egyes tabellazónák esélye
(pl. bajnoki cím, BL-helyek, kiesés).
"""
import math
import random

from config import GAMES_PER_PAIR, SEASON_SIMULATIONS, ZONES


def _poisson(rng, lam):
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p < L:
            return k
        k += 1


def simulate(code, season_matches, model):
    """season_matches: az aktuális szezon normalizált meccsei (egy sorozat)."""
    zones = ZONES.get(code)
    if not zones:
        return None
    teams, names = set(), {}
    pts, gd, gf = {}, {}, {}
    remaining = []
    pair_count = {}
    for m in season_matches:
        if m.get("stage") not in (None, "REGULAR_SEASON", "LEAGUE_STAGE"):
            continue  # csak a bajnoki / ligaszakasz számít a tabellába
        if m["status"] != "CANCELLED":
            key = frozenset((m["home"], m["away"]))
            pair_count[key] = pair_count.get(key, 0) + 1
        for t, n in ((m["home"], m["home_name"]), (m["away"], m["away_name"])):
            teams.add(t); names[t] = n
            pts.setdefault(t, 0); gd.setdefault(t, 0); gf.setdefault(t, 0)
        if m["status"] == "FINISHED" and m["hg"] is not None:
            h, a, hg, ag = m["home"], m["away"], m["hg"], m["ag"]
            gf[h] += hg; gf[a] += ag; gd[h] += hg - ag; gd[a] += ag - hg
            if hg > ag: pts[h] += 3
            elif hg < ag: pts[a] += 3
            else: pts[h] += 1; pts[a] += 1
        elif m["status"] not in ("CANCELLED",):
            remaining.append((m["home"], m["away"], *model.expected(m["home"], m["away"], comp=m["comp"])))
    # Még ki nem írt meccsek (pl. az NB I harmadik köre): semleges pályán számoljuk őket
    unscheduled = 0
    gpp = GAMES_PER_PAIR.get(code)
    if gpp and len(teams) >= 4:
        tl = sorted(teams)
        for i, h in enumerate(tl):
            for a in tl[i + 1:]:
                for _ in range(max(0, gpp - pair_count.get(frozenset((h, a)), 0))):
                    remaining.append((h, a, *model.expected(h, a, neutral=True, comp=code)))
                    unscheduled += 1
    if not teams or not remaining:
        return None

    # Rögzített kezdőérték: azonos adatokból mindig azonos eredmény (nincs felesleges frissítés)
    rng = random.Random(len(remaining) * 7919 + sum(pts.values()))
    n_sim = SEASON_SIMULATIONS
    total_pts = {t: 0 for t in teams}
    zone_hits = {t: [0] * len(zones) for t in teams}
    for _ in range(n_sim):
        p, d, g = dict(pts), dict(gd), dict(gf)
        for h, a, lh, la in remaining:
            hg, ag = _poisson(rng, lh), _poisson(rng, la)
            g[h] += hg; g[a] += ag; d[h] += hg - ag; d[a] += ag - hg
            if hg > ag: p[h] += 3
            elif hg < ag: p[a] += 3
            else: p[h] += 1; p[a] += 1
        order = sorted(teams, key=lambda t: (-p[t], -d[t], -g[t], rng.random()))
        for pos, t in enumerate(order, 1):
            total_pts[t] += p[t]
            for zi, (_, lo, hi) in enumerate(zones):
                if lo <= pos <= hi:
                    zone_hits[t][zi] += 1
    rows = [{"id": t, "team": names[t], "pts_now": pts[t], "pts_exp": round(total_pts[t] / n_sim, 1),
             "zones": [round(z / n_sim, 3) for z in zone_hits[t]]} for t in teams]
    rows.sort(key=lambda r: -r["pts_exp"])
    return {"zones": [z[0] for z in zones], "remaining": len(remaining), "unscheduled": unscheduled, "simulations": n_sim, "rows": rows}

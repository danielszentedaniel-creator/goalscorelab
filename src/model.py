"""Poisson-alapú előrejelző modell (Maher / Dixon–Coles típus), külső csomag nélkül.

Minden csapatnak van egy támadóereje és egy védekezési gyengesége.
Várható gólok:  hazai = támadás_hazai * védekezés_vendég * átlag * hazai_előny * csapat_hazai_szorzó
                vendég = támadás_vendég * védekezés_hazai * átlag
A régebbi meccsek kisebb súllyal számítanak, a kevés adatú csapatok az átlag felé húzódnak.
Fáradtság: ha egy csapat 3 napon belül már játszott, kicsit kevesebb gólt szerez és többet kap.

A paramétereket a visszamérés (src/tuning.py) hangolja; az eredmény a data/tuning.json fájlba kerül.
"""
import json
import math
from datetime import datetime

from config import DATA_DIR, DIXON_COLES_RHO, HALF_LIFE_DAYS, MAX_GOALS, PRIOR_MATCHES

DEFAULTS = {
    "half_life": HALF_LIFE_DAYS,   # napok, ennyi idő alatt feleződik egy meccs súlya
    "prior": PRIOR_MATCHES,        # ennyi "átlagos meccsel" húzzuk az átlag felé a csapatokat
    "rho": DIXON_COLES_RHO,        # alacsony gólszámú eredmények korrekciója
    "team_home_k": 0.0,            # csapatonkénti hazai előny erőssége (0 = kikapcsolva; kisebb K = erősebb hatás)
    "rest_pen": 0.0,               # fáradtsági levonás, ha a csapat 3 napon belül játszott (0 = kikapcsolva)
}


def load_params():
    """A hangolt paraméterek (ha van data/tuning.json), különben az alapértékek."""
    p = dict(DEFAULTS)
    try:
        p.update(json.loads((DATA_DIR / "tuning.json").read_text(encoding="utf-8")).get("params", {}))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return p


def _parse(d):
    return datetime.fromisoformat(d.replace("Z", "+00:00"))


class PoissonModel:
    def __init__(self, params=None):
        self.p = dict(DEFAULTS)
        self.p.update(params if params is not None else load_params())

    def fit(self, matches, now, iters=60):
        """matches: dict-ek listája: home, away, hg, ag, date (lejátszott meccsek)."""
        prior = self.p["prior"]
        xi = math.log(2) / self.p["half_life"]
        games = []
        for m in matches:
            days = max(0.0, (now - _parse(m["date"])).total_seconds() / 86400)
            games.append((m["home"], m["away"], m["hg"], m["ag"], math.exp(-xi * days)))
        teams = {t for g in games for t in g[:2]}
        att = {t: 1.0 for t in teams}
        dfn = {t: 1.0 for t in teams}
        tw = sum(g[4] for g in games) or 1.0
        self.avg = (sum((g[2] + g[3]) * g[4] for g in games) / (2 * tw)) if games else 1.35
        home = 1.2
        avg = self.avg
        for _ in range(iters):
            sc = {t: prior * avg for t in teams}
            se = {t: prior * avg for t in teams}
            ca = {t: 0.0 for t in teams}
            cd = {t: 0.0 for t in teams}
            for h, a, hg, ag, w in games:
                sc[h] += w * hg; sc[a] += w * ag
                se[h] += w * ag; se[a] += w * hg
                ca[h] += w * dfn[a] * home * avg; ca[a] += w * dfn[h] * avg
                cd[h] += w * att[a] * avg;        cd[a] += w * att[h] * home * avg
            for t in teams:
                att[t] = sc[t] / (ca[t] + prior * avg)
                dfn[t] = se[t] / (cd[t] + prior * avg)
            ma = sum(att.values()) / len(att) if att else 1
            md = sum(dfn.values()) / len(dfn) if dfn else 1
            att = {t: v / ma for t, v in att.items()}
            dfn = {t: v / md for t, v in dfn.items()}
            num = sum(w * hg for _, _, hg, _, w in games)
            den = sum(w * att[h] * dfn[a] * avg for h, a, _, _, w in games)
            home = min(1.6, max(1.0, num / den)) if den else 1.2
        self.att, self.dfn, self.home = att, dfn, home

        # Csapatonkénti hazai előny: a hazai meccseken lőtt gólok a vártakhoz képest, erősen az 1,0 felé húzva
        self.team_home = {}
        k = self.p["team_home_k"]
        if k > 0:
            num = {t: 0.0 for t in teams}; den = {t: 0.0 for t in teams}
            for h, a, hg, ag, w in games:
                num[h] += w * hg
                den[h] += w * att[h] * dfn[a] * avg * home
            base = k * avg * home
            self.team_home = {t: (num[t] + base) / (den[t] + base) for t in teams}

        self.games = {t: 0 for t in teams}
        for h, a, *_ in games:
            self.games[h] += 1; self.games[a] += 1
        return self

    def expected(self, home, away, neutral=False, h_rest=None, a_rest=None):
        a = self.att.get; d = self.dfn.get
        hf = 1.0 if neutral else self.home * self.team_home.get(home, 1.0)
        lh = a(home, 1.0) * d(away, 1.0) * self.avg * hf
        la = a(away, 1.0) * d(home, 1.0) * self.avg
        pen = self.p["rest_pen"]
        if pen:
            if h_rest is not None and h_rest <= 3:
                lh *= 1 - pen; la *= 1 + pen
            if a_rest is not None and a_rest <= 3:
                la *= 1 - pen; lh *= 1 + pen
        return lh, la

    def _grid(self, lh, la):
        ph = [math.exp(-lh) * lh ** k / math.factorial(k) for k in range(MAX_GOALS + 1)]
        pa = [math.exp(-la) * la ** k / math.factorial(k) for k in range(MAX_GOALS + 1)]
        r = self.p["rho"]
        grid = [[ph[i] * pa[j] for j in range(MAX_GOALS + 1)] for i in range(MAX_GOALS + 1)]
        grid[0][0] *= max(0.0, 1 - lh * la * r)
        grid[0][1] *= max(0.0, 1 + lh * r)
        grid[1][0] *= max(0.0, 1 + la * r)
        grid[1][1] *= max(0.0, 1 - r)
        tot = sum(map(sum, grid))
        return [[v / tot for v in row] for row in grid]

    def probs(self, home, away, neutral=False, h_rest=None, a_rest=None):
        """Csak a három esély (gyors, a visszaméréshez)."""
        g = self._grid(*self.expected(home, away, neutral, h_rest, a_rest))
        n = MAX_GOALS + 1
        pH = sum(g[i][j] for i in range(n) for j in range(i))
        pD = sum(g[i][i] for i in range(n))
        return pH, pD, 1 - pH - pD

    def predict(self, home, away, neutral=False, h_rest=None, a_rest=None):
        lh, la = self.expected(home, away, neutral, h_rest, a_rest)
        grid = self._grid(lh, la)
        pH = pD = pA = 0.0
        best, bp = (1, 1), -1
        for i in range(MAX_GOALS + 1):
            for j in range(MAX_GOALS + 1):
                p = grid[i][j]
                if i > j: pH += p
                elif i == j: pD += p
                else: pA += p
                if p > bp: best, bp = (i, j), p
        pick = max((pH, "1"), (pD, "X"), (pA, "2"))[1]
        # A legvalószínűbb pontos eredmény legyen összhangban az előre jelzett kimenetellel
        if (pick == "1" and best[0] <= best[1]) or (pick == "2" and best[0] >= best[1]) or (pick == "X" and best[0] != best[1]):
            cands = [(grid[i][j], (i, j)) for i in range(MAX_GOALS + 1) for j in range(MAX_GOALS + 1)
                     if (pick == "1" and i > j) or (pick == "2" and i < j) or (pick == "X" and i == j)]
            best = max(cands)[1]
        conf = min(self.games.get(home, 0), self.games.get(away, 0))
        return {
            "xg_home": round(lh, 2), "xg_away": round(la, 2),
            "p_home": round(pH, 3), "p_draw": round(pD, 3), "p_away": round(pA, 3),
            "pick": pick, "score": f"{best[0]}-{best[1]}",
            "reliability": "magas" if conf >= 15 else "közepes" if conf >= 6 else "alacsony",
        }

    def top_scores(self, home, away, n=5, neutral=False, h_rest=None, a_rest=None):
        """A legvalószínűbb pontos végeredmények: [("2-1", 0.11), ...], 2,5 gól feletti és BTTS esély."""
        grid = self._grid(*self.expected(home, away, neutral, h_rest, a_rest))
        cells = {(i, j): grid[i][j] for i in range(MAX_GOALS + 1) for j in range(MAX_GOALS + 1)}
        over25 = sum(v for (i, j), v in cells.items() if i + j > 2)
        btts = sum(v for (i, j), v in cells.items() if i > 0 and j > 0)
        best = sorted(cells.items(), key=lambda kv: -kv[1])[:n]
        return [(f"{i}-{j}", round(v, 3)) for (i, j), v in best], round(over25, 3), round(btts, 3)


def rest_days_index(matches):
    """Csapatonként a meccsdátumok listája (a pihenőnapok számításához)."""
    idx = {}
    for m in matches:
        if m["status"] in ("POSTPONED", "CANCELLED"):
            continue
        for t in (m["home"], m["away"]):
            idx.setdefault(t, []).append(m["date"])
    for v in idx.values():
        v.sort()
    return idx


def rest_days(idx, team, kickoff):
    """Hány nap telt el a csapat előző meccse óta (None, ha nincs adat)."""
    import bisect
    dates = idx.get(team, [])
    i = bisect.bisect_left(dates, kickoff)
    if i == 0:
        return None
    return (_parse(kickoff) - _parse(dates[i - 1])).total_seconds() / 86400

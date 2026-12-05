"""Poisson-alapú tippelő modell (Maher / Dixon–Coles típus), külső csomag nélkül.

Minden csapatnak van egy támadóereje és egy védekezési gyengesége.
Várható gólok:  hazai = támadás_hazai * védekezés_vendég * hazai_előny
                vendég = támadás_vendég * védekezés_hazai
A régebbi meccsek kisebb súllyal számítanak, a kevés adatú csapatok az átlag felé húzódnak.
"""
import math
from datetime import datetime

from config import DIXON_COLES_RHO, HALF_LIFE_DAYS, MAX_GOALS, PRIOR_MATCHES


def _parse(d):
    return datetime.fromisoformat(d.replace("Z", "+00:00"))


class PoissonModel:
    def fit(self, matches, now, iters=60):
        """matches: dict-ek listája: home, away, hg, ag, date (lejátszott meccsek)."""
        xi = math.log(2) / HALF_LIFE_DAYS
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
            sc = {t: PRIOR_MATCHES * avg for t in teams}
            se = {t: PRIOR_MATCHES * avg for t in teams}
            ca = {t: 0.0 for t in teams}
            cd = {t: 0.0 for t in teams}
            for h, a, hg, ag, w in games:
                sc[h] += w * hg; sc[a] += w * ag
                se[h] += w * ag; se[a] += w * hg
                ca[h] += w * dfn[a] * home * avg; ca[a] += w * dfn[h] * avg
                cd[h] += w * att[a] * avg;        cd[a] += w * att[h] * home * avg
            for t in teams:
                att[t] = sc[t] / (ca[t] + PRIOR_MATCHES * avg)
                dfn[t] = se[t] / (cd[t] + PRIOR_MATCHES * avg)
            ma = sum(att.values()) / len(att) if att else 1
            md = sum(dfn.values()) / len(dfn) if dfn else 1
            att = {t: v / ma for t, v in att.items()}
            dfn = {t: v / md for t, v in dfn.items()}
            num = sum(w * hg for _, _, hg, _, w in games)
            den = sum(w * att[h] * dfn[a] * avg for h, a, _, _, w in games)
            home = min(1.6, max(1.0, num / den)) if den else 1.2
        self.att, self.dfn, self.home = att, dfn, home
        self.games = {t: 0 for t in teams}
        for h, a, *_ in games:
            self.games[h] += 1; self.games[a] += 1
        return self

    def expected(self, home, away, neutral=False):
        a = self.att.get; d = self.dfn.get
        hf = 1.0 if neutral else self.home
        return (a(home, 1.0) * d(away, 1.0) * self.avg * hf,
                a(away, 1.0) * d(home, 1.0) * self.avg)

    def predict(self, home, away, neutral=False):
        lh, la = self.expected(home, away, neutral)
        ph = [math.exp(-lh) * lh ** k / math.factorial(k) for k in range(MAX_GOALS + 1)]
        pa = [math.exp(-la) * la ** k / math.factorial(k) for k in range(MAX_GOALS + 1)]
        r = DIXON_COLES_RHO
        grid = [[ph[i] * pa[j] for j in range(MAX_GOALS + 1)] for i in range(MAX_GOALS + 1)]
        grid[0][0] *= 1 - lh * la * r
        grid[0][1] *= 1 + lh * r
        grid[1][0] *= 1 + la * r
        grid[1][1] *= 1 - r
        tot = sum(map(sum, grid))
        pH = pD = pA = 0.0
        best, bp = (1, 1), -1
        for i in range(MAX_GOALS + 1):
            for j in range(MAX_GOALS + 1):
                p = grid[i][j] / tot
                if i > j: pH += p
                elif i == j: pD += p
                else: pA += p
                if p > bp: best, bp = (i, j), p
        pick = max((pH, "1"), (pD, "X"), (pA, "2"))[1]
        # A legvalószínűbb pontos eredmény legyen összhangban a tippelt kimenetellel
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

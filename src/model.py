"""Poisson-alapú előrejelző modell (Maher / Dixon–Coles típus), külső csomag nélkül.

Minden csapatnak van egy támadóereje és egy védekezési gyengesége.
Várható gólok:  hazai = támadás_hazai * védekezés_vendég * átlag * hazai_előny * csapat_hazai_szorzó
                vendég = támadás_vendég * védekezés_hazai * átlag
A régebbi meccsek kisebb súllyal számítanak, a kevés adatú csapatok az átlag felé húzódnak.
Fáradtság: ha egy csapat 3 napon belül már játszott, kicsit kevesebb gólt szerez és többet kap.

v37 (2026-12-27, visszaméréssel igazolva: 16 185 korábbi + 2618 saját meccs):
- xG: a modell a gólok mellett a helyzetek minőségéből (xG) is tanul; ahol nincs xG (NB I), ott a lövésekből becsüljük.
- Sorozatonkénti gólátlag és hazai előny (a közös érték körül, kevés adatnál ahhoz húzva).
- A frissen feljutott csapatok az átlagnál gyengébbről indulnak.
- Az esélyek enyhe élesítése (temp), mert a modell a visszamérésben óvatosabb volt a kelleténél.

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
    "xg_w": 0.3,                   # az xG súlya a gólok mellett a tanulásban (0 = csak gólok)
    "league_k": 30.0,              # sorozatonkénti gólátlag és hazai előny: ennyi "meccsel" húzzuk a közös érték felé (0 = kikapcsolva)
    "new_shift": 0.1,              # feljutó kiinduló ereje: támadás 1 - érték, védekezés 1 + érték (0 = átlagos csapatként indul)
    "temp": 1.05,                  # az 1X2 esélyek élesítése (1 = nincs; nagyobb = magabiztosabb)
}
PSEUDO_XG = (0.21, 0.07, -0.02, -0.02)   # xG-becslés lövésekből: kaput eltaláló, egyéb lövés, szöglet, állandó


def _num(v):
    try:
        return float(str(v).replace("%", ""))
    except (TypeError, ValueError):
        return None


def match_xg(det):
    """(hazai xG, vendég xG) egy meccs részletes adataiból; xG híján lövésekből becsülve. None, ha nincs adat."""
    if isinstance(det, list):
        det = det[0] if det else None
    if not isinstance(det, dict):
        return None
    hid = (det.get("homeTeam") or {}).get("id")
    st = [{}, {}]
    for blk in det.get("statistics") or []:
        side = 0 if (blk.get("team") or {}).get("id") == hid else 1
        for x in blk.get("statistics") or []:
            st[side][x.get("displayName")] = _num(x.get("value"))
    xg = [s.get("Expected Goals") for s in st]
    if None not in xg and (xg[0] > 0 or xg[1] > 0):
        return xg[0], xg[1]
    out = []
    for s in st:
        sot = s.get("Shots on target")
        if sot is None:
            return None
        other = (s.get("Shots off target") or 0) + (s.get("Blocked shots") or 0)
        c = PSEUDO_XG
        out.append(max(0.05, c[0] * sot + c[1] * other + c[2] * (s.get("Corners") or 0) + c[3]))
    return (out[0], out[1]) if (st[0].get("Shots on target") or st[1].get("Shots on target")) else None


def attach_xg(matches):
    """A lejátszott meccsekhez hozzáírja az xG-t (xh, xa) a data/match_details fájljaiból."""
    for m in matches:
        if m.get("status") != "FINISHED" or "xh" in m:
            continue
        try:
            det = json.loads((DATA_DIR / "match_details" / f'{m["id"]}.json').read_text(encoding="utf-8")).get("match")
            xg = match_xg(det)
        except (OSError, ValueError, AttributeError):
            xg = None
        if xg:
            m["xh"], m["xa"] = xg
    return matches


def _season(d):
    return int(d[:4]) if d[5:7] >= "07" else int(d[:4]) - 1


def new_teams_index(matches):
    """{szezon: feljutók halmaza}: aki egy bajnokságban szerepel, de az előző szezonjában nem.
    A menetrendből számol (a még le nem játszott meccsekből is), így a szezon első fordulójára is tudja."""
    by = {}
    for m in matches:
        if m.get("comp") and m["comp"] != "CL":
            by.setdefault((m["comp"], _season(m["date"])), set()).update((m["home"], m["away"]))
    out = {}
    for (comp, s), teams in by.items():
        if (comp, s - 1) in by:
            out.setdefault(s, set()).update(teams - by[(comp, s - 1)])
    return out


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

    def fit(self, matches, now, iters=60, new_teams=None):
        """matches: dict-ek listája: home, away, hg, ag, date, comp (+ xh, xa, ha van xG) – lejátszott meccsek.
        new_teams: new_teams_index() eredménye (a feljutók kiinduló erejéhez)."""
        prior = self.p["prior"]
        xi = math.log(2) / self.p["half_life"]
        xw = self.p["xg_w"]
        scale = 1.0
        if xw:
            xs = [m for m in matches if m.get("xh") is not None]
            den = sum(m["xh"] + m["xa"] for m in xs)
            scale = sum(m["hg"] + m["ag"] for m in xs) / den if den else 1.0
        games = []
        for m in matches:
            days = max(0.0, (now - _parse(m["date"])).total_seconds() / 86400)
            hg, ag = m["hg"], m["ag"]
            if xw and m.get("xh") is not None:
                hg = (1 - xw) * hg + xw * scale * m["xh"]
                ag = (1 - xw) * ag + xw * scale * m["xa"]
            games.append((m["home"], m["away"], hg, ag, math.exp(-xi * days), m.get("comp")))
        teams = {t for g in games for t in g[:2]}
        comps = {g[5] for g in games}
        att = {t: 1.0 for t in teams}
        dfn = {t: 1.0 for t in teams}
        tw = sum(g[4] for g in games) or 1.0
        self.avg = (sum((g[2] + g[3]) * g[4] for g in games) / (2 * tw)) if games else 1.35
        home = 1.2
        avg = self.avg
        shift = self.p["new_shift"]
        self.newcomers = set((new_teams or {}).get(_season(now.isoformat()), ())) if shift else set()
        pa = {t: prior * avg * ((1 - shift) if t in self.newcomers else 1.0) for t in teams}   # kiinduló támadás
        pd = {t: prior * avg * ((1 + shift) if t in self.newcomers else 1.0) for t in teams}   # kiinduló védekezés
        sc0 = dict(pa); se0 = dict(pd)
        for h, a, hg, ag, w, _ in games:
            sc0[h] += w * hg; sc0[a] += w * ag
            se0[h] += w * ag; se0[a] += w * hg
        lb = {c: 1.0 for c in comps}   # sorozatonkénti gólátlag-szorzó
        lh = {c: 1.0 for c in comps}   # sorozatonkénti hazaielőny-szorzó
        lk = self.p["league_k"]
        for _ in range(iters):
            ca = {t: 0.0 for t in teams}
            cd = {t: 0.0 for t in teams}
            for h, a, hg, ag, w, c in games:
                b = avg * lb[c]; hf = home * lh[c]
                ca[h] += w * dfn[a] * hf * b; ca[a] += w * dfn[h] * b
                cd[h] += w * att[a] * b;      cd[a] += w * att[h] * hf * b
            for t in teams:
                att[t] = sc0[t] / (ca[t] + prior * avg)
                dfn[t] = se0[t] / (cd[t] + prior * avg)
            ma = sum(att.values()) / len(att) if att else 1
            md = sum(dfn.values()) / len(dfn) if dfn else 1
            att = {t: v / ma for t, v in att.items()}
            dfn = {t: v / md for t, v in dfn.items()}
            num = sum(w * hg for _, _, hg, _, w, _ in games)
            den = sum(w * att[h] * dfn[a] * avg * lb[c] * lh[c] for h, a, _, _, w, c in games)
            home = min(1.6, max(1.0, num / den)) if den else 1.2
            if lk:
                k = lk * avg * 2
                g_s = {c: 0.0 for c in comps}; e_s = {c: 0.0 for c in comps}
                h_s = {c: 0.0 for c in comps}; eh_s = {c: 0.0 for c in comps}
                for h, a, hg, ag, w, c in games:
                    x = w * att[h] * dfn[a] * avg * home
                    g_s[c] += w * (hg + ag); e_s[c] += x * lh[c] + w * att[a] * dfn[h] * avg
                    h_s[c] += w * hg;        eh_s[c] += x * lb[c]
                lb = {c: (g_s[c] + k) / (e_s[c] + k) for c in comps}
                lh = {c: (h_s[c] + k / 2) / (eh_s[c] + k / 2) for c in comps}
        self.att, self.dfn, self.home = att, dfn, home
        self.lb, self.lh = lb, lh

        # Csapatonkénti hazai előny: a hazai meccseken lőtt gólok a vártakhoz képest, erősen az 1,0 felé húzva
        self.team_home = {}
        k = self.p["team_home_k"]
        if k > 0:
            num = {t: 0.0 for t in teams}; den = {t: 0.0 for t in teams}
            for h, a, hg, ag, w, c in games:
                num[h] += w * hg
                den[h] += w * att[h] * dfn[a] * avg * lb[c] * home * lh[c]
            base = k * avg * home
            self.team_home = {t: (num[t] + base) / (den[t] + base) for t in teams}

        self.games = {t: 0 for t in teams}
        self.team_comp = {}   # a csapat bajnoksága (a legutóbbi nem BL-meccse alapján)
        for h, a, _, _, _, c in games:
            self.games[h] += 1; self.games[a] += 1
            if c and c != "CL":
                self.team_comp[h] = self.team_comp[a] = c
        return self

    def _comp(self, home, away, comp):
        """A meccs sorozata; ha nincs megadva: közös bajnokság, különben nemzetközi (BL)."""
        if comp is None:
            ch, ca = self.team_comp.get(home), self.team_comp.get(away)
            comp = ch if ch and ch == ca else "CL"
        return comp

    def expected(self, home, away, neutral=False, h_rest=None, a_rest=None, comp=None):
        s = self.p["new_shift"]
        a = lambda t: self.att.get(t, 1 - s if t in self.newcomers else 1.0)
        d = lambda t: self.dfn.get(t, 1 + s if t in self.newcomers else 1.0)
        c = self._comp(home, away, comp)
        base = self.avg * self.lb.get(c, 1.0)
        hf = 1.0 if neutral else self.home * self.lh.get(c, 1.0) * self.team_home.get(home, 1.0)
        lh = a(home) * d(away) * base * hf
        la = a(away) * d(home) * base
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
        grid = [[v / tot for v in row] for row in grid]
        t = self.p["temp"]
        if t != 1:   # az 1X2 esélyek élesítése; a pontos eredmények arányosan követik
            n = MAX_GOALS + 1
            o = [sum(grid[i][j] for i in range(n) for j in range(i)), sum(grid[i][i] for i in range(n)), 0.0]
            o[2] = 1 - o[0] - o[1]
            q = [max(x, 1e-12) ** t for x in o]
            f = [q[i] / sum(q) / max(o[i], 1e-12) for i in range(3)]
            grid = [[grid[i][j] * f[0 if i > j else 1 if i == j else 2] for j in range(n)] for i in range(n)]
        return grid

    def probs(self, home, away, neutral=False, h_rest=None, a_rest=None, comp=None):
        """Csak a három esély (gyors, a visszaméréshez)."""
        g = self._grid(*self.expected(home, away, neutral, h_rest, a_rest, comp))
        n = MAX_GOALS + 1
        pH = sum(g[i][j] for i in range(n) for j in range(i))
        pD = sum(g[i][i] for i in range(n))
        return pH, pD, 1 - pH - pD

    def predict(self, home, away, neutral=False, h_rest=None, a_rest=None, comp=None):
        lh, la = self.expected(home, away, neutral, h_rest, a_rest, comp)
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

    def top_scores(self, home, away, n=5, neutral=False, h_rest=None, a_rest=None, comp=None):
        """A legvalószínűbb pontos végeredmények: [("2-1", 0.11), ...], 2,5 gól feletti és BTTS esély."""
        grid = self._grid(*self.expected(home, away, neutral, h_rest, a_rest, comp))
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

"""Visszamérés és paraméterhangolás.

Visszamérés (backtest): minden hétre újratanítjuk a modellt CSAK az addig lejátszott meccseken,
és megnézzük, mennyire jók az adott heti meccsekre adott esélyek. Így a modell soha nem "lát a jövőbe".

Hangolás: a paramétereket a visszamérés ELSŐ 75%-án keressük meg, és csak akkor vesszük át,
ha a HÁTRALÉVŐ 25%-on (amit a hangolás nem látott) is jobbak, mint a régi beállítás.
Így egy változtatás nem ronthat a modellen.

Használat:  python src/tuning.py            # hangolás a data/ mappa adatain, eredmény: data/tuning.json
"""
import json
import math
import time
from datetime import datetime, timedelta, timezone

from config import DATA_DIR
from model import DEFAULTS, PoissonModel, attach_xg, load_params, new_teams_index, rest_days, rest_days_index

GRID = {
    "half_life": [90, 120, 180, 270, 365, 540, 730],
    "prior": [2, 3, 4, 6, 8, 10, 14],
    "rho": [0.0, -0.04, -0.08, -0.12, -0.16],
    "team_home_k": [0.0, 80.0, 40.0, 20.0, 10.0],
    "rest_pen": [0.0, 0.02, 0.03, 0.05, 0.08],
    "xg_w": [0.0, 0.15, 0.3, 0.45],
    "league_k": [0.0, 10.0, 30.0, 60.0],
    "new_shift": [0.0, 0.05, 0.1, 0.15, 0.2],
    "temp": [1.0, 1.05, 1.1],
}
FIT_KEYS = ("half_life", "prior", "team_home_k", "xg_w", "league_k", "new_shift")   # ezek változásakor újra kell tanítani


def _parse(d):
    return datetime.fromisoformat(d.replace("Z", "+00:00"))


def _week_start(d):
    d = _parse(d)
    return (d - timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


class Backtester:
    def __init__(self, matches, eval_from):
        self.finished = sorted((m for m in matches if m["status"] == "FINISHED" and m["hg"] is not None),
                               key=lambda m: m["date"])
        self.rest_idx = rest_days_index(matches)
        self.new_idx = new_teams_index(matches)
        weeks = {}
        for m in self.finished:
            if m["date"] >= eval_from:
                weeks.setdefault(_week_start(m["date"]), []).append(m)
        self.weeks = sorted(weeks.items())
        self.cache = {}

    def _models(self, params):
        key = tuple(params[k] for k in FIT_KEYS)
        if key not in self.cache:
            fits = []
            for ws, _ in self.weeks:
                iso = ws.isoformat()
                train = [m for m in self.finished if m["date"] < iso]
                fits.append(PoissonModel(dict(params)).fit(train, ws, iters=20, new_teams=self.new_idx))
            self.cache[key] = fits
        return self.cache[key]

    def run(self, params, part=None):
        """part: None = mind, 'tune' = első 75%, 'hold' = utolsó 25% hét."""
        fits = self._models(params)
        cut = int(len(self.weeks) * 0.75)
        idx = range(len(self.weeks)) if part is None else range(cut) if part == "tune" else range(cut, len(self.weeks))
        n = hits = 0
        ll = br = 0.0
        for wi in idx:
            model = fits[wi]
            model.p.update({k: params[k] for k in ("rho", "rest_pen", "temp")})
            for m in self.weeks[wi][1]:
                hr = rest_days(self.rest_idx, m["home"], m["date"])
                ar = rest_days(self.rest_idx, m["away"], m["date"])
                ph, pd, pa = model.probs(m["home"], m["away"], m.get("stage") == "FINAL", hr, ar, m["comp"])
                res = 0 if m["hg"] > m["ag"] else 1 if m["hg"] == m["ag"] else 2
                pr = (ph, pd, pa)
                ll -= math.log(max(pr[res], 1e-9))
                br += sum((pr[i] - (1 if i == res else 0)) ** 2 for i in range(3))
                hits += max(range(3), key=lambda i: pr[i]) == res
                n += 1
        n = n or 1
        return {"n": n, "logloss": round(ll / n, 4), "brier": round(br / n, 4), "accuracy": round(hits / n, 4)}


def tune(matches, budget_s=480, eval_from=None, log=print):
    now = datetime.now(timezone.utc)
    if eval_from is None:
        eval_from = (now - timedelta(days=430)).isoformat()   # kb. másfél szezon
    bt = Backtester(matches, eval_from)
    if len(bt.weeks) < 12:
        log("Kevés adat a hangoláshoz.")
        return None
    t0 = time.time()
    current = load_params()
    base = dict(DEFAULTS)
    best = dict(current)
    best_score = bt.run(best, "tune")["logloss"]
    log(f"Kiinduló (tuning rész): {best_score}")
    for _ in range(3):  # három kör koordinátánkénti keresés
        for key, values in GRID.items():
            for v in values:
                if time.time() - t0 > budget_s:
                    break
                cand = dict(best, **{key: v})
                s = bt.run(cand, "tune")["logloss"]
                if s < best_score - 1e-5:
                    best, best_score = cand, s
                    log(f"  javulás: {key}={v} -> {s}")
    # ellenőrzés a hangolás által nem látott részen
    hold_new = bt.run(best, "hold")
    hold_cur = bt.run(current, "hold")
    hold_base = bt.run(base, "hold")
    adopt = hold_new["logloss"] < hold_cur["logloss"] - 1e-5
    final = best if adopt else current
    result = {
        "date": now.date().isoformat(), "params": final, "adopted": adopt,
        "holdout": {"new": hold_new, "previous": hold_cur, "original": hold_base},
        "all": {"new": bt.run(final), "original": bt.run(base)},
        "seconds": round(time.time() - t0),
    }
    (DATA_DIR / "tuning.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    log(json.dumps(result, ensure_ascii=False, indent=1))
    return result


def needs_tuning(max_age_days=90):
    try:
        t = json.loads((DATA_DIR / "tuning.json").read_text(encoding="utf-8"))
        return (datetime.now(timezone.utc).date() - datetime.fromisoformat(t["date"]).date()).days > max_age_days
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return True


if __name__ == "__main__":
    from run import load_matches
    tune(attach_xg(load_matches()), budget_s=3600)

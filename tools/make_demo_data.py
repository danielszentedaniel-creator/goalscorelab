"""Kitalált (szimulált) demóadat készítése – API-kulcs nélküli kipróbáláshoz.

FIGYELEM: az eredmények NEM valódiak, csak a csapatnevek.
    python tools/make_demo_data.py && python src/run.py --offline --backfill
"""
import json
import math
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from config import DATA_DIR  # noqa: E402

random.seed(7)
NOW = datetime.now(timezone.utc)

PL = ["Arsenal", "Aston Villa", "Bournemouth", "Brentford", "Brighton", "Burnley", "Chelsea",
      "Crystal Palace", "Everton", "Fulham", "Leeds United", "Liverpool", "Man City", "Man United",
      "Newcastle", "Nottingham", "Sunderland", "Tottenham", "West Ham", "Wolves"]
CL_OTHERS = ["Real Madrid", "Barcelona", "Atlético", "Bayern", "Dortmund", "Leverkusen", "Inter",
             "Milan", "Juventus", "Napoli", "PSG", "Monaco", "Benfica", "Porto", "Sporting CP",
             "Ajax", "PSV", "Celtic", "Club Brugge", "Galatasaray", "Salzburg", "Shakhtar",
             "Slavia Praha", "Ferencváros", "Olympiacos", "Copenhagen", "Bodø/Glimt", "Atalanta",
             "Frankfurt", "Marseille", "Villarreal"]
LEAGUES = {
    "PD": ["Real Madrid", "Barcelona", "Atlético", "Villarreal", "Sevilla", "Real Sociedad", "Betis", "Athletic",
           "Valencia", "Girona", "Osasuna", "Celta", "Mallorca", "Getafe", "Rayo Vallecano", "Alavés",
           "Espanyol", "Elche", "Levante", "Oviedo"],
    "SA": ["Inter", "Milan", "Juventus", "Napoli", "Atalanta", "Roma", "Lazio", "Fiorentina", "Bologna", "Torino",
           "Udinese", "Genoa", "Como", "Cagliari", "Lecce", "Parma", "Verona", "Sassuolo", "Pisa", "Cremonese"],
    "BL1": ["Bayern", "Dortmund", "Leverkusen", "Leipzig", "Frankfurt", "Stuttgart", "Freiburg", "Wolfsburg",
            "Gladbach", "Mainz", "Union Berlin", "Hoffenheim", "Werder", "Augsburg", "Köln", "Heidenheim",
            "St. Pauli", "HSV"],
    "FL1": ["PSG", "Monaco", "Marseille", "Lille", "Lyon", "Nice", "Lens", "Rennes", "Strasbourg", "Toulouse",
            "Brest", "Nantes", "Auxerre", "Angers", "Le Havre", "Lorient", "Metz", "Paris FC"],
}
CL = ["Arsenal", "Liverpool", "Man City", "Chelsea", "Tottenham"] + CL_OTHERS

ids, strength = {}, {}
for i, t in enumerate(dict.fromkeys(PL + CL + [x for v in LEAGUES.values() for x in v])):
    ids[t] = 1000 + i
    strength[t] = (random.uniform(0.7, 1.5), random.uniform(0.7, 1.3))
for top in ["Man City", "Liverpool", "Arsenal", "Real Madrid", "Bayern", "PSG", "Barcelona", "Inter"]:
    strength[top] = (random.uniform(1.5, 1.9), random.uniform(0.55, 0.75))

mid = [1]


def poisson(lam):
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= random.random()
        if p < L:
            return k
        k += 1


def match(h, a, date, stage, md, neutral=False):
    mid[0] += 1
    ah, dh = strength[h]; aa, da = strength[a]
    hg, ag = poisson(1.4 * ah * da * (1 if neutral else 1.2)), poisson(1.4 * aa * dh)
    status = "FINISHED" if date < NOW - timedelta(hours=2) else "TIMED"
    t = lambda n: {"id": ids[n], "name": n, "shortName": n, "crest": None}
    return {"id": mid[0], "utcDate": date.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": status,
            "stage": stage, "matchday": md, "homeTeam": t(h), "awayTeam": t(a),
            "score": {"fullTime": {"home": hg if status == "FINISHED" else None,
                                   "away": ag if status == "FINISHED" else None}}}


def round_robin(teams):
    t = teams[:]
    rounds = []
    for _ in range(len(t) - 1):
        rounds.append([(t[i], t[-1 - i]) for i in range(len(t) // 2)])
        t = [t[0]] + [t[-1]] + t[1:-1]
    return rounds + [[(b, a) for a, b in r] for r in rounds]


def league(season, teams=None):
    teams = teams or PL
    start = datetime(season, 8, 16, 14, 0, tzinfo=timezone.utc)
    out = []
    for md, rnd in enumerate(round_robin(random.sample(teams, len(teams))), 1):
        day = start + timedelta(weeks=md - 1)
        for k, (h, a) in enumerate(rnd):
            out.append(match(h, a, day + timedelta(hours=2 * (k % 4)), "REGULAR_SEASON", md))
    return out


def ucl(season):
    out = []
    start = datetime(season, 9, 16, 20, 0, tzinfo=timezone.utc)
    for md in range(1, 9):
        day = start + timedelta(weeks=3 * md - 3) if md <= 6 else datetime(season + 1, 1, 13 + 7 * (md - 7), 20, tzinfo=timezone.utc)
        teams = random.sample(CL, len(CL))
        for k in range(0, len(teams), 2):
            out.append(match(teams[k], teams[k + 1], day + timedelta(days=(k // 2) % 2), "LEAGUE_STAGE", md))
    return out


def standings(matches):
    tab = {}
    for m in matches:
        if m["status"] != "FINISHED":
            continue
        h, a = m["homeTeam"]["name"], m["awayTeam"]["name"]
        hg, ag = m["score"]["fullTime"]["home"], m["score"]["fullTime"]["away"]
        for t, gf, ga in ((h, hg, ag), (a, ag, hg)):
            r = tab.setdefault(t, {"team": {"id": ids[t], "name": t, "shortName": t, "crest": None},
                                   "playedGames": 0, "won": 0, "draw": 0, "lost": 0,
                                   "goalsFor": 0, "goalsAgainst": 0, "points": 0})
            r["playedGames"] += 1; r["goalsFor"] += gf; r["goalsAgainst"] += ga
            if gf > ga: r["won"] += 1; r["points"] += 3
            elif gf == ga: r["draw"] += 1; r["points"] += 1
            else: r["lost"] += 1
    rows = sorted(tab.values(), key=lambda r: (-r["points"], -(r["goalsFor"] - r["goalsAgainst"]), -r["goalsFor"]))
    for i, r in enumerate(rows, 1):
        r["position"] = i
    return [{"type": "TOTAL", "group": None, "table": rows}]


def main():
    season = NOW.year if NOW.month >= 7 else NOW.year - 1
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for f in DATA_DIR.glob("*.json"):
        f.unlink()
    pl_now, cl_now = league(season), ucl(season)
    # egy élő meccs a demóhoz
    up = next(m for m in pl_now if m["status"] == "TIMED")
    up.update(status="IN_PLAY", utcDate=(NOW - timedelta(minutes=55)).strftime("%Y-%m-%dT%H:%M:%SZ"),
              score={"fullTime": {"home": 1, "away": 0}})
    files = {f"matches_PL_{season}.json": pl_now, f"matches_PL_{season - 1}.json": league(season - 1),
             f"matches_CL_{season}.json": cl_now, f"matches_CL_{season - 1}.json": ucl(season - 1),
             "standings_PL.json": standings(pl_now), "standings_CL.json": standings(cl_now)}
    for code, teams in LEAGUES.items():
        cur = league(season, teams)
        files[f"matches_{code}_{season}.json"] = cur
        files[f"matches_{code}_{season - 1}.json"] = league(season - 1, teams)
        files[f"standings_{code}.json"] = standings(cur)
    # demó góllövők és keretek
    first = ["Liam", "Noah", "Lucas", "Mateo", "Leo", "Hugo", "Marco", "Jonas", "Ádám", "Dani", "Kai", "Luca"]
    last = ["Silva", "Müller", "Rossi", "García", "Martin", "Kovács", "Smith", "Dubois", "Jensen", "Novak"]
    pos = ["Goalkeeper"] * 3 + ["Centre-Back"] * 4 + ["Left-Back", "Right-Back"] + ["Central Midfield"] * 4 + \
          ["Attacking Midfield", "Left Winger", "Right Winger", "Centre-Forward", "Centre-Forward"]
    comp_teams = {"PL": PL, "CL": CL, **LEAGUES}
    os.makedirs(DATA_DIR / "squads", exist_ok=True)
    for code, teams in comp_teams.items():
        sc = []
        for t in teams[:15]:
            sc.append({"player": {"name": f"{random.choice(first)} {random.choice(last)}"},
                       "team": {"id": ids[t], "shortName": t}, "goals": random.randint(2, 14),
                       "assists": random.randint(0, 7), "playedMatches": random.randint(8, 15)})
        files[f"scorers_{code}.json"] = sc
    for t in PL[:6] + ["Real Madrid", "Bayern"]:
        sq = {"id": ids[t], "name": t, "venue": None, "coach": f"{random.choice(first)} {random.choice(last)}",
              "squad": [{"name": f"{random.choice(first)} {random.choice(last)}", "position": p_,
                         "dateOfBirth": f"{random.randint(1992, 2006)}-0{random.randint(1, 9)}-1{random.randint(0, 9)}",
                         "nationality": random.choice(["England", "Spain", "France", "Hungary", "Brazil"])} for p_ in pos]}
        (DATA_DIR / "squads" / f"{ids[t]}.json").write_text(json.dumps(sq, ensure_ascii=False), encoding="utf-8")
    for name, obj in files.items():
        (DATA_DIR / name).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    print("Demóadat kész:", ", ".join(files))


if __name__ == "__main__":
    main()

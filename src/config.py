"""Beállítások – itt lehet ligát hozzáadni vagy a modellt hangolni."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"          # nyers adatok + tipp-előzmények
SITE_DIR = ROOT / "docs"          # a weboldal (GitHub Pages ezt szolgálja ki)

API_BASE = "https://api.football-data.org/v4"
API_KEY = os.environ.get("FOOTBALL_DATA_API_KEY", "")

# Követett sorozatok: football-data.org kód -> megjelenített név
# Ingyenes csomagban elérhető pl.: PL, CL, PD (La Liga), SA (Serie A),
# BL1 (Bundesliga), FL1 (Ligue 1), EC (Eb), WC (vb)
COMPETITIONS = {
    "PL": "Premier League",
    "CL": "Bajnokok Ligája",
}

# Modell
HALF_LIFE_DAYS = 180      # ennyi nap után fél súllyal számít egy régi meccs
PRIOR_MATCHES = 4         # kevés adatú csapatokat ennyi "átlagos meccsel" húzzuk az átlag felé
MAX_GOALS = 10            # eredménymátrix mérete
DIXON_COLES_RHO = -0.08   # alacsony gólszámú eredmények korrekciója (0 = kikapcsolva)

# Szezon-előrejelzés: tabellazónák (név, első hely, utolsó hely) sorozatonként
ZONES = {
    "PL": [("Bajnok", 1, 1), ("Top 4", 1, 4), ("Kiesés", 18, 20)],
    "CL": [("Top 8", 1, 8), ("Továbbjutás", 1, 24)],
    "PD": [("Bajnok", 1, 1), ("Top 4", 1, 4), ("Kiesés", 18, 20)],
    "SA": [("Bajnok", 1, 1), ("Top 4", 1, 4), ("Kiesés", 18, 20)],
    "BL1": [("Bajnok", 1, 1), ("Top 4", 1, 4), ("Kiesés", 17, 18)],
    "FL1": [("Bajnok", 1, 1), ("Top 3", 1, 3), ("Kiesés", 17, 18)],
}
SEASON_SIMULATIONS = 5000

# Meddig mutassuk a meccseket a weboldalon
SHOW_PAST_DAYS = 21
SHOW_FUTURE_DAYS = 21

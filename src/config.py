"""Beállítások – itt lehet ligát hozzáadni, a modellt hangolni, az oldalt testreszabni."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"          # nyers adatok + előrejelzés-előzmények
SITE_DIR = ROOT / "docs"          # a kész weboldal (ezt teszi közzé a GitHub Pages)
TEMPLATE_DIR = ROOT / "templates"

API_BASE = "https://api.football-data.org/v4"
API_KEY = os.environ.get("FOOTBALL_DATA_API_KEY", "")

# ---- Oldal ---------------------------------------------------------------
SITE_NAME = "GoalScoreLab"
BASE_URL = "https://goalscorelab.com"   # saját domain, perjel nélkül

# Süti nélküli látogatottságmérés (elég az egyiket kitölteni, üresen kikapcsolva)
GOATCOUNTER_CODE = ""          # pl. "goalscorelab"  ->  goalscorelab.goatcounter.com
CLOUDFLARE_ANALYTICS_TOKEN = ""  # a Cloudflare Web Analytics "token" értéke

# Telegram: a kulcsok a GitHub titkos beállításai közé kerülnek (lásd README)
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TELEGRAM_LANG = "hu"           # "hu" vagy "en"
TELEGRAM_POST_HOUR = 8         # ennyi órától (budapesti idő) posztol naponta egyszer

# ---- Követett sorozatok --------------------------------------------------
# football-data.org kód -> név magyarul / angolul. Ingyenes csomagban elérhető még:
# DED (Eredivisie), PPL (Primeira Liga), ELC (Championship), BSA (Brasileirão)
COMPETITIONS = {
    "PL": {"hu": "Premier League", "en": "Premier League"},
    "CL": {"hu": "Bajnokok Ligája", "en": "Champions League"},
    "PD": {"hu": "La Liga", "en": "La Liga"},
    "SA": {"hu": "Serie A", "en": "Serie A"},
    "BL1": {"hu": "Bundesliga", "en": "Bundesliga"},
    "FL1": {"hu": "Ligue 1", "en": "Ligue 1"},
    "NB1": {"hu": "NB I", "en": "NB I"},   # Highlightly API-ból (HIGHLIGHTLY_API_KEY); nélküle rejtve marad
}
# Ezek nem a football-data.org-ról jönnek
EXTERNAL_COMPETITIONS = {"NB1"}

# Szezon-előrejelzés: tabellazónák (kulcs, első hely, utolsó hely) sorozatonként
ZONES = {
    "PL": [("title", 1, 1), ("top4", 1, 4), ("releg", 18, 20)],
    "CL": [("top8", 1, 8), ("advance", 1, 24)],
    "PD": [("title", 1, 1), ("top4", 1, 4), ("releg", 18, 20)],
    "SA": [("title", 1, 1), ("top4", 1, 4), ("releg", 18, 20)],
    "BL1": [("title", 1, 1), ("top4", 1, 4), ("releg", 17, 18)],
    "FL1": [("title", 1, 1), ("top3", 1, 3), ("releg", 17, 18)],
    "NB1": [("title", 1, 1), ("top3", 1, 3), ("releg", 11, 12)],
}
SEASON_SIMULATIONS = 4000

# ---- Modell ----------------------------------------------------------------
HALF_LIFE_DAYS = 180      # ennyi nap után fél súllyal számít egy régi meccs
PRIOR_MATCHES = 4         # kevés adatú csapatokat ennyi "átlagos meccsel" húzzuk az átlag felé
MAX_GOALS = 10            # eredménymátrix mérete
DIXON_COLES_RHO = -0.08   # alacsony gólszámú eredmények korrekciója (0 = kikapcsolva)

# Csapatnév-javítások: az adatforrás néhol furcsa rövid neveket ad (forrásnév -> megjelenített név)
NAME_FIXES = {
    "Brighton Hove": "Brighton",
    "Shaktar": "Shakhtar Donetsk",
    "Shakhtar": "Shakhtar Donetsk",
    "Sl. Bratislava": "Slovan Bratislava",
    "Nottingham": "Nottingham Forest",
    "Barça": "Barcelona",
    "Leverkusen": "Bayer Leverkusen",
    "M'gladbach": "Gladbach",
    "Atleti": "Atlético Madrid",
    "PSV": "PSV Eindhoven",
    "Wolverhampton": "Wolves",
}

# Játékosadatok (keret, góllövők) – ha az ingyenes csomag nem adja, az oldal ezek nélkül működik
SQUADS_PER_RUN = 4          # futásonként ennyi csapat keretét frissíti (kíméli a percenkénti keretet)
SQUAD_MAX_AGE_DAYS = 14     # ennyi naponként frissül egy csapat kerete
SCORERS_MAX_AGE_HOURS = 6   # góllövőlisták frissítése

# Meccsoldalak: ennyi nappal korábbi / későbbi meccsekhez készül külön oldal
MATCH_PAGE_PAST_DAYS = 21
MATCH_PAGE_FUTURE_DAYS = 14

# Meddig mutassuk a meccseket a főoldalon
SHOW_PAST_DAYS = 14
SHOW_FUTURE_DAYS = 14

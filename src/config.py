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
}

# Szezon-előrejelzés: tabellazónák (kulcs, első hely, utolsó hely) sorozatonként
ZONES = {
    "PL": [("title", 1, 1), ("top4", 1, 4), ("releg", 18, 20)],
    "CL": [("top8", 1, 8), ("advance", 1, 24)],
    "PD": [("title", 1, 1), ("top4", 1, 4), ("releg", 18, 20)],
    "SA": [("title", 1, 1), ("top4", 1, 4), ("releg", 18, 20)],
    "BL1": [("title", 1, 1), ("top4", 1, 4), ("releg", 17, 18)],
    "FL1": [("title", 1, 1), ("top3", 1, 3), ("releg", 17, 18)],
}
SEASON_SIMULATIONS = 4000

# ---- Modell ----------------------------------------------------------------
HALF_LIFE_DAYS = 180      # ennyi nap után fél súllyal számít egy régi meccs
PRIOR_MATCHES = 4         # kevés adatú csapatokat ennyi "átlagos meccsel" húzzuk az átlag felé
MAX_GOALS = 10            # eredménymátrix mérete
DIXON_COLES_RHO = -0.08   # alacsony gólszámú eredmények korrekciója (0 = kikapcsolva)

# Meddig mutassuk a meccseket a főoldalon
SHOW_PAST_DAYS = 14
SHOW_FUTURE_DAYS = 14

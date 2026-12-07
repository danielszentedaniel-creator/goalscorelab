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
GOATCOUNTER_CODE = "goalscorelab"          # pl. "goalscorelab"  ->  goalscorelab.goatcounter.com
CLOUDFLARE_ANALYTICS_TOKEN = ""  # a Cloudflare Web Analytics "token" értéke

# Telegram: a kulcsok a GitHub titkos beállításai közé kerülnek (lásd README)
# Közösségi tippek: a Cloudflare Worker címe (GitHub → Settings → Secrets and variables → Actions → Variables: TIPS_API_URL)
TIPS_API_URL = os.environ.get("TIPS_API_URL", "").strip().rstrip("/")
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
# Derbik és klasszikus rangadók (a nevek a javított csapatnevek). (hazai/vendég sorrend mindegy)
DERBIES = [
    ("Arsenal", "Tottenham", "észak-londoni derbi", "North London derby"),
    ("Liverpool", "Everton", "Merseyside-derbi", "Merseyside derby"),
    ("Man City", "Man United", "manchesteri derbi", "Manchester derby"),
    ("Liverpool", "Man United", "északnyugati rangadó", "North-West derby"),
    ("Newcastle", "Sunderland", "Tyne–Wear-derbi", "Tyne–Wear derby"),
    ("Arsenal", "Chelsea", "londoni derbi", "London derby"),
    ("Chelsea", "Tottenham", "londoni derbi", "London derby"),
    ("Real Madrid", "Barcelona", "El Clásico", "El Clásico"),
    ("Real Madrid", "Atlético Madrid", "madridi derbi", "Madrid derby"),
    ("Sevilla FC", "Real Betis", "sevillai derbi", "Seville derby"),
    ("Athletic", "Real Sociedad", "baszk derbi", "Basque derby"),
    ("Barcelona", "Espanyol", "barcelonai derbi", "Barcelona derby"),
    ("Inter", "Milan", "milánói derbi", "Milan derby"),
    ("Roma", "Lazio", "római derbi", "Rome derby"),
    ("Juventus", "Torino", "torinói derbi", "Turin derby"),
    ("Juventus", "Inter", "Derby d'Italia", "Derby d'Italia"),
    ("Dortmund", "Schalke", "Revierderby", "Revierderby"),
    ("Bayern", "Dortmund", "Der Klassiker", "Der Klassiker"),
    ("HSV", "Bremen", "északi derbi", "Nordderby"),
    ("1. FC Köln", "Gladbach", "rajnai derbi", "Rhine derby"),
    ("PSG", "Marseille", "Le Classique", "Le Classique"),
    ("Olympique Lyon", "Marseille", "Olympico", "Olympico"),
    ("PSG", "Paris FC", "párizsi derbi", "Paris derby"),
    ("Lille", "RC Lens", "északi derbi", "Derby du Nord"),
    ("Nice", "Monaco", "Côte d'Azur-derbi", "Côte d'Azur derby"),
    ("Ferencváros", "Újpest", "örökrangadó", "Budapest's eternal derby"),
]
# Bármely két budapesti csapat meccse fővárosi derbi
CITY_DERBY_TEAMS = {"NB1": ({"Ferencváros", "Újpest", "MTK", "Honvéd", "Vasas"}, "fővárosi derbi", "Budapest derby")}
FEATURED_PER_WEEK = 2          # bajnokságonként legfeljebb ennyi kiemelt meccs egy héten
FEATURED_LOOKAHEAD_DAYS = 7    # ennyi nappal előre dől el, mely meccs kiemelt

# Hányszor játszik egymással két csapat egy szezonban (ahol a sorsolás nem teljes előre).
# NB I: 12 csapat, 33 forduló = mindenki mindenkivel háromszor. A még ki nem írt párosításokat
# a szezon-szimuláció semleges pályán számolja, amíg az adatforrás nem közli őket.
GAMES_PER_PAIR = {"NB1": 3}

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
    # NB I (Highlightly-nevek -> megszokott magyar nevek)
    "Gyori ETO FC": "Győri ETO",
    "Gyori ETO": "Győri ETO",
    "Ujpest": "Újpest",
    "Ujpest FC": "Újpest",
    "Budapest Honved": "Honvéd",
    "Budapest Honvéd": "Honvéd",
    "Ferencvárosi TC": "Ferencváros",
    "Ferencvarosi TC": "Ferencváros",
    "Debreceni VSC": "Debrecen",
    "Zalaegerszegi TE": "ZTE",
    "MTK Budapest": "MTK",
    "Vasas SC": "Vasas",
    "Kisvarda": "Kisvárda",
    "Nyiregyhaza": "Nyíregyháza",
    "Puskas Akademia": "Puskás Akadémia",
    "Diosgyori VTK": "Diósgyőr",
    "Diósgyőri VTK": "Diósgyőr",
    "Kecskemeti TE": "Kecskemét",
    "Kecskeméti TE": "Kecskemét",
    "Fehervar FC": "Fehérvár",
    "Fehérvár FC": "Fehérvár",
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

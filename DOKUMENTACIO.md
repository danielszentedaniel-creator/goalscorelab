# GoalScoreLab – teljes műszaki dokumentáció

Állapot: 2026. december 18. (v31). A repó aktuális kódja alapján készült.
Cél: ha bármi elromlik vagy elvész, ebből a leírásból az egész oldal újraépíthető, és egy új Claude-beszélgetés is
ebből tudja, mi hogyan működik. A rövid napi állapot az ATADAS.md-ben, a tervek a TERVEK.md-ben vannak.

**Ebben a fájlban nincs kulcs, jelszó vagy személyes adat.** A titkos értékek csak a GitHub Secretsben vannak.
Hogy melyik kulcs melyik fiókhoz tartozik, azt a „GoalScoreLab – fiókok és szolgáltatások” Claude Doc írja le.

Tartalom:
1. Áttekintés
2. Fiókok és szolgáltatások
3. A repó felépítése
4. Egy frissítés menete (10 percenként)
5. Adatforrások és keretek
6. Az adatfájlok (`data/`): mi pótolható, mi nem
7. Modell, előrejelzés, hangolás
8. A weboldal (`docs/`)
9. Automatikus tartalom: hírek, beszámolók, videók, saját cikkek
10. Közösségi tippjáték (Cloudflare)
11. Facebook és Instagram posztolás
12. Telegram
13. Állapotellenőrzés és riasztás
14. Titkok és változók
15. Újraépítés nulláról
16. Hibaelhárítás
17. Kiadás (zip-csomagok) és helyi kipróbálás

---

## 1. Áttekintés

- A GoalScoreLab statisztikai futball-előrejelző oldal. Címe goalscorelab.com, az angol változat a /en/ alatt van.
  **Nem fogadási tippoldal:** szorzó, irodanév és fogadási link nem jelenhet meg rajta.
- Hét sorozat: NB I (a magyar oldalon elöl), Premier League, Bajnokok Ligája, La Liga, Serie A, Bundesliga, Ligue 1.
- **Nincs szerver.** Egy GitHub Actions workflow 10 percenként lefut:
  1. letölti az adatokat,
  2. lefuttatja a modellt,
  3. legenerálja a teljes statikus oldalt a `docs/` mappába,
  4. kiteszi a GitHub Pagesre,
  5. végül kiposztolja a Facebook- és Instagram-posztokat.
- Az összes állapot (előrejelzések, hírek, letöltött adatok) a repóban van, JSON-fájlokban (`data/`).
  Minden futás commitot készít róla („Adatfrissítés …”).
- Egyetlen külső „élő” rész van: a közösségi tippjáték. Ez egy Cloudflare Worker, D1 adatbázissal.
- A program Python 3.12. Csak egy külső csomagot használ, a Pillow-t (képekhez). Minden más a Python saját könyvtára.

## 2. Fiókok és szolgáltatások

| Szolgáltatás | Mire | Megjegyzés |
|---|---|---|
| GitHub, repó `danielszentedaniel-creator/goalscorelab` (publikus) | kód, adat, Actions, Pages | itt a Secrets és a Variables |
| GitHub Pages | kiszolgálás | forrás: „GitHub Actions”, egyéni domain: goalscorelab.com |
| Porkbun | domain (goalscorelab.com) | auto-renew bekapcsolása javasolt |
| football-data.org | menetrend, eredmény, tabella, góllövők, keretek (NB I kivételével) | ingyenes csomag, percenként 10 kérés |
| Highlightly (highlightly.net), Football API Pro | NB I adatai, meccsrészletek, xG, videók, szorzók (csak méréshez) | 2026-12-16 óta előfizetve, havi 9,49 $, napi 7500 kérés |
| Cloudflare | Worker `goalscorelab-tips` + D1 adatbázis | ingyenes csomag, közösségi tippek |
| Microsoft Azure, Speech szolgáltatás (Free F0) | magyar hangalámondás a videókhoz | ingyenes szint: havi 500 ezer karakter, egy videó kb. 500; régió **North Europe** (`northeurope`; a West Europe nem fogadott új ügyfeleket) |
| Meta (Facebook-oldal + Instagram) | automatikus posztok | facebook.com/goalscorelab, Instagram @goal.scorelab (szakmai fiók, az oldalhoz kötve) |
| GoatCounter | látogatottság, süti nélkül | kód: `goalscorelab` (src/config.py) |
| Google Search Console | keresőindexelés | sitemap: goalscorelab.com/sitemap.xml |
| Gmail (projekt-e-mail) | fiókok, GitHub-riasztás | a cím a fiókok Docban |
| Telegram | napi poszt csatornára | **nincs beállítva**, kikapcsolva |

## 3. A repó felépítése

| Hely | Tartalom |
|---|---|
| `.github/workflows/update.yml` | a fő workflow, 10 percenként: frissítés, oldal kirakása, posztok |
| `.github/workflows/health.yml` | napi állapotellenőrzés 8:00-kor (magyar idő), hiba esetén e-mail |
| `src/` | a program (részletesen lent) |
| `templates/app.html` | a főoldal sablonja (az élő meccslista JavaScriptje is itt van) |
| `static/` | logók, ikonok, alap megosztási kép, `assets/tips.js` (tippjáték). Minden futáskor bemásolódik a `docs/`-ba. |
| `media/hatter.m4a` | a videók halk háttérzenéje (saját szintetizált zene, `tools/make_music.py` készítette; lecserélhető, ha jogtiszta) |
| `fonts/` | Inter betűtípus a generált képekhez (OFL licenc) |
| `cikkek/` | saját cikkek, egy cikk egy `.md` fájl (minta: `cikkek/minta.md`, a `minta…` fájlokat kihagyja) |
| `cloudflare/worker.js` | a tippjáték Workerének teljes kódja (a Cloudflare felületén kell beilleszteni) |
| `data/` | minden adat és állapot (6. pont) |
| `docs/` | **a kész weboldal, generált. Kézzel ne szerkeszd.** |
| `tools/make_demo_data.py` | kitalált demóadat a helyi kipróbáláshoz |
| `tools/make_music.py` | a háttérzene újragyártása (numpy + ffmpeg kell hozzá) |
| `ATADAS.md`, `TERVEK.md`, `DOKUMENTACIO.md`, `README.md` | leírások, az oldalon nem jelennek meg |

**A `src/` fájljai:**

| Fájl | Feladat |
|---|---|
| `run.py` | a fő folyamat, ez hívja sorban a többit |
| `config.py` | beállítások: sorozatok, tabellazónák, derbik, névjavítások, időablakok, modell-alapértékek |
| `fetch.py` | football-data.org: meccsek, tabellák, góllövők, keretek |
| `fetch_highlightly.py` | Highlightly: NB I meccsek és tabella, a közös napi keret számlálója (`data/hl_state.json`) |
| `details.py` | meccsrészletek (gólok, lapok, statisztika, xG) mind a 7 sorozatra, visszamenőleges xG-gyűjtés |
| `highlights.py` | videós összefoglalók (csak VERIFIED videók) |
| `market.py` | fogadóirodai valószínűségek, **csak** a modell méréséhez |
| `model.py` | Poisson / Dixon–Coles modell |
| `tuning.py` | visszamérés és negyedéves paraméterhangolás (`data/tuning.json`) |
| `season.py` | szezonvégi szimuláció (4000 lefutás) |
| `featured.py` | kiemelt meccsek kiválasztása (derbik, rangadók, BL-kieséses meccsek) |
| `news.py` | automatikus hírek (Aktualitások) |
| `community.py` | a tippjáték befagyott számainak letöltése, összevetés a modellel |
| `articles.py` | saját cikkek beolvasása a `cikkek/` mappából |
| `texts_auto.py`, `texts_article.py`, `texts_report.py`, `texts_method.py` | generált szövegek (HU + EN): meccs- és csapatszövegek, kiemelt elemzés, meccsbeszámoló, módszertan oldal |
| `site_builder.py` | az összes HTML-oldal, a sitemap, a robots.txt és a 404 elkészítése |
| `badges.py` | csapatmonogramok (címerek helyett: rövidítés + klubszínek) |
| `og_images.py` | megosztási képek a meccsoldalakhoz (`docs/og/`) |
| `social.py`, `social_post.py` | Facebook/Instagram posztok (11. pont) |
| `reels.py` | hangos álló videó (Reels) a cikkek meccseihez (11. pont) |
| `telegram.py` | napi Telegram-poszt (kikapcsolva) |
| `health.py`, `health_check.py` | állapotellenőrzés (13. pont) |

## 4. Egy frissítés menete (10 percenként)

**Az `update.yml` lépései:**
1. Időzítés: `*/10 * * * *`, és kézzel is indítható (*Actions → Run workflow*).
   A `concurrency: update` miatt egyszerre csak egy futás megy. A GitHub az ütemezést gyakran késlelteti,
   ezért a valóságban 10–40 percenként fut.
2. Python 3.12 és Pillow telepítése. Ha a Pillow nem települ, a futás megy tovább, de képek nélkül.
   Ilyenkor a FB/IG posztok sem mennek ki, mert azokhoz kép kell.
3. `python src/run.py` a titkokkal (14. pont).
4. Mentés: `git add data docs ':!docs/og' ':!docs/social'`. Ha volt változás, commit készül („Adatfrissítés ÉÉÉÉ-HH-NN ÓÓ:PP”, UTC), és push.
   A generált képek (`docs/og`, `docs/social`) szándékosan nem kerülnek a repóba.
5. Pages-kirakás: csak ha volt változás, vagy kézi indítás volt. A teljes `docs/` mappa kerül ki, a képekkel együtt.
   Hiba esetén 60, majd 120 másodperc után újrapróbálja (összesen 3 próba).
6. „Facebook és Instagram posztok” (`if: always()`): `python src/social_post.py`. Ha változott a
   `social_state.json` vagy a `social_queue.json`, külön commit készül: „Posztok …”.

**A `run.py` sorrendje:**
1. `health.capture()`: a napló figyelése az állapotellenőrzéshez.
2. Letöltés (`fetch.fetch_all`):
   - football-data.org, az NB I kivételével. Egy bajnokság hibája nem állítja meg a többit. Két hiba után a többit kihagyja.
   - Utána: Highlightly NB I, meccsrészletek, videók, szorzók.
   - Végül a góllövőlisták és a keretek.
   - Rossz football-data kulcsnál (400/401) a futás hibával leáll. Ez szándékos, hogy kiderüljön.
3. Meccsek betöltése és egységesítése. Az NB I azonosítói +1 000 000 000 eltolást kapnak, hogy ne ütközzenek.
4. Ha 90 napnál régebbi a `tuning.json`: paraméterhangolás (legfeljebb 7 perc).
5. Modell tanítása az összes lejátszott meccsen. A modell a nap elejéhez igazodik, napközben csak új eredmény változtat rajta.
6. Előrejelzések (`data/predictions.json`):
   - kezdés előtt minden futásban frissülnek,
   - **kezdéskor befagynak**,
   - ha egy meccsnek nincs előrejelzése, visszamenőleges („backfilled”) előrejelzés készül, csak a meccs előtti adatokból.
7. Kiértékelés: találat, pontos eredmény, Brier, élesben és összesen. Tévedéstípusok, sorozatok, magabiztossági sávok.
8. Tabellák, szezonvégi szimuláció, napi esély-előzmény (`forecast_history.json`).
9. Kiemelt meccsek (`featured.json`). A döntés meccsenként egyszer születik meg, és nem változik.
10. Meccsoldal-címek (`match_slugs.json`). A cím egyszer készül el, és megmarad, hogy a régi linkek ne törjenek el.
11. Hírek, közösségi tippek, piaci összevetés, saját cikkek, FB/IG posztok sorba állítása.
12. `docs/data.json`: a főoldal adatai. Csak valódi változáskor kap új `updated_at`-et.
13. Az összes statikus oldal (`site_builder.build`).
14. Telegram (ha be van állítva), majd az állapotellenőrzés (`data/health.json` és a rejtett állapotlap).

Minden nem kötelező rész (hírek, videók, tippek, posztok stb.) `try/except`-ben fut.
A hibájuk csak naplóüzenet, az oldal ettől még frissül. Ezeket az üzeneteket az állapotellenőrzés figyeli.

## 5. Adatforrások és keretek

**football-data.org** (`FOOTBALL_DATA_API_KEY`), ingyenes csomag:
- Futásonként: aktuális szezon meccsei és tabellája (6 sorozat). Az előző szezon csak egyszer töltődik le (tanulóadat).
- A szolgáltató néha régebbi, gyorsítótárazott választ ad. Ezért a meccseknél a frissebb `lastUpdated` nyer.
  A tabellánál a kevesebb lejátszott meccset mutató változatot nem veszi át, kivéve szezonváltáskor.
- Góllövőlisták 6 óránként. Keretek: futásonként 4 csapat, csapatonként 14 naponként.
  A lekérések ideje a `data/players_state.json`-ban van, **nem a fájl dátumában**. A git letöltéskor minden fájlt „mainak” lát (v29-es javítás).
- A percenkénti keretet a válaszfejlécek alapján tartja. 429-es hibánál vár.
- Kötelező forrásmegjelölés: „Football data provided by the Football-Data.org API”. Minden oldalon szerepel, ne töröld.

**Highlightly** (`HIGHLIGHTLY_API_KEY`), Pro csomag, cím: `soccer.highlightly.net`:
- Közös napi számláló: `data/hl_state.json` (`day`, `used`). A belső keret 7000 kérés naponta (a csomagban 7500 van).
- NB I: a teljes menetrend és tabella 3 óránként, meccs idején a napi meccsek kb. 20 percenként.
- Meccsrészletek (`details.py`):
  - A football-data meccseit dátum, bajnokság és csapatnév alapján párosítja.
  - A friss meccsek mennek elöl: kiemelt és NB I.
  - Visszamenőleges xG-gyűjtés: naponta legfeljebb 3000, futásonként 300 kérés. 2026-12-18-án ~3050 meccs megvan.
  - 100 kérés mindig marad tartaléknak.
  - **Az NB I-ben nincs xG** (0 értékek). A hat külföldi bajnokságban van.
- Videók (`highlights.py`): a kezdés után 3 órától, 4 napig, legfeljebb 3 videó meccsenként, csak VERIFIED.
  Az oldalon kattintásra töltődnek be, YouTube süti nélküli módban.
- Szorzók (`market.py`): a kezdés előtti 6 órában frissül, kezdéskor befagy („záró” becslés).
  Az irodák mediánját veszi, a haszonkulcs kivonásával. A forrás 28 napig őrzi a szorzókat.
  **Az oldalon csak az összesített mérés jelenik meg** („Modell vs. fogadóirodák”). Belső jelentés: `data/market_report.json`.
- A Highlightly saját előrejelzését („predictions”) nem tesszük ki az oldalra.

## 6. Az adatfájlok (`data/`): mi pótolható, mi nem

**Pótolhatatlan.** Ha elveszik, a történet elvész. A git-előzmény miatt a repó korábbi commitjaiból visszahozható.
- `predictions.json`: minden előrejelzés, a kezdéskor befagyott értékkel. 2026-12-18-án ~4170 meccs, ebből ~1275 éles, a többi visszamenőleges.
  **Ez az oldal hitelességének alapja. Soha ne töröld, és ne generáld újra.**
- `forecast_history.json`: a napi szezonvégi esélyek (a csapatoldalak grafikonja).
- `featured.json`, `match_slugs.json`: a kiemelt meccsek és a meccsoldal-címek. Ha elvesznek, a régi linkek eltörhetnek.
- `news.json` (hírarchívum, legfeljebb 400) és `news_state.json` (mi készült már el, hogy ne legyen dupla hír).
- `community.json`: a tippjáték befagyott számai. A D1-ből csak 4 napra visszamenőleg kéri le újra.
- `market/*.json`: záró szorzó-valószínűségek. 28 nap után a forrásból sem kérhetők le.
- `social_state.json`: a kiment posztok. Ha elvész, a program aznap újraposztolhatja az aznapi posztokat.

**Újra letölthető** (időbe vagy keretbe kerül):
- `matches_*.json`, `standings_*.json`, `scorers_*.json`, `squads/*.json`, `players_state.json`.
- `match_details/*.json`: xG és események, ~3050 fájl. Újragyűjtése napi 3000-es tempóban kb. 1–2 nap.
- `highlights/*.json`: csak 4 napra visszamenőleg kérhető újra.
- `hl_state.json`: napi számláló és párosítási gyorsítótár.
- `tuning.json`: újrahangolható. Ha hiányzik, az első futás hangol (lassú futás).
- `health.json`, `lastmod.json`, `market_report.json`, `social_queue.json`: minden futás újraírja.

## 7. Modell, előrejelzés, hangolás

- Poisson-modell Dixon–Coles-korrekcióval (`model.py`).
  - Minden csapatnak van támadóereje és védekezési gyengesége, plusz egy hazai előny, csapatonként is.
  - A régi meccsek súlya feleződik (`half_life` nap).
  - A kevés adatú csapatokat az átlag felé húzza (`prior`).
  - Fáradtsági levonás, ha egy csapat 3 napon belül már játszott (`rest_pen`; v37 óta 0, a visszamérésben nem segített).
  - A BL-meccsek összekötik a bajnokságokat.
  - **v37 (2026-12-27):**
    - **xG** (`xg_w` = 0,3): a tanulásban a gól 70%-ban, az xG 30%-ban számít. Forrás: `data/match_details/` („Expected Goals”).
      Ahol nincs xG (NB I), ott lövésekből becsüli (`PSEUDO_XG`: kaput eltaláló lövés 0,21, egyéb lövés 0,07).
      Az xG a meccs után néhány órával érkezik meg, addig a meccs csak a góljaival számít.
    - **Sorozatonkénti gólátlag és hazai előny** (`league_k` = 30): a közös érték körül, kevés adatnál ahhoz húzva.
    - **Feljutók** (`new_shift` = 0,1): támadás 0,9-ről, védekezés 1,1-ről indul. A feljutókat a program a menetrendből
      ismeri fel (aki a bajnokság előző szezonjában nem szerepelt): `new_teams_index()`.
    - **Élesítés** (`temp` = 1,05): az 1X2 esélyek enyhe széthúzása, mert a modell a visszamérésben óvatosabb volt a kelleténél.
    - A modell beállításainak változása napján nem készül „szezonvégi esély változott” hír (`news.py`, `model_changed`).
- A tipp (`pick`) a legnagyobb valószínűségű kimenetel. A legvalószínűbb pontos eredmény ehhez igazodik.
  A döntetlen szinte soha nem a legnagyobb esély, ezért **a modell gyakorlatilag soha nem tippel X-et.** Megvizsgálva (2026-12-27):
  ez nem hiba. A döntetlenre adott esély pontos (jósolt 24,5%, tényleges 23,8%), és a fogadóirodák 312 meccsből egyszer sem tippeltek X-et.
- Hangolás (`tuning.py`), 90 naponként magától:
  - heti visszamérés,
  - a paraméterrács keresése a meccsek első 75%-án,
  - **csak akkor veszi át** az új beállítást, ha a maradék 25%-on is jobb (logloss).
  - Kézzel: `python src/tuning.py`.
  - A jelenlegi paraméterek (2026-12-27, kézi frissítés, v37): half_life 365, prior 4, rho −0,08, team_home_k 40, rest_pen 0,
    xg_w 0,3, league_k 30, new_shift 0,1, temp 1,05. Előtte (2026-12-05): half_life 540, prior 8, rho −0,08, team_home_k 20, rest_pen 0,02.
  - A v37 visszamérése: saját adat (2618 meccs) logloss 1,0009 → 0,9945, Brier 0,5971 → 0,5924, találat 51,6% → 52,5%.
    Külső ellenőrzés (football-data.co.uk, 5 nagy bajnokság, 2016/17–2024/25, 16 185 meccs): logloss 0,9866 → 0,9797,
    találat 52,55% → 53,23%, mind a 9 szezonban és mind az 5 bajnokságban jobb. Fogadóirodák ugyanott: 0,9610 / 54,4%.
    A mérő programok: a projekt fájljai között, `modell-meres/` mappa.
- **Szabály:** a modellen csak visszaméréssel igazolt javulás után változtatunk.
- Szezonvégi esélyek: a hátralévő meccsek 4000-szeri szimulációja, zónák a `config.py`-ban (`ZONES`).
  Az NB I-ben a még ki nem írt harmadik kört semleges pályán számolja.
- Mérések (ATADAS.md-ben a friss számok): 2026-12-27-én élesben 171 meccs, 47,4% találat, Brier 0,618 (még a régi modellel).
  Visszamenőleg ~3000 meccs, 50%, Brier 0,60.

## 8. A weboldal (`docs/`)

| Oldal | Magyar cím | Angol cím |
|---|---|---|
| Főoldal (élő meccslista, tabellák, pontosság, tippjáték) | `/` | `/en/` |
| Bajnokság | `/bajnoksag/<liga>/` | `/en/league/<liga>/` |
| Csapatlista / csapatoldal | `/csapatok/`, `/csapat/<név>/` | `/en/teams/`, `/en/team/<név>/` |
| Meccsoldal (előzetes, beszámoló, videók, „Tippeld meg!”) | `/meccs/<hazai>-<vendég>-<dátum>/` | `/en/match/…/` |
| Hírek | `/aktualitasok/` | `/en/news/` |
| Saját cikkek | `/cikkek/`, `/cikkek/<slug>/` | `/en/articles/`, `/en/article/<slug>/` |
| Módszertan | `/hogyan-szamolunk/` | `/en/methodology/` |
| Rólunk | `/rolunk/` | `/en/about/` |
| Rejtett állapotlap (noindex, nincs a sitemapben) | `/allapot-gsl7k3/` | – |
| Egyéb | `sitemap.xml`, `robots.txt`, `404.html`, `data.json` | |

- A főoldal előre kirajzolt HTML (a Google-nek), és a `data.json`-ból frissíti magát a böngészőben.
- Meccsoldal a −21 és +14 nap közötti meccsekhez készül. A régiek archívumként megmaradnak, és a sitemapben is benne vannak.
- **Belső linkek a meccsoldalon (v32)**: „A forduló többi meccse” (ugyanaz a bajnokság és forduló, forduló nélkül ±3 nap)
  és „A csapatok következő meccsei” (csapatonként a következő 2). Csak létező meccsoldalra linkel (`related_matches_html`).
- **Sablonverzió (v32)**: `MATCH_PAGE_VERSION` a `site_builder.py`-ban. Ha a meccsoldal sablonja változik, növeld eggyel:
  az archív oldalak egyszer újragenerálódnak (így kapták meg a nov. 20–25-i oldalak is az eredményes címet).
- **Sitemap-dátum (`lastmod.json`)**: egy oldal dátuma csak akkor lép mára, ha a tartalma változott. A kiemelt meccsek
  cikk-adatában a `dateModified` is a valódi utolsó változás napja (korábban minden nap „ma” volt, ezért az oldal naponta változott).
- Megosztási képek: 1200×630, `docs/og/`, minden futás újrarajzolja. Pillow nélkül az alapkép (`static/assets/og-image.png`) megy.
- Címerek helyett monogramok (a címerek jogvédettek).
- A szöveg végén mindenhol ott van: „Az előrejelzések statisztikai becslések, nem fogadási ajánlások.”
- Látogatottság: GoatCounter, süti nélkül, ezért nem kell süti-felugró. A Cloudflare Web Analytics be van építve, de üres, tehát kikapcsolva.
- A domain a Pages beállításaiban van megadva (Settings → Pages → Custom domain). **A repóban nincs CNAME fájl**, mert az Actions-alapú kirakásnál nem kell.

## 9. Automatikus tartalom

- **Hírek** (`news.py`), HU + EN:
  - meglepetés-eredmény: győzelemnél 20% alatti, döntetlennél 17% alatti esély,
  - kiemelt meccs előzetese és eredménye, új éllovas, kiesőzóna,
  - legalább 10 százalékpontos változás a szezonvégi esélyben,
  - sorozatok, góllövő-mérföldkövek, heti összefoglaló, beszámolók, a látogatók tippjei.
  - Minden hír azonosító alapján egyszer készül el. Ha egy futásban 6-nál több góllövő-hír jönne, egyet sem ír (újraszinkron elleni védelem).
- **Meccsbeszámolók** (`texts_report.py`): a Highlightly-eseményekből, saját mondatokkal. Ha az események nem egyeznek a végeredménnyel, a gólsorrendet kihagyja.
- **Kiemelt meccsek elemzése** (`texts_article.py`): csak a saját számainkból, kitalált tény nélkül.
- **Saját cikkek** (`cikkek/*.md`):
  - fejléc: `cim`, `datum` (kötelező), `title`, `meccs`, `csapat`, `leiras`, `description`, utána `---`, majd a szöveg.
  - Angol rész: `===EN===` után.
  - A `datum` előtti napokon a cikk nem jelenik meg.
  - Feltöltés: GitHub → `cikkek` → *Add file → Create new file*.

## 10. Közösségi tippjáték (Cloudflare)

- Böngésző oldal: `static/assets/tips.js`.
  - Regisztráció nincs. A böngésző egy véletlen azonosítót kap (localStorage).
  - Meccsenként egy tipp. Kezdésig módosítható, és a kezdés előtti két hétben nyílik meg.
- Worker: `cloudflare/worker.js`, neve `goalscorelab-tips`, D1 adatbázis `DB` néven kötve.
  - Végpontok: `GET /tips?ids=…` (darabszámok), `POST /tip` (tipp), `GET /` (állapot).
  - A kezdési időket a goalscorelab.com/data.json-ból veszi, így kezdés után elutasítja a tippet.
  - Nem tárol IP-címet, nevet vagy sütit. Egyszerű memóriabeli korlát: 10 percenként 120 kérés.
  - A tábla első kéréskor magától létrejön (`tips`).
- A Worker címe a GitHub **Variables** között van: `TIPS_API_URL`. Ez nem titok, és ha üres, a tippjáték rejtve marad.
- A frissítés a kezdés után letölti és befagyasztja a számokat (`data/community.json`). A Pontosság fülön látszik a modell és a közösség összevetése.

## 11. Facebook és Instagram posztolás

**Élesben működik 2026-12-18 óta.** Az első poszt 9:42-kor ment ki („Mai meccsek”), mindkét helyre.

- **Előkészítés** (`run.py` → `social.prepare()`):
  - eldönti, mi esedékes,
  - sorba teszi: `data/social_queue.json`,
  - megrajzolja az 1080×1080-as képet a `docs/social/<kulcs>.jpg` helyre (a repóba nem kerül be, a Pagesre igen).
- **Kiposztolás** (`update.yml` utolsó lépése → `social.post()`), az oldal kirakása után:
  - megvárja, hogy a kép elérhető legyen a goalscorelab.com/social/… címen,
  - Facebook: `{page_id}/photos`,
  - Instagram: `{ig_id}/media` → FINISHED állapot → `media_publish`,
  - beírja a `data/social_state.json`-ba, és commitol („Posztok …”).

| Poszt | Kulcs | Mikor (magyar idő) | Feltétel |
|---|---|---|---|
| ⚽ Mai meccsek | `morning-<dátum>` | 9:00–12:00 | van aznap még el nem kezdett meccs |
| 🌙 Ez történt ma | `evening-<dátum>` | 23:00–3:00 | 23 és 0:30 között csak akkor, ha minden meccs lement, 0:30 után a befejezettekkel is |
| 😮 Meglepetés | hír-azonosító | 8:00–23:30 | legfeljebb 4 órás meglepetés-hír, naponta egy |
| 📝 Új cikk | `art-<slug>` | 10:00–21:00 | a cikk dátuma a mai nap |

- Naponta legfeljebb 4 poszt. Egy képen legfeljebb 6 meccs. Sorrend: kiemelt, majd NB I, BL, PL, végül a többi.
- Szöveg vége: „Statisztikai előrejelzés, nem fogadási tanács.” és hashtagek (v34 óta az „Új cikk” posztban is).
- **Meccs nélküli napon nincs poszt.** Javaslat van rá (ATADAS 1b), „mehet” kell hozzá.
- Dupla poszt ellen: a `posted` kulcsai 60 napig megmaradnak. Ha a Facebook kiment, de az Instagram nem, a következő próba csak az Instagramot küldi.
- Hiba esetén:
  - ha a kép még nem érhető el, a poszt a sorban marad,
  - három Meta-hiba után a poszt kikerül a sorból,
  - a 4 óránál régebbi sorbeli poszt törlődik,
  - az utolsó hiba a `social_state.json` → `last_error` mezőben van (a token kitakarva).
- Kulcs: **`META_PAGE_TOKEN`**.
  - A kód először felhasználói kulcsként próbálja (`me/accounts`): megkeresi a „goalscorelab” nevű oldalt, és annak oldal-kulcsával posztol.
  - Ha ez nem megy, a tokent oldal-kulcsnak veszi.
  - Az Instagram-azonosítót az oldalhoz kötött szakmai fiókból olvassa ki. A `page_id` és az `ig_id` a state-fájlba kerül, de minden posztoláskor újra felderíti őket.
  - Graph API: v24.0 (felülírható a `META_GRAPH_VERSION`-nel, most nincs megadva).
- Teszteléshez (csak helyben): `SOCIAL_DRY=1`, `SOCIAL_NOW`, `SOCIAL_SITE`, `META_GRAPH_BASE`.

### 11/a. Hangos videó (Reels) – v34, 2026-12-19

- **Mikor:** az „Új cikk” posztnál, ha a cikkben van `meccs:` sor, a meccs még nem kezdődött el, és van előrejelzés.
  Ilyenkor a poszt kép helyett videó: Facebook Reels + Instagram Reels (a feedben is megjelenik).
- **Tartalom** (`src/reels.py`): 1080×1920, 30 fps, 5–6 kép áttűnéssel:
  cím → modell-esélyek + legvalószínűbb eredmény → tabella → forma (utolsó 5 bajnoki) →
  góllövők (ha a football-data góllövőlistája mindkét csapatra megvan; NB I-ben nincs) vagy egymás elleni meccsek → zárókép.
  Minden képen: „Statisztikai előrejelzés, nem fogadási tanács.” Szorzó, iroda nincs benne.
- **Hang:** Azure Speech, alapból `hu-HU-NoemiNeural` (női). Férfi hanghoz: Variable `AZURE_SPEECH_VOICE` = `hu-HU-TamasNeural`.
  A szöveget a program írja az adatokból (kb. 500 karakter, 30–40 mp). Minden képhez külön mondat, a kép addig marad, amíg a hang tart.
- **Kiejtés:** `data/kiejtes.json`. `csapatnevek`: a képen látható név → kimondott alak (az „a/az” névelőt is ez dönti el);
  `kiejtes`: szó → kimondott alak (pl. `"Mbappé": "Embappé"`). Bővíthető, a következő videótól él.
- **Hangellenőrzés (v38):** az Azure nyers PCM-et küld (`raw-48khz-16bit-mono-pcm`). Minden mondat hangerejét megméri;
  ha egy mondat néma (átlag −50 dB alatt) vagy fél mp-nél rövidebb, nem készül videó, a poszt képpel megy ki.
  A beszédet egységes hangerőre (csúcs kb. −1 dB) erősíti. A mért értékek: `social_queue.json` és kiposztolás után
  `social_state.json` → `posted.<kulcs>.video_info.voice` (`peak_db`, `rms_db`, mondatonként `parts`).
- **Zene:** `media/hatter.m4a`, halkan (12%) a hang alatt, beszéd közben automatikusan még halkabb (sidechain), a végén elhalkul. Ha a fájl hiányzik, zene nélkül készül.
- **Menet:** `prepare()` elkészíti a `docs/social/<kulcs>.mp4`-et (a repóba nem kerül) → az oldal kirakása után `post()`:
  Facebook: `{page}/video_reels` start → `rupload.facebook.com` (`file_url` fejléc) → állapot → finish (PUBLISHED);
  Instagram: `{ig}/media` (`media_type=REELS`, `video_url`) → FINISHED (legfeljebb 6 perc) → `media_publish`.
- **Ha valami nem megy, a poszt nem vész el:**
  nincs Azure-kulcs, vagy a videó elkészítése hibás → a megszokott képes poszt megy ki ugyanabban a futásban;
  a Meta kétszer elutasítja a videót, vagy háromszor nem érhető el → a következő futás képpel posztol (ahová még nem ment ki).
  Hibák: `social_queue.json` → `video_error`, `social_state.json` → `last_error`. Videós posztnál a `posted` bejegyzésben `fb_video` / `ig_video`.
- **ffmpeg:** a gépen lévőt használja, ha nincs, az `imageio-ffmpeg` csomagét (a workflow telepíti).
- Helyi teszt kulcs nélkül: `REELS_SILENT=1` (néma hang, a zene és a képek valódiak).

## 12. Telegram

- `telegram.py`: naponta egyszer, 8 óra után poszt egy csatornára (tegnapi eredmények és mai előrejelzések).
- **Nincs beállítva:** nincs `data/telegram_state.json`, tehát még sosem posztolt.
  Bekapcsoláshoz két Secret kell: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (lépések a README-ben).
- Független a Facebook/Instagram posztolástól.

## 13. Állapotellenőrzés és riasztás

- `health.py` minden futás végén elkészíti a `data/health.json`-t és a rejtett állapotlapot: goalscorelab.com/allapot-gsl7k3/.
- Öt pont:
  1. hibaüzenet vagy kihagyott lépés a naplóban,
  2. meccs után 24 órán belül nincs hír,
  3. a góllövőlista 3 napnál, a keret 17 napnál régebbi,
  4. hiányzó keret, vagy eredmény nélküli meccs a kezdés után 4 órával,
  5. 2 óránál régebben sorban álló FB/IG poszt.
- A `since` mező mutatja, mióta tart egy hiba.
- `health.yml` naponta 7:00 UTC-kor fut (télen 8:00, nyáron 9:00 magyar idő). Hibával áll le, ha:
  - egy hiba 6 óránál régebbi, vagy
  - 8 órája nincs adatfrissítő commit.
  Ilyenkor a GitHub e-mailt küld a repó tulajdonosának, naponta legfeljebb egyet.

## 14. Titkok és változók

GitHub → repó → *Settings → Secrets and variables → Actions*. **Értéket soha ne írj chatbe vagy fájlba.**

| Név | Típus | Kötelező? | Mire |
|---|---|---|---|
| `FOOTBALL_DATA_API_KEY` | Secret | igen (nélküle a futás leáll) | football-data.org |
| `HIGHLIGHTLY_API_KEY` | Secret | erősen ajánlott (nélküle nincs NB I, beszámoló, videó, xG) | Highlightly |
| `META_PAGE_TOKEN` | Secret | posztokhoz | Facebook/Instagram |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Secret | nem (most nincs megadva) | Telegram |
| `TIPS_API_URL` | **Variable** | tippjátékhoz | a Cloudflare Worker címe |
| `AZURE_SPEECH_KEY` | Secret | videóhoz (nélküle képes poszt megy) | Azure Speech, KEY 1 |
| `AZURE_SPEECH_REGION` | Secret | videóhoz | `northeurope` (ez van beállítva; ha üres, a kód `westeurope`-ot próbál) |
| `AZURE_SPEECH_VOICE` | Variable | nem | más hang, pl. `hu-HU-TamasNeural` |

A Cloudflare Workerhez nem kell kulcs a GitHubon. A Worker a D1 adatbázist a saját kötésén (binding) keresztül éri el.

## 15. Újraépítés nulláról

Akkor kell, ha a repó, a fiók vagy a Pages elveszne. A sorrend fontos.

1. **Kód és adat.** Ha van mentés vagy klón, abból hozd vissza a teljes repót, **a `data/` mappát mindenképp.** Ha nincs mentés:
   - a kód a zip-csomagokból áll össze (a projekt `releases/` mappája csak az utolsó változásokat tartalmazza, nem a teljes kódot),
   - ezért a legfontosabb mentés a repó időnkénti letöltése (*Code → Download ZIP*).
2. **Új repó** (publikus, hogy a Pages és az Actions ingyenes maradjon). Töltsd fel a fájlokat.
   A `.github/workflows/` két fájlját a GitHub szerkesztőben hozd létre.
3. **Secrets és Variables** (14. pont). Az új kulcsokat a szolgáltatók oldalán kérd le:
   - football-data.org: „My account”,
   - Highlightly: dashboard,
   - Meta: lásd 7. lépés.
4. **Actions engedélyezése:** *Settings → Actions → General*, „Read and write permissions” a workflow-knak. A workflow `permissions` része is ezt kéri.
5. **Pages:** *Settings → Pages → Source: GitHub Actions*. Custom domain: `goalscorelab.com`, utána „Enforce HTTPS”.
   - A Porkbun DNS-ben a GitHub Pages szabványos rekordjai kellenek: `A` rekordok a GitHub négy Pages IP-címére, és `www` CNAME a `<felhasználó>.github.io`-ra.
   - Az aktuális IP-ket a GitHub súgójában ellenőrizd („Managing a custom domain for your GitHub Pages site”).
   - Új GitHub-felhasználónál a CNAME célja változik.
   - A repóból nem látszik, hogy a DNS most a Porkbunnál vagy máshol van-e kezelve. Ezt a Porkbun felületén nézd meg.
6. **Első futás:** *Actions → Eredmények és előrejelzések frissítése → Run workflow*.
   - Ha a `data/tuning.json` hiányzik, az első futás hangol (+7 perc).
   - Ha a `data/` üres, az első futás letölti az aktuális és az előző szezont, és visszamenőleges előrejelzéseket számol.
   - Az **éles előrejelzések története viszont elveszett**, ha nincs meg a `predictions.json`.
7. **Meta-kulcs** (`META_PAGE_TOKEN`), ha újra kell. Gépről csináld, a Meta felülete változhat:
   - developers.facebook.com: alkalmazás („Business” típus), Graph API Explorer.
   - Felhasználói kulcs ezekkel az engedélyekkel: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`, `instagram_content_publish`, `business_management`.
   - Hosszú lejáratúvá alakítás (Access Token Debugger → „Extend”). Az ebből lekért oldal-kulcs (`me/accounts`) jellemzően nem jár le.
   - Bármelyik (a hosszú felhasználói vagy az oldal-kulcs) mehet a Secretbe, a kód mindkettőt kezeli.
   - Az Instagram-fióknak szakmai fióknak kell lennie, a Facebook-oldalhoz kötve.
8. **Tippjáték:**
   - Cloudflare → Workers & Pages → Create Worker (`goalscorelab-tips`), és illeszd be a `cloudflare/worker.js` tartalmát.
   - Storage & Databases → D1 → új adatbázis.
   - A Worker *Settings → Bindings* részén D1 database, **`DB`** néven.
   - A Worker címét (`https://goalscorelab-tips.<fiók>.workers.dev`) írd be a `TIPS_API_URL` változóba.
   - Ha a domain változik, a `worker.js` `SITE` és `ORIGINS` sorait is javítani kell.
9. **GoatCounter és Search Console:** README 1–2. pont. A GoatCounter kódja a `src/config.py`-ban van.
10. **Ellenőrzés:**
    - főoldal, egy meccsoldal, az állapotlap (minden pont zöld vagy szürke),
    - 9 és 12 óra között egy meccsnapon a „Mai meccsek” poszt,
    - másnap 8 órakor nem jön riasztó e-mail.

## 16. Hibaelhárítás

| Tünet | Hol nézd | Valószínű ok / teendő |
|---|---|---|
| Piros X az Actionsben | a futás naplója | leggyakrabban rossz vagy lejárt `FOOTBALL_DATA_API_KEY` („Az API elutasította…”) |
| Nem frissül az oldal, nincs új commit | Actions fül | a GitHub 60 nap repó-tevékenység nélkül leállítja az ütemezést (itt a commitok miatt nem valószínű), vagy elfogyott az Actions-keret, vagy a workflow ki van kapcsolva |
| Riasztó e-mail 8 órakor | állapotlap, `data/health.json` | a levél felsorolja a 6 óránál régebbi hibát |
| Nincs NB I / beszámoló / videó | `data/hl_state.json` (`error`, `used`) | Highlightly-kulcs, előfizetés vagy elfogyott napi keret |
| Nem jön FB/IG poszt | Actions → „Facebook és Instagram posztok” lépés; `social_state.json` → `last_error` | lejárt vagy visszavont token (Graph 190-es hiba), nem volt meccs, időablakon kívül van, vagy nincs Pillow |
| Cikk-poszt videó helyett képpel ment ki | `social_queue.json` → `video_error`, `last_error` | nincs vagy rossz `AZURE_SPEECH_KEY` (401), elfogyott az ingyenes keret, a meccs már elkezdődött, vagy a Meta elutasította a videót |
| „A posztkép még nem érhető el” | ugyanott | a Pages-kirakás nem sikerült vagy késett; a következő futás újrapróbálja |
| Góllövőlista vagy keret régi | `data/players_state.json` → `errors` | a football-data elutasítás; futásonként 4 keret frissül, ez lassú, de magától utoléri magát |
| Tippjáték nem jelenik meg | `TIPS_API_URL`, a Worker címe böngészőben (`{"ok":true}`) | üres változó, vagy a Worker / D1 hibás |
| Furcsa csapatnév | `src/config.py` → `NAME_FIXES` | új névjavítás kell |
| Rossz meccsoldal-cím vagy duplikált csapat | `data/match_slugs.json` | a cím egyszer jön létre; csak óvatosan, kézzel javítsd |

## 17. Kiadás (zip-csomagok) és helyi kipróbálás

- Munkamód:
  - Claude `goalscorelab-vNN.zip` csomagot ad, csak a változott fájlokkal, a repó szerinti mappaszerkezetben.
  - Feltöltés a GitHub webes felületén: *Add file → Upload files*, a zip **kicsomagolt** tartalmát húzd be, majd *Commit*.
  - A `.github/workflows/*.yml` fájlokat a GitHub szerkesztőben, teljes tartalomcserével kell frissíteni. A webes feltöltés ezt nem mindig engedi.
  - Utána: *Actions → Run workflow*.
- A csomagok másolata a Claude-projekt `releases/` mappájában van.
- Helyi kipróbálás:
  ```
  pip install pillow imageio-ffmpeg
  python tools/make_demo_data.py      # kitalált adat, csak üres data/ mappánál
  python src/run.py --offline --demo  # letöltés nélkül
  cd docs && python -m http.server 8000
  ```
  A `--offline` kapcsolóval a valódi `data/` mappán is fut, letöltés és Telegram nélkül. A posztokat helyben `SOCIAL_DRY=1` mellett lehet kipróbálni.

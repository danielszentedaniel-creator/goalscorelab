# GoalScoreLab – átadás új beszélgetéshez

Állapot: 2026. december 27. Ezt a fájlt az új Claude-beszélgetés elején kell elolvastatni
(„Olvasd el a github.com/danielszentedaniel-creator/goalscorelab repó ATADAS.md és TERVEK.md fájlját”).
**Teljes műszaki leírás és újraépítési útmutató: `DOKUMENTACIO.md`** (minden rész működése, adatfájlok, titkok, hibaelhárítás).

## Közös szabályok (a tulajdonos kérése)

- Magyarul beszélünk. Az oldal elsősorban magyar közönségnek szól (az angol változat másodlagos).
- **Javításba vagy új funkcióba csak akkor kezdünk, ha a tulajdonos azt írja: „mehet”.** Előtte javaslat, kérdés.
- Csak hosszú távon biztos változtatások. A modellen csak visszaméréssel igazolt javulás után változtatunk.
- Statisztikai előrejelző oldal, **nem fogadási tippoldal**: szorzó, irodanév, fogadási link nem jelenik meg.
- **Kulcs, jelszó soha nem kerül a chatbe**: csak GitHub Secrets. Személyes adatot (telefonszám stb.) nem ismétlünk.
- Feltöltés módja: Claude zip-csomagot ad (`goalscorelab-vNN.zip`, benne `src/`, néha `templates/`, `static/`),
  a tulajdonos a GitHub webes felületén tölti fel (*Add file → Upload files*), majd *Actions → Run workflow*.
  A `.github/workflows/update.yml`-t a GitHub szerkesztőben teljes tartalomcserével frissíti.
- Az utolsó kiadott csomag: **v38** (videók beszédhangjának javítása: `src/reels.py`, `src/social.py`; cikk: Aston Villa–Liverpool előzetes, dec. 30., ez teszteli a javított hangot; 2026-12-28).
  Előtte **v37** (modellfrissítés: xG, sorozatonkénti gólátlag és hazai előny, feljutók, élesítés; 2026-12-27).
  Előtte **v36** (cikk: Newcastle–Manchester City előzetes, dec. 26. 21:00, Reels-videóval; kiejtési szótár bővítése; 2026-12-23).
  Előtte **v35** (cikk: Arsenal–Manchester United előzetes, dec. 20., ez hozza az első Reels-videót; kiejtési szótár bővítése;
  doksi: Azure-régió northeurope, hangpróba-terv; kód nem változott; 2026-12-19).
  Előtte **v34** (hangos Reels-videó az „Új cikk” posztokhoz: `src/reels.py`, Azure Speech hang, saját háttérzene; 2026-12-19).
  Előtte v33 (első saját cikk: `cikkek/ujpest-ferencvaros-derbi-elozetes.md`, Újpest–Ferencváros előzetes, 2026-12-19; kód nem változott).
  Előtte v32 (keresőoptimalizálás: belső linkek, régi meccsoldalak, sitemap-dátumok, 2026-12-18).

## Az oldal felépítése

- Repó: `danielszentedaniel-creator/goalscorelab` (publikus). Domain: goalscorelab.com (Porkbun), kiszolgálás: GitHub Pages.
- Workflow (`update.yml`): ütemezett + kézi futás, `python src/run.py`, commit (`data`, `docs`, kivéve `docs/og`, `docs/social`),
  Pages-deploy 3 próbálkozással, utána Facebook/Instagram posztoló lépés (`src/social_post.py`).
- Bajnokságok: NB I (magyar oldalon elöl), PL, BL, La Liga, Serie A, Bundesliga, Ligue 1.
- Adatforrások:
  - **football-data.org** (ingyenes): menetrend, eredmény, tabella (NB I kivételével). Secret: `FOOTBALL_DATA_API_KEY`.
  - **Highlightly Pro** (előfizetve 2026-12-16, havi 9,49 $, napi 7500 lekérés, belső keret 7000): NB I adatok,
    meccsrészletek (`src/details.py`, xG is, NB I-ben nincs xG), videók (`src/highlights.py`, csak VERIFIED),
    szorzók (`src/market.py`, csak összehasonlításra). Secret: `HIGHLIGHTLY_API_KEY`. Állapot: `data/hl_state.json`.
- Modell: Poisson / Dixon–Coles (`src/model.py`), hangolás `data/tuning.json`. Előrejelzés kezdéskor befagy.
  **v37 óta xG-ből is tanul** (NB I-ben lövésekből becsülve), sorozatonként külön gólátlaggal és hazai előnnyel,
  a feljutók gyengébbről indulnak. Részletek és mérések: DOKUMENTACIO.md 7. pont.
- Tartalom: meccsbeszámolók (`src/texts_report.py`), hírek (`src/news.py`), saját cikkek (`cikkek/*.md`, minta: `cikkek/minta.md`).
- Közösségi tippjáték: Cloudflare Worker `goalscorelab-tips` + D1 (`cloudflare/worker.js`), cím: GitHub változó `TIPS_API_URL`.
- Facebook/Instagram automatikus posztolás (`src/social.py`): **élesben 2026-12-18 óta** (`META_PAGE_TOKEN` megadva,
  első poszt 9:42 „Mai meccsek”, FB + IG). Működése: DOKUMENTACIO.md 11. pont.
- **Hangos videó (v34)**: ha egy cikkhez meccs tartozik, az „Új cikk” poszt Reels-videó (FB + IG), magyar hanggal
  (Azure Speech, Secrets: `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`). Kulcs vagy hiba esetén a régi képes poszt megy. Kiejtés: `data/kiejtes.json`.
  Részletek: DOKUMENTACIO.md 11/a. A Reels-feltöltés működik (2026-12-20, 12-26), **de a két videón nem hallatszott a beszéd, csak a zene** (tulajdonos, 12-27).
  v38: hangerőmérés mondatonként, néma hangnál képes poszt, beszéd-normalizálás, zene lehalkítása beszéd alatt; mért értékek: `social_state.json` → `video_info.voice`. Azure-régió: northeurope.
- Telegram-poszt (`src/telegram.py`): **nincs beállítva** (nincs `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID`), kikapcsolva.
- Látogatottság: GoatCounter. Fiókok listája: Claude Doc „GoalScoreLab – fiókok és szolgáltatások”.

## Modellfrissítés (v37, 2026-12-27)

- Visszamérés a saját adaton (2618 meccs): találat 51,6% → 52,5%, Brier 0,597 → 0,592. Idei szezon: 52,7% → 54,0%.
- Külső ellenőrzés 16 185 korábbi meccsen (5 nagy bajnokság, 9 szezon): 52,6% → 53,2%, mind a 9 szezonban jobb.
  A fogadóirodák ugyanott 54,4%: a különbség nagyjából harmadát hoztuk be, a többi sérülés-, keret- és piaci információ.
- Élesben (2026-12-27, még a régi modellel): 171 meccs, 47,4% találat, Brier 0,618. A modell saját esélyei szerint 50,3% volt várható.
- Döntetlenek: megvizsgálva, nem hiba (jósolt 24,5%, tényleges 23,8%; a fogadóirodák sem tippelnek X-et).
- A v37 csak a még el nem kezdett meccsek előrejelzését változtatja; a befagyott és a visszamenőleges számok maradnak.
- **Ellenőrizni kb. február végén** (200+ új éles meccs után): az éles találat és a „Modell vs. fogadóirodák” különbsége csökkent-e.
- Következő automatikus hangolás: 2027. március vége (90 nap).

## Mérések (2026-12-16)

- Élesben: 119 meccs, 43,7% kimenetel-találat, Brier 0,648 (visszamenőleg ~3000 meccs: 50%, Brier 0,60).
- Modell vs. fogadóirodák (260 közös meccs, kb. 4 hét): találat 123 vs. 126, Brier 0,614 vs. 0,604.
- Sok döntetlen az utóbbi hetekben (kb. 29–31%); a modell sosem tippel X-et.
- xG-gyűjtés: két szezon visszamenőleg, napi 3000 / futásonként 300 lekérés; 2026-12-17-én ~3050 meccs megvan (szinte kész).

## Állapotellenőrzés (v30, 2026-12-18)

- `src/health.py` minden futás végén: `data/health.json` + rejtett állapotlap: **goalscorelab.com/allapot-gsl7k3/**
  (noindex, nincs a sitemapben). Öt pont: kihagyott lépés/hibaüzenet a naplóban; meccs után 24 órán belül nincs hír;
  góllövőlista 3 napnál, keret 17 napnál régebbi; hiányzó keret vagy eredmény (kezdés +4 óra); FB/IG poszt nem ment ki
  (2 óránál régebben sorban álló poszt). A `since` mező mutatja, mióta tart a hiba.
- `.github/workflows/health.yml` + `src/health_check.py`: naponta 8:00-kor (magyar idő); ha egy hiba 6 óránál régebbi,
  vagy 8 órája nincs adatfrissítő commit, a futás hibával áll le → a GitHub e-mailt küld (naponta legfeljebb egyet).

## Keresőoptimalizálás (v32, 2026-12-18)

- Search Console (dec. 4–16.): 48 kattintás, 5,9 ezer megjelenés, átlagos pozíció 19,3; 491 oldal jelent meg.
  A kattintások főleg az angol „X vs Y prediction” keresésekből és a meccsoldalakról jönnek; a csapatnevekre
  sok a megjelenés, de ott a hivatalos oldalak és a Wikipédia vannak elöl.
- v32: meccsoldalakon „A forduló többi meccse” + „A csapatok következő meccsei” (belső linkek);
  a 72 nov. 20–25-i archív meccsoldal régi sablonú címe/leírása helyett most az eredményes cím szerepel
  (a lapokon az eredmény eddig is ott volt, csak a cím és a leírás volt régi); a kiemelt meccsek `dateModified`
  mezője nem lép naponta, így a sitemap dátuma csak valódi változáskor frissül.
- Javasolt, még nem kért: főoldal címébe/leírásába NB I; csapatoldal-címek („meccsek, eredmények, tabella”);
  lejátszott meccs strukturált adata (kitalált helyszín helyett semmi, eredmény a leírásban; breadcrumb 2. eleme
  a bajnokságoldalra mutasson). Kb. január elején újra megnézni a Search Console-t (Lekérdezések, Oldalak).

## Javítva v29-ben (2026-12-17)

- A góllövőlisták **dec. 5. óta nem frissültek**, a keretek sem: a program a fájl dátumából döntött, de a GitHub
  letöltéskor minden fájlt „mainak” lát. Most a lekérések ideje a `data/players_state.json`-ban van.
- A keretlekérés az NB I-es (Highlightly-) csapatokat is a football-data.org-tól kérte → 400-as hiba, ami minden
  futásban megállította a többi keretet is (11 csapat kerete hiányzott). Most az NB I kimarad, és egy csapat hibája
  nem állítja meg a többit (hibák: `players_state.json` → `errors`).
- Góllövő-hírek: ha egy futásban 6-nál több jönne (pl. hosszabb kimaradás utáni újraszinkron), nem írunk belőlük hírt.
- A dec. 15–17-i „hírszünet” nem hiba volt: nem volt meccs a követett bajnokságokban.

## Nyitott teendők


1. ~~Meta-beállítás~~ – kész (2026-12-18), a posztok kimennek.
1b. **Posztok meccs nélküli napokra** („mehet” kell): ha aznap nincs meccs, most semmi nem
   megy ki. Javaslat: „Holnapi meccsek” előzetes; heti mérleg (modell találatai, modell vs. fogadóirodák);
   tabella-pillanatkép (pl. NB I élmezőny + bajnoki esélyek). Főleg válogatott- és téli szünetben számít.
2. **Meglepetés-hírek** a piaci esély figyelembevételével (jóváhagyva, a szorzók stabil működése után).
3. **Kis csomag** (még „mehet” kell): lábléc „© GoalScoreLab – minden jog fenntartva” + LICENSE; tippjáték: Vissza gomb
   után régi állapot (bfcache → `pageshow`); a privát repó + Cloudflare Pages kimérése (Actions-percek).
4. ~~Modell-ellenőrzés~~ – kész (v37, 2026-12-27). Következő: február végén éles számok ellenőrzése.
   További ötletek (csak visszaméréssel): NB I xG-forrás; piaci esély mint külön mérce marad (a modellbe nem kerül).
5. Később: saját cikkek a tulajdonostól (Claude formázza, fordítja), CS2 ötlet (TERVEK.md), cron-job.org.
6. Tulajdonos saját teendői: kétlépcsős azonosítás (Gmail, GitHub, Porkbun, Cloudflare, Facebook), Porkbun auto-renew.

Részletes tervek és háttér: `TERVEK.md`.

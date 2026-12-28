# GoalScoreLab – tervek és jegyzetek

Ez a fájl a repó gyökerében van, az oldalon nem jelenik meg.

## Highlightly előfizetés (ELŐFIZETVE: 2026. december 16.)

- **Football API · Pro**, havi fizetés: 9,49 $/hó (évesen 5,69 $/hó lenne, 40% kedvezmény; egy hónap próba után
  érdemes évesre váltani). Napi 7500 lekérés, a programban 7000 a belső keret. A kulcs ugyanaz maradt.
- Közvetlenül a highlightly.net-en (nem RapidAPI-n), a cím továbbra is `soccer.highlightly.net`.

**Ami már kész az előfizetéssel (v23–v27)**
- Minden meccs részletes adata (`src/details.py`), azonnali beszámolók.
- **xG-gyűjtés két szezonra visszamenőleg** (napi 3000, futásonként 300 lekérés): 2026-12-17-én ~3050 meccs megvan.
- **Videós összefoglalók** (`src/highlights.py`): csak ellenőrzött (VERIFIED) videók, kattintásra töltődnek be,
  YouTube süti nélküli módban; legfeljebb 3 videó meccsenként.
- **Fogadóirodai becslés csak összehasonlításra** (`src/market.py`): a Pontosság fülön „Modell vs. fogadóirodák”
  (találat + Brier, ugyanazokon a meccseken), szorzó és irodanév nem jelenik meg; belső jelentés:
  `data/market_report.json`. 2026-12-17: 260 közös meccs, találat 123 vs. 126, Brier 0,614 vs. 0,604.

**Még nyitva (nem sürgős)**
- Highlightly mint elsődleges forrás minden bajnokságban, football-data.org tartaléknak. Nagyobb átállás
  (csapat- és meccsazonosítók párosítása, a meglévő meccsoldal-címek megtartása).
- Több tartalom: „A forduló legjobbjai”, „A meccs számokban”, „Miért nem talált a modell?” (xG-vel).
- Pontosabb meglepetés-hírek a piaci esély figyelembevételével (jóváhagyva).

## Highlightly meccsrészletek kihasználása (forrás: highlightly.net/blogs/data-analysis-on-football-stats)

A `/matches/{id}` részletes válasz a cikk szerint: helyszín, játékvezető, időjárás, események perccel
(gólok, lapok, cserék), saját előrejelzés („predictions”), legjobb játékosok, lövésszintű adatok,
csapatstatisztika, hírlinkek. Bővített statisztika (xG, xA, nagy helyzetek, lövések helye) nem minden
bajnokságban érhető el, ezért a kódnak kezelnie kell a hiányzó mezőket.

**Mire használjuk**
- **Meccsbeszámolók** az eseményekből (gólszerzők, percek, lapok, félidő), saját megfogalmazásban.
- **xG a modellben**: ahol elérhető, a végeredmény mellett az xG-ből is tanulhat a modell. Ez lehet a
  legnagyobb javulás a pontosságban, mert jobban mutatja a valódi erőt, mint a gólok száma.
  Bevezetés csak visszaméréssel (a tuning holdout-próbáján bizonyítottan jobb legyen).
- **Statisztikával alátámasztott „Miért nem talált?”** (pl. „2,4 xG, mégis kikapott”).
- **„A meccs számokban”** blokk a meccsoldalon (lövések, labdabirtoklás, szögletek).
- A Highlightly saját „predictions” esélyeit **nem tesszük ki** az oldalra (a mi értékünk a saját modell),
  legfeljebb háttér-összehasonlításra.

**Megállapítva**: az NB I-ben nincs xG (0 értékek), a hat külföldi bajnokságban van.

## Közösségi tippjáték (élesben: 2026. december 8. óta – Cloudflare Worker „goalscorelab-tips” + D1, TIPS_API_URL változó)

- **Hol**: főoldali meccskártyák („Te mit tippelsz? Hazai / Döntetlen / Vendég”, egy koppintás);
  meccsoldal „Tippeld meg!” doboz (pontos eredmény is); saját mérleg (gépen oldalsáv, mobilon Pontosság fül).
- **Szabályok**: meccsenként egy tipp böngészőnként (a főoldalon és a meccsoldalon ugyanaz a tipp);
  kezdésig módosítható (a régi kikerül az összesítésből); kezdés után lezárva.
- **Összesítés**: „Látogatók: 58% · 24% · 18% (312 tipp)” a modell mellett; kezdéskor befagyasztva;
  a Pontosság fülön a modell vs. a közösség; hírek (pl. „a látogatók 71%-a a Fradit tippelte…”).
- **Technika**: névtelen darabszámok egy ingyenes Cloudflare Worker + adatbázis szolgáltatásban
  (napi 100 000 kérés ingyen, nem áll le inaktivitás miatt). Személyes adatot nem tárolunk.
  A GitHub-os frissítés átveszi és befagyasztja az összesítést.
- **Rólunk oldal**: rövid megjegyzés: a tippeket névtelenül, csak darabszámként tároljuk, a saját tippeket a
  böngésző jegyzi meg. Az ÁSZF és adatvédelmi tájékoztató csak a regisztrációs változathoz kellene
  (akkor külön dokumentumként, saját szöveggel, korhatárral, adateladás és partnermarketing nélkül;
  minta: tippeldmeg.hu ÁSZF, de szöveget nem veszünk át).
- **Korlát**: másik eszközről/böngészőből újra lehet tippelni; csalásbiztos változat (becenév,
  bejelentkezés, ranglista) csak később, ha beindul.

## Modell-ellenőrzés (KÉSZ: v37, 2026-12-27)

- Beépítve, visszaméréssel igazolva (saját 2618 + külső 16 185 meccs): xG a tanulásban (30%), sorozatonkénti gólátlag
  és hazai előny, gyengébbről induló feljutók, enyhe élesítés; rövidebb emlékezet (365 nap) és kisebb átlag felé húzás (4).
- Mérés: saját adat 51,6% → 52,5%, külső adat 52,6% → 53,2% (9/9 szezonban jobb). Fogadóirodák: 54,4%.
- Kipróbálva, de nem segített (nem került be): fáradtsági levonás, a rendes játékidő külön kezelése (BL-hosszabbítás),
  az előző szezon külön leértékelése, bajnokságonkénti átlag felé húzás, gólszám-plafon (nagy különbségű meccsek).
- Döntetlen: nem kell külön kezelni (az esély pontos; X-tipp a fogadóirodáknál sincs).
- Következő ellenőrzés: február vége (éles számok). Az alábbi régi jegyzet a kiinduló állapot.

### Kiinduló állapot (2026. december)

- 2026-12-11 állapot: 65 éles meccs, 40% kimenetel-találat (a modell saját esélyei alapján várt: 51%),
  éles Brier 0,676 (egyenletes 1/3-os becslés: 0,667), visszamenőleg (2962 meccs) 50,2% / Brier 0,603.
  Sok döntetlen: 20/65 (31%, szokásos 24–26%); a modell sosem tippel X-et. PL élesben 2/10.
- 2026-12-16 állapot: 119 éles meccs, 43,7%, Brier 0,648; a fogadóirodák ugyanazokon a hetekben is csak ~47%-ot találtak.
- Teendő: éles vs. visszamenőleges eltérés oka (döntetlenek kezelése, forma súlya/half_life, kalibráció
  bajnokságonként), az xG beépítése (két szezon adata már megvan), a piactól való eltérés
  (`data/market_report.json`). Csak akkor változtatni, ha visszaméréssel egyértelmű a javulás.

## CS2 (ötlet, később)

- PandaScore ingyenes „Fixtures” csomag: menetrend + eredmények (1000 kérés/óra), részletes statisztika fizetős.
- Saját Elo-típusú modell Bo1/Bo3/Bo5-re, külön rovat. Akkor, ha a foci már stabilan hozza a látogatókat.

## Automatikus állapotellenőrzés (KÉSZ: v30, 2026-12-18)

- Részletek: ATADAS.md. Lehetséges bővítés később: Highlightly napi keret közelében figyelmeztetés,
  az oldal elérhetőségének külső mérése (pl. cron-job.org), Telegram-értesítés e-mail helyett.

## Dokumentáció (KÉSZ: v31, 2026-12-18)

- `DOKUMENTACIO.md`: teljes műszaki leírás és újraépítési útmutató. Nagyobb változásnál ezt is frissíteni kell.
- Javasolt szokás: havonta egyszer a repó letöltése mentésnek (Code → Download ZIP), főleg a `data/` mappa miatt.

## Keresőoptimalizálás (v32 kész: belső linkek, archív oldalak, sitemap-dátumok)

- Következő lépések („mehet” kell): főoldal cím/leírás NB I-gyel; csapatoldal-címek; lejátszott meccsek strukturált
  adata (helyszín, leírás, breadcrumb). Mérés: Search Console, 3–4 hét múlva összevetni a dec. 4–16-i számokkal.

## Apró javítások (függőben)

- Lábléc „© GoalScoreLab – minden jog fenntartva” + LICENSE fájl; privát repó + Cloudflare Pages kimérése
  (Actions-percek). („mehet” kell.)
- Tippjáték: a böngésző Vissza gombja után a főoldal a régi (tipp előtti) állapotot mutatja (bfcache). Javítás: tips.js
  „pageshow” eseményre olvassa újra a localStorage-t és kérje le újra a számokat (+ „storage” esemény más fülekhez).

## Saját cikkek (elkészült: v20)

- cikkek/ mappa, egy cikk egy .md fájl (minta: cikkek/minta.md); szerző: GoalScoreLab; magyar + opcionális angol rész (===EN===).
- Meccsbeszámolók: v19 (mind a 7 bajnokság).
- Első saját cikk (v33, 2026-12-19): Újpest–Ferencváros derbi-előzetes, magyar + angol. A cikk napján 10–21 óra között
  az „Új cikk” FB/IG poszt automatikusan kimegy. A „nem fogadási tanács” sor v34 óta ebben a posztban is ott van.
  A `leiras` első 90 karaktere kerül a képre: legyen rövid.
  Ötlet: kiemelt meccsekre (derbi, rangadó) rendszeres előzetes cikk.

## Hangos videó (v34 kész, 2026-12-19)

- Az „Új cikk” poszt Reels-videó, ha a cikkhez meccs tartozik (cím, esélyek, tabella, forma, góllövők/egymás elleni, zárókép),
  Azure Speech magyar hanggal, saját háttérzenével. Ingyenes keret: havi 500 ezer karakter, egy videó kb. 500.
- **Hangpróba** (a tulajdonos döntése, 2026-12-19): 1–2 hétig Noémi (`hu-HU-NoemiNeural`, az alapérték), utána ugyanannyi ideig
  Tamás (Variable `AZURE_SPEECH_VOICE` = `hu-HU-TamasNeural`), és a Reels-nézettség alapján döntünk. Tempó most +6% (`src/reels.py`).
- Első videó: Arsenal–Manchester United előzetes, 2026-12-20 10:17, FB + IG Reels, hiba nélkül. Második: Newcastle–Manchester City (2026-12-26).
- Apró javítási ötlet („mehet” kell): a videó tabellaképén mindig látszódjon az éllovas is (most csak a két csapat környéke).
- **Hiba (2026-12-27):** az első két videón nem volt beszéd, csak zene. A keverés próbahanggal jó volt, a videó hossza szerint
  jött hang az Azure-tól. v38: nyers PCM, mondatonkénti hangerőmérés (néma → képes poszt), normalizálás, mért értékek a state-ben.
  A következő videó után a `video_info.voice` értékeiből látszik, mi jött.
- Képek a videóba (tulajdonos kérése, „mehet” még nincs): szabad licencű Wikimedia Commons játékos-/stadionfotók szerzőmegjelöléssel.
- Az első éles videó után ellenőrizni: kiejtés (csapat- és játékosnevek → `data/kiejtes.json`), hossz (cél 30–35 mp),
  Facebook szerzői jogi ellenőrzés eredménye, Instagram-elérés a képes posztokhoz képest.
- Lehetséges bővítés („mehet” kell): videó a kiemelt meccsekhez cikk nélkül is (derbi, rangadó), heti mérleg-videó,
  meccs nélküli napokra tabella-videó; férfi/női hang váltogatása; NB I góllövők, ha lesz megbízható forrás
  (a meccsrészletekből számolt NB I góllövőlista most hiányos, ezért nincs a videóban).

## Egyéb ötletek (még nem kértük)
- cron-job.org külső időzítő a valódi 10 perces frissítéshez (külön végigvezetés).
- Közösségi fiókok (létrehozva 2026. december 7.): Facebook-oldal **facebook.com/goalscorelab** (név: Goalscorelab),
  Instagram **@goal.scorelab** (megjelenített név: GoalScoreLab, Vállalkozás típusú szakmai fiók, a Facebook-oldalhoz
  kötve, nyilvános e-mail: goalscorelab@gmail.com). Egy magyar nyelvű fiók platformonként.
  **Automatikus posztolás élesben (v21 kód, 2026-12-18 óta kimegy)**: reggel 9–12 „Mai meccsek”, 23 után „Ez történt ma”,
  meglepetés és új cikk, napi max. 4. Működése: DOKUMENTACIO.md 11. pont.
  Meccs nélküli napokra még nincs poszt (javaslat: holnapi előzetes, heti mérleg, tabella-pillanatkép).
- Matematikai döntések hírei (bajnoki cím, kiesés, nemzetközi helyek) a szezon második felében.

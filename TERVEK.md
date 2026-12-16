# GoalScoreLab – tervek és jegyzetek

Ez a fájl a repó gyökerében van, az oldalon nem jelenik meg.

## Highlightly előfizetés (később, ha az oldal beindul)

Döntés (2026. december 6.): egyelőre **nem fizetünk elő**, de előfizetés esetén ez a terv.

**Felállás előfizetéssel**
- **Highlightly = elsődleges forrás**: minden bajnokság menetrendje, eredménye, tabellája, és minden meccs
  részletes adata (gólok perccel és szerzővel, lapok, cserék, összeállítás, statisztika, videós összefoglaló).
- **football-data.org (ingyenes) = tartalék**: akkor használjuk, ha a Highlightly akadozik, illetve ellenőrzésre;
  góllövőlisták és keretek.
- A legkisebb fizetős csomag (PRO) várhatóan elég. Éves fizetésnél akár 40% kedvezmény.

**Mit hoz**
- Napi 100 helyett több ezer lekérés: minden meccsről azonnali beszámoló (nem 1–2 nap késéssel).
- Videós összefoglalók a top bajnokságokból is (ingyen csak kb. 25 kisebb bajnokságból).
- Több tartalom: „A forduló legjobbjai”, „A meccs számokban”, statisztikával alátámasztott
  „Miért nem talált a modell?”, játékosszintű sorozatok és rekordok.

**Átállás (egyszeri munka)**
- A két szolgáltató másképp azonosítja a csapatokat és a meccseket: párosítás kell, hogy a meglévő
  előrejelzések, a pontosság és a meccsoldalak címei megmaradjanak.
- A kódot úgy készítjük elő, hogy előfizetéskor egy beállítással át lehessen kapcsolni
  (napi keret + elsődleges forrás).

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

**Teendő**: az első letöltött NB I-meccsek (data/match_details/) alapján megnézni, mely mezők érhetők el
ingyen az NB I-ben (van-e xG), és erre építeni.

## Közösségi tippjáték (elkészült: v20, 2026. december 8. – élesítéshez Cloudflare Worker + TIPS_API_URL változó kell)

- **Hol**: főoldali meccskártyák („Te mit tippelsz? Hazai / Döntetlen / Vendég”, egy koppintás);
  meccsoldal „Tippeld meg!” doboz (pontos eredmény is); saját mérleg (gépen oldalsáv, mobilon Pontosság fül).
- **Szabályok**: meccsenként egy tipp böngészőnként (a főoldalon és a meccsoldalon ugyanaz a tipp);
  kezdésig módosítható (a régi kikerül az összesítésből); kezdés után lezárva.
- **Összesítés**: „Látogatók: 58% · 24% · 18% (312 tipp)” a modell mellett; kezdéskor befagyasztva;
  a Pontosság fülön a modell vs. a közösség; hírek (pl. „a látogatók 71%-a a Fradit tippelte…”).
- **Technika**: névtelen darabszámok egy ingyenes Cloudflare Worker + adatbázis szolgáltatásban
  (napi 100 000 kérés ingyen, nem áll le inaktivitás miatt). Személyes adatot nem tárolunk.
  A GitHub-os frissítés átveszi és befagyasztja az összesítést.
- **Felhasználói teendő**: ingyenes Cloudflare-fiók (végigvezetés), kulcs a GitHub Secrets-be.
- **Rólunk oldal**: rövid megjegyzés: a tippeket névtelenül, csak darabszámként tároljuk, a saját tippeket a
  böngésző jegyzi meg. Az ÁSZF és adatvédelmi tájékoztató csak a regisztrációs változathoz kellene
  (akkor külön dokumentumként, saját szöveggel, korhatárral, adateladás és partnermarketing nélkül;
  minta: tippeldmeg.hu ÁSZF, de szöveget nem veszünk át).
- **Korlát**: másik eszközről/böngészőből újra lehet tippelni; csalásbiztos változat (becenév,
  bejelentkezés, ranglista) csak később, ha beindul.

## Modell-ellenőrzés (2027. január közepe, kb. 150–200 éles meccsnél)

- 2026-12-11 állapot: 65 éles meccs, 40% kimenetel-találat (a modell saját esélyei alapján várt: 51%),
  éles Brier 0,676 (egyenletes 1/3-os becslés: 0,667), visszamenőleg (2962 meccs) 50,2% / Brier 0,603.
  Sok döntetlen: 20/65 (31%, szokásos 24–26%); a modell sosem tippel X-et. PL élesben 2/10.
- Teendő: éles vs. visszamenőleges eltérés oka (döntetlenek kezelése, forma súlya/half_life, kalibráció
  bajnokságonként); csak akkor változtatni, ha hosszú távon is egyértelmű a javulás.

## CS2 (ötlet, később)

- PandaScore ingyenes „Fixtures” csomag: menetrend + eredmények (1000 kérés/óra), részletes statisztika fizetős.
- Saját Elo-típusú modell Bo1/Bo3/Bo5-re, külön rovat. Akkor, ha a foci már stabilan hozza a látogatókat.

## Apró javítások (függőben)

- Tippjáték: a böngésző Vissza gombja után a főoldal a régi (tipp előtti) állapotot mutatja (bfcache). Javítás: tips.js
  „pageshow” eseményre olvassa újra a localStorage-t és kérje le újra a számokat (+ „storage” esemény más fülekhez).

## Saját cikkek (elkészült: v20)

- cikkek/ mappa, egy cikk egy .md fájl (minta: cikkek/minta.md); szerző: GoalScoreLab; magyar + opcionális angol rész (===EN===).
- Meccsbeszámolók: v19 (mind a 7 bajnokság, Highlightly napi kereten belül).

## Egyéb ötletek (még nem kértük)
- cron-job.org külső időzítő a valódi 10 perces frissítéshez (külön végigvezetés).
- Közösségi fiókok (létrehozva 2026. december 7.): Facebook-oldal **facebook.com/goalscorelab** (név: Goalscorelab),
  Instagram **@goal.scorelab** (megjelenített név: GoalScoreLab, Vállalkozás típusú szakmai fiók, a Facebook-oldalhoz
  kötve, nyilvános e-mail: goalscorelab@gmail.com). Egy magyar nyelvű fiók platformonként.
  Következő lépés (a tippjáték után): automatikus posztolás a Meta Graph API-val (Meta fejlesztői alkalmazás,
  oldal-hozzáférési kulcs a GitHub Secretsbe), négyzetes JPG posztképek, napi 1–3 poszt (reggeli előzetes,
  esti összefoglaló / kiemelt eredmény, heti összefoglaló). Addig kézi posztolás.
- Matematikai döntések hírei (bajnoki cím, kiesés, nemzetközi helyek) a szezon második felében.

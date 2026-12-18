# GoalScoreLab – automatikus focieredmények és statisztikai előrejelzések

Élő oldal: https://goalscorelab.com (angolul: https://goalscorelab.com/en/)

Az oldal 10 percenként magától frissül. Hét sorozatot követ: NB I, Premier League, Bajnokok Ligája, La Liga, Serie A, Bundesliga és Ligue 1. Minden meccsre statisztikai előrejelzést készít, kiszámolja a szezonvégi esélyeket, és nyilvánosan méri a saját pontosságát. Magyar és angol nyelven is elérhető. Minden csapatnak és minden meccsnek saját oldala van, automatikusan generált elemző szöveggel. Automatikusan posztol a Facebook-oldalra és az Instagramra, és ha beállítod, egy Telegram-csatornára is.

**A teljes műszaki leírás és az újraépítési útmutató: [DOKUMENTACIO.md](DOKUMENTACIO.md).**

---

## Hogyan működik

```
 10 percenként (GitHub Actions)
   1. Lekéri az eredményeket            ← football-data.org, Highlightly (NB I, meccsrészletek, videók)
   2. Újratanítja a modellt
   3. Előrejelzést készít (kezdéskor befagy)
   4. Kiértékeli a lejátszott meccseket
   5. 4000-szer lejátssza a szezon hátralévő részét
   6. Elkészíti az oldalakat magyarul és angolul (főoldal, csapatoldalak, módszertan, sitemap)
   7. Naponta egyszer posztol Telegramra (ha be van állítva)
   8. Közzéteszi az oldalt                → GitHub Pages → goalscorelab.com
   9. Kiteszi az esedékes posztokat       → Facebook, Instagram
```

**Mappák:**
- `src/`: a program
- `templates/`: a főoldal sablonja
- `static/`: logó, ikonok, megosztási kép (minden futáskor bemásolódik az oldalba)
- `data/`: adatok és előrejelzés-előzmények (automatikusan frissül)
- `docs/`: a kész weboldal (automatikusan készül, kézzel ne szerkeszd)

---

## Beállítások (`src/config.py`)

| Beállítás | Mire jó |
|---|---|
| `COMPETITIONS` | Követett sorozatok. Ingyenes csomagban még elérhető: DED, PPL, ELC, BSA |
| `GOATCOUNTER_CODE` | Látogatottságmérés süti nélkül (lásd lent) |
| `NAME_FIXES` | Csapatnevek javítása (pl. „Brighton Hove” helyett „Brighton”) |
| `SQUADS_PER_RUN` | Futásonként hány csapat keretét frissítse |
| `TELEGRAM_LANG`, `TELEGRAM_POST_HOUR` | A Telegram-poszt nyelve és időpontja |
| `HALF_LIFE_DAYS`, `PRIOR_MATCHES` | Modellhangolás |

Egy fájlt úgy módosíthatsz, hogy megnyitod a GitHubon, és a ceruza ikonra kattintasz. A módosítás a következő automatikus frissítéskor jelenik meg az oldalon, de az Actions fülön kézzel is elindíthatod.

---

## NB I (Highlightly API)

Az NB I adatai a Highlightly Pro előfizetéséből jönnek (napi 7500 lekérés, a program belső kerete 7000). Ugyanez a kulcs adja mind a hét sorozat meccsrészleteit, a videókat és az xG-adatokat. A kulcsot `HIGHLIGHTLY_API_KEY` néven kell a GitHub titkos beállításai közé tenni, és az update.yml `env:` részében is szerepelnie kell. A program takarékosan bánik a kerettel: a teljes frissítés legfeljebb 3 óránként fut, meccs idején kb. 20 percenként. Ha a kulcs hiányzik, vagy az adat nem érhető el, az oldal NB I nélkül fut tovább. Az állapotot és az esetleges hibát a `data/hl_state.json` mutatja.

## 1. Google Search Console (hogy a Google megtalálja az oldalt)

1. Nyisd meg a https://search.google.com/search-console oldalt, és jelentkezz be a Google-fiókoddal.
2. Válaszd a **Domain** típust, és írd be: `goalscorelab.com`
3. A Google ad egy **TXT rekordot** (`google-site-verification=...` kezdetű szöveget).
4. A Porkbunon a DNS oldalon adj hozzá egy új rekordot. Type: **TXT**, Host: üres, Answer: a Google-től kapott szöveg.
5. Vissza a Search Console-ba, és kattints a **Verify** gombra. Ha még nem sikerül, várj fél órát, és próbáld újra.
6. Bal oldalt a **Sitemaps** menüpontban add meg: `sitemap.xml`, majd **Submit**.

A Google ezután pár nap–néhány hét alatt indexeli az oldalakat. A Search Console-ban látni fogod, milyen keresésekre jelenik meg az oldal.

## 2. Látogatottságmérés süti nélkül (GoatCounter, ingyenes)

1. Regisztrálj a https://www.goatcounter.com/signup oldalon. Code: például `goalscorelab`.
2. A `src/config.py` fájlban írd be: `GOATCOUNTER_CODE = "goalscorelab"`
3. A statisztikák a `https://goalscorelab.goatcounter.com` címen lesznek.

Nem használ sütit és nem gyűjt személyes adatot, ezért süti-felugró sem kell hozzá. Nem kereskedelmi oldalakra ingyenes.

## 3. Telegram-csatorna (napi automatikus poszt)

1. A Telegramban keresd meg a **@BotFather** fiókot, küldd el neki: `/newbot`, és kövesd a lépéseket. A végén kapsz egy **tokent** (pl. `123456:ABC...`).
2. Hozz létre egy nyilvános csatornát (pl. `@goalscorelab`), és add hozzá a botot **adminisztrátorként**.
3. A GitHubon: **Settings → Secrets and variables → Actions → New repository secret**:
   - `TELEGRAM_BOT_TOKEN` = a BotFathertől kapott token
   - `TELEGRAM_CHAT_ID` = a csatorna neve kukaccal, pl. `@goalscorelab`

A bot ezután minden reggel 8 óra után egyszer posztol: a tegnapi eredményeket (✅/❌ a modell találataival) és a mai meccsek előrejelzéseit.

---

## Pontosság és hangolás

A modell paramétereit negyedévente magától újrahangolja a program (`src/tuning.py`). Minden hétre újratanítja a modellt csak az addig lejátszott meccseken (visszamérés), a beállításokat a meccsek 75%-án keresi meg, és csak akkor veszi át az újat, ha a maradék 25%-on is jobb, mint a régi. Így a modell nem lehet rosszabb. Az eredmény a `data/tuning.json` fájlba kerül.

A modell figyelembe veszi a csapatonkénti hazai előnyt és a fáradtságot (3 napon belüli meccs) is, ha a visszamérés szerint ezek javítanak.

## A modell röviden

Részletes, közérthető leírás: https://goalscorelab.com/hogyan-szamolunk/

- Minden csapatnak van egy támadóereje és egy védekezési gyengesége (Poisson-modell, Dixon–Coles-korrekcióval).
- A friss meccsek többet számítanak, a hazai pálya előnyét a modell méri, a kevés adatú csapatokat az átlag felé húzza.
- A BL-meccsek összekötik a bajnokságokat, így a modell a ligák erősségét is össze tudja mérni.
- Reális elvárás: 50–55% eltalált kimenetel és kb. 10% pontos végeredmény.

---

## Jogi tudnivalók

- A football-data.org feltételei előírják ezt a forrásmegjelölést: „Football data provided by the Football-Data.org API”. Minden oldalon szerepel, ne töröld ki.
- A csapatcímerek jogvédettek, ezért az oldal nem jeleníti meg őket.
- Az API-kulcs és a Telegram-token kizárólag a GitHub titkos beállításai (Secrets) között legyen, soha ne a kódban.
- Az oldal statisztikai előrejelzést ad, nem fogadási tippet. Ne ígérj nyerést, és ne tegyél ki fogadóirodai linket.
- A GitHub Pages nem kereskedelmi oldalakra való. Reklámokhoz vagy előfizetéshez más tárhely és vállalkozás kell.

---

## Gyakori problémák

| Probléma | Megoldás |
|---|---|
| Piros X az Actions fülön | Nyisd meg a futást, és nézd meg a hibaüzenetet. Leggyakrabban hiányzó vagy rossz API-kulcs az oka. |
| Az élő eredmény néhány perc késéssel jön | Ez normális: az ingyenes API és a GitHub ütemezője is késhet néhány percet. |
| A frissítés leállt | A GitHub 60 nap tevékenység nélkül leállítja az ütemezést, például nyári szünetben. Az Actions fülön kapcsold vissza. |
| Nem jön a Telegram-poszt | Ellenőrizd, hogy a bot adminisztrátor-e a csatornán, és hogy jó-e a két secret. A hibát az Actions futás naplójában látod. |

## Kipróbálás saját gépen (nem kötelező)

```bash
python tools/make_demo_data.py          # kitalált demóadat
python src/run.py --offline --demo
cd docs && python -m http.server 8000   # böngészőben: http://localhost:8000
```

# Gólvonal – automatikus focieredmények és statisztikai előrejelzések

Ez a weboldal magától figyeli a Premier League és a Bajnokok Ligája meccseit, elmenti az eredményeket, minden meccsre statisztikai előrejelzést készít, megbecsüli a bajnokság végeredményét (bajnoki cím, top 4, kiesés esélyei), és méri a saját pontosságát.

**Ami kell hozzá:** egy ingyenes GitHub-fiók és egy ingyenes football-data.org API-kulcs. Szerver, adatbázis vagy programozói tudás nem szükséges.
**Havi költség:** 0 Ft (ingyenes csomagokkal).

---

## Hogyan működik

```
 10 percenként (GitHub Actions)
        │
        ▼
 1. Lekéri az eredményeket és a menetrendet  ← football-data.org
 2. Újratanítja a modellt a lejátszott meccseken
 3. Előrejelzést készít a következő meccsekre (kezdéskor befagy)
 4. Kiértékeli a lejátszott meccsek előrejelzéseit
 5. 5000-szer lejátssza a szezon hátralévő részét → szezonvégi esélyek
 6. Elmenti az adatokat, és frissíti a weboldalt  → GitHub Pages
```

Az adatok és az előrejelzés-előzmények a `data/` mappában, git-előzményként tárolódnak, így semmi nem vész el.

---

## Telepítés lépésről lépésre (kb. 15 perc)

### 1. API-kulcs igénylése
1. Nyisd meg a https://www.football-data.org/client/register oldalt.
2. Regisztrálj a „Free” csomaggal.
3. A kapott e-mailben lesz az **API-kulcs** (egy hosszú betű-szám sor). Tedd félre.

### 2. GitHub-fiók és tároló (repository)
1. Regisztrálj a https://github.com oldalon, ha még nincs fiókod.
2. Jobb felül: **+ → New repository**.
3. Név: például `golvonal`. Láthatóság: **Public**. (A nyilvános tárolóban korlátlan az ingyenes futtatás, privátban a 10 percenkénti frissítés kifogyna a havi keretből. Az API-kulcs ettől még titkos marad, lásd a 3. lépést.)
4. **Create repository**.
5. Az üres tároló oldalán kattints az **„uploading an existing file”** linkre, és húzd be a kicsomagolt mappa **teljes tartalmát**. Fontos, hogy a `.github` mappa is felkerüljön. Ha a böngésző nem engedi, lásd a lenti „Gyakori problémák” részt.
6. **Commit changes**.

### 3. API-kulcs megadása (titkosan)
1. A tárolóban: **Settings → Secrets and variables → Actions → New repository secret**.
2. Name: `FOOTBALL_DATA_API_KEY`
3. Secret: illeszd be az 1. lépésben kapott kulcsot → **Add secret**.

### 4. Weboldal bekapcsolása
1. **Settings → Pages**.
2. Source: **GitHub Actions**.

### 5. Első futtatás
1. Nyisd meg az **Actions** fület. Ha a GitHub kéri, kattints az „I understand my workflows, go ahead and enable them” gombra.
2. Bal oldalt: **Eredmények és előrejelzések frissítése → Run workflow**.
3. 1–2 perc múlva zöld pipa jelenik meg. A weboldal címe: `https://<felhasználónév>.github.io/golvonal/`

Innentől a rendszer 10 percenként magától frissül. Az első futás visszamenőleg is készít előrejelzést a már lejátszott meccsekre (mindig csak az adott meccs előtti adatokból), így a „Pontosság” fülön azonnal látszik, mennyire jó a modell.

---

## Testreszabás

Minden beállítás a `src/config.py` fájlban van.

**Új liga hozzáadása:** a `COMPETITIONS` listába írd be például ezt:
```python
COMPETITIONS = {
    "PL": "Premier League",
    "CL": "Bajnokok Ligája",
    "PD": "La Liga",
    "SA": "Serie A",
    "BL1": "Bundesliga",
}
```
Ligánként kb. 7 másodperccel nő a futásidő, mert az ingyenes csomag percenként legfeljebb 10 kérést enged.

**Modellbeállítások:** a `HALF_LIFE_DAYS` szabja meg, milyen gyorsan „felejt” a modell, a `PRIOR_MATCHES` pedig azt, mennyire óvatos a kevés adatú csapatokkal.

---

## A modell röviden

- Minden csapatnak van egy **támadóereje** és egy **védekezési gyengesége**, ezeket a modell a korábbi gólokból számolja (Poisson-modell, Dixon–Coles-korrekcióval).
- A friss meccsek többet számítanak, mint a régiek.
- A hazai pálya előnyét is a modell méri.
- Ebből kijön minden lehetséges végeredmény valószínűsége. A weboldal a hazai, döntetlen és vendég esélyt, a legvalószínűbb pontos eredményt és egy megbízhatósági jelzést mutat.
- A BL-ben a nem angol csapatokról kevesebb adat van (csak BL-meccsek), ezért ott az előrejelzések óvatosabbak. Ezen a többi top liga hozzáadása sokat javít.

**Szezon-előrejelzés:** a hátralévő meccseket a modell 5000-szer szimulálja. Egy csapat bajnoki esélye azt mutatja, a szimulációk hány százalékában végzett az élen. A zónákat (bajnok, top 4, kiesés) a `ZONES` beállítás adja meg a `src/config.py` fájlban.

**Reális elvárás:** 50–55% eltalált kimenetel és kb. 10% pontos végeredmény. Az előrejelzések statisztikai becslések, nem fogadási ajánlások.

---

## Kipróbálás saját gépen (nem kötelező)

```bash
# demó, API-kulcs nélkül (kitalált eredményekkel)
python tools/make_demo_data.py
python src/run.py --offline --backfill --demo
cd docs && python -m http.server 8000      # majd böngészőben: http://localhost:8000

# élesben
export FOOTBALL_DATA_API_KEY=a_te_kulcsod
python src/run.py --backfill
```
A demó után töröld a `data/` mappa tartalmát, mielőtt élesben futtatod.

---

## Jogi tudnivalók (röviden)

- A football-data.org feltételei előírják ezt a forrásmegjelölést: „Football data provided by the Football-Data.org API”. A weboldal alján ez benne van, ne töröld ki.
- A csapatcímerek és logók jogvédettek, ezért az oldal szándékosan nem jeleníti meg őket, csak a csapatnevek kezdőbetűit.
- Az API-kulcsot tilos nyilvános kódban tárolni, ezért van a GitHub titkos beállításai (Secrets) között.
- A GitHub Pages nem kereskedelmi oldalakra való. Ha pénzt akarsz keresni az oldallal (hirdetés, előfizetés), költöztesd fizetős tárhelyre, és nézd meg, kell-e fizetős API-csomag.
- Az oldal statisztikai előrejelzést ad, nem fogadási tippet. Ezt a megfogalmazást érdemes megtartani: ne ígérj nyerést, és ne tegyél ki fogadóirodai linket.

## Gyakori problémák

| Probléma | Megoldás |
|---|---|
| A `.github` mappa nem töltődött fel | A GitHubon kattints az **Add file → Create new file** gombra, a fájlnév legyen `.github/workflows/update.yml`, és másold bele a fájl tartalmát. |
| Piros X az Actions fülön | Nyisd meg a futást, és nézd meg a hibaüzenetet. Leggyakrabban rossz vagy hiányzó API-kulcs az oka (3. lépés). |
| Az oldal 404-et ad | Ellenőrizd a Settings → Pages beállítást (4. lépés), és futtasd újra kézzel (5. lépés). |
| Az élő eredmény néhány perc késéssel jön | Ez normális: az ingyenes API és a GitHub ütemezője is késhet néhány percet. Valós idejű frissítéshez fizetős API és saját szerver kell. |
| A frissítés leállt | A GitHub 60 nap tevékenység nélkül leállítja az ütemezést, például nyári szünetben. Ilyenkor az Actions fülön kapcsold vissza. |

Ha egy futás hibára fut, a GitHub e-mailt küld róla.

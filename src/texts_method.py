"""A „Hogyan számolunk?” oldal szövege magyarul és angolul.

A szöveg a modell aktuális beállításaiból készül (data/tuning.json), így mindig azt írja le,
ami a háttérben valóban történik.
"""
from config import SEASON_SIMULATIONS


def _span_hu(days):
    if days < 75:
        return f"kb. {round(days / 7)} hét"
    if days < 330:
        return f"kb. {round(days / 30.4)} hónap"
    y = days / 365
    return "kb. egy év" if y < 1.25 else "kb. másfél év" if y < 1.75 else "kb. két év" if y < 2.25 else f"kb. {round(y)} év"


def _span_en(days):
    if days < 75:
        return f"about {round(days / 7)} weeks"
    if days < 330:
        return f"about {round(days / 30.4)} months"
    y = days / 365
    return "about a year" if y < 1.25 else "about a year and a half" if y < 1.75 else "about two years" if y < 2.25 else f"about {round(y)} years"


def method(lang, params):
    hl = params.get("half_life", 180)
    team_home = (params.get("team_home_k") or 0) > 0
    rest = (params.get("rest_pen") or 0) > 0
    xg = (params.get("xg_w") or 0) > 0
    league = (params.get("league_k") or 0) > 0
    newc = (params.get("new_shift") or 0) > 0
    sims = f"{SEASON_SIMULATIONS:,}".replace(",", " " if lang == "hu" else ",")
    if lang == "hu":
        home_li = ("<li><b>A hazai pálya előnyét</b> a modell méri, nem mi írjuk be kézzel, és csapatonként is figyelembe veszi: "
                   "akinek otthon tartósan jobban megy, annak nagyobb hazai előnyt számol.</li>" if team_home else
                   "<li><b>A hazai pálya előnyét</b> a modell méri, nem mi írjuk be kézzel.</li>")
        rest_li = ("<li><b>Fáradtság:</b> ha egy csapat 3 napon belül másodszor lép pályára, a modell kicsit rontja az esélyeit.</li>"
                   if rest else "")
        xg_li = ("<li><b>Nem csak a gólok számítanak:</b> a modell a helyzetek minőségét (xG, várható gól) is figyelembe veszi, "
                 "mert az jobban mutatja a csapat valódi erejét, mint egy-egy szerencsés vagy peches eredmény. "
                 "Az NB I-hez nincs xG-adat, ott a lövésekből becsüljük.</li>" if xg else "")
        league_li = ("<li><b>Minden bajnokság más:</b> a gólátlagot és a hazai pálya előnyét a modell sorozatonként külön is méri.</li>"
                     if league else "")
        few_li = ("<li><b>Kevés adatnál óvatosság:</b> egy ritkán szereplő csapatot a modell az átlag felé húz, amíg nincs róla elég adat. "
                  "A frissen feljutott csapatok az átlagnál kicsit gyengébbről indulnak, mert az első szezonjukban többnyire így teljesítenek.</li>"
                  if newc else
                  "<li><b>Kevés adatnál óvatosság:</b> egy feljutott vagy ritkán szereplő csapatot a modell az átlag felé húz, amíg nincs róla elég adat.</li>")
        blind_li = ("<li>Nem ismeri a kezdőcsapatokat és a játékosok egyéni formáját.</li>" if xg else
                    "<li>Nem lát xG-t, lövésszámot vagy játékosadatot, csak a végeredményeket és a meccsek időpontját.</li>")
        return ("Hogyan számolunk?",
                "A GoalScoreLab statisztikai modelljének közérthető leírása: Poisson-modell, szezon-szimuláció, önellenőrzés és nyilvános pontosságmérés.",
                f"""
<h1>Hogyan számolunk?</h1>
<p class="sub">Röviden: a csapatok eddigi {"góljaiból és helyzeteiből" if xg else "góljaiból"} becsüljük meg, mennyi gól várható a következő meccseken, és ebből számolunk esélyeket.</p>
<div class="prose">
<h2>1. Támadóerő és védekezés</h2>
<p>Minden csapatnak két száma van: egy <b>támadóerő</b> (mennyivel lő több gólt az átlagnál) és egy <b>védekezési gyengeség</b> (mennyivel kap többet az átlagnál). Az 1,00 jelenti az átlagos csapatot. Ezeket a számokat a modell az aktuális és az előző szezon összes követett meccséből tanulja meg.</p>
<ul>
<li><b>A friss meccsek többet számítanak.</b> Egy meccs súlya {_span_hu(hl)} alatt csökken a felére, így a modell követi a forma változását, de egy-két rossz eredmény miatt nem dobja el a csapatról addig tudottakat.</li>
{xg_li}
{home_li}
{league_li}
{rest_li}
{few_li}
<li><b>Bajnokságok között is tanul:</b> a Bajnokok Ligájában különböző országok csapatai találkoznak, így a modell a nagy bajnokságok erősségét össze tudja mérni. Az NB I-re ez nem érvényes, mert a követett BL-meccsek között nincs magyar csapat, ezért az NB I csapatait csak egymáshoz méri.</li>
</ul>
<h2>2. Egy meccs előrejelzése</h2>
<p>A két csapat számaiból kijön, hány gól várható mindkét oldalon (pl. 1,6 és 1,1). Ebből a <b>Poisson-eloszlás</b> segítségével kiszámoljuk minden lehetséges végeredmény valószínűségét (0–0, 1–0, 2–1…). Az alacsony gólszámú eredményeket egy ismert korrekcióval (Dixon–Coles) pontosítjuk, mert a valóságban a 0–0 és az 1–1 kicsit gyakoribb, mint amit az egyszerű modell mondana.</p>
<p>Az oldalon látható <b>hazai / döntetlen / vendég</b> esély ezeknek az összege. Az <b>előrejelzett eredmény</b> a legvalószínűbb kimenetelen (hazai, döntetlen vagy vendég) belül a legvalószínűbb pontos végeredmény, ezért eltérhet a „legvalószínűbb végeredmények” lista első helyétől.</p>
<p>A <b>megbízhatóság</b> azt mutatja, mennyi adat van a két csapatról: magas, ha mindkettőnek legalább 15 követett meccse van, közepes 6–14 meccsnél, alacsony ennél kevesebbnél. Nem azt jelenti, hogy az előrejelzés biztosan bejön.</p>
<h2>3. Szezonvégi esélyek</h2>
<p>A bajnokság hátralévő összes meccsét a modell {sims}-szer lejátssza a gépen. Ha egy csapat a lejátszások 74%-ában végzett az élen, akkor 74% a bajnoki esélye. Ugyanígy számoljuk a nemzetközi helyeket és a kiesést is. Ha egy bajnokságban még nincs kiírva minden forduló (pl. az NB I harmadik körében), a hiányzó meccseket a modell semleges pályán számolja, amíg ki nem írják őket.</p>
<h2>4. Önellenőrzés</h2>
<p>A modell negyedévente visszaméri magát: az elmúlt meccseket hétről hétre újra „lejátssza” úgy, mintha nem tudná az eredményüket, és kipróbál más beállításokat (pl. milyen gyorsan felejtsen, mekkora legyen a hazai előny). Új beállítást csak akkor vesz át, ha az egy félretett, a hangoláshoz nem használt időszakon is bizonyítottan jobb előrejelzést ad.</p>
<h2>5. Nyilvános pontosság</h2>
<p>Minden előrejelzés <b>a meccs kezdésekor befagy</b>, utólag nem módosítható. A „Pontosság” fülön mindenki láthatja, hány százalékban talált a modell. Az „Élesben” rész csak a kezdés előtt rögzített előrejelzéseket tartalmazza. Az „Összes kiértékelt” részben a korábbi meccsekre utólag, de mindig csak az adott meccs előtti adatokból számolt előrejelzések is szerepelnek.</p>
<p>Viszonyításképp: aki mindig a hazai csapatot jósolja, kb. 45%-ot ér el, a jó statisztikai modellek 50–55% körül teljesítenek. A pontos végeredmény 10% körüli aránya is jónak számít. A <b>Brier-pontszám</b> azt méri, mennyire voltak jók a megadott esélyek (nem csak a „győztes”). 0 lenne a tökéletes, a teljesen véletlenszerű becslés kb. 0,67.</p>
<h2>6. Amit a modell nem tud</h2>
<ul>
<li>Nem ismeri a sérüléseket, eltiltásokat, edzőváltást vagy a csapatok motivációját.</li>
{blind_li}
<li>A foci nagyon véletlenszerű sport: egy 70%-os esély 10-ből 3 alkalommal nem jön be.</li>
</ul>
<h2>7. Szövegek és hírek</h2>
<p>A meccselemzéseket, a kiemelt meccsek cikkeit és az Aktualitások rovat híreit a GoalScoreLab programja írja automatikusan, kizárólag a saját adatainkból (eredmények, tabellák, előrejelzések). Kitalált tényt nem tartalmaznak.</p>
<h2>Adatok</h2>
<p>Az eredmények és tabellák forrása a football-data.org, az NB I adatai a Highlightlytól származnak. Az oldal a nap folyamán automatikusan frissül, általában 30–60 percenként, ezért egy élő meccs állása késhet. Az előrejelzések statisztikai becslések, nem fogadási ajánlások.</p>
</div>""")
    home_li = ("<li><b>Home advantage</b> is measured by the model rather than set by hand, and it is team-specific: "
               "sides that consistently do better at home get a bigger home edge.</li>" if team_home else
               "<li><b>Home advantage</b> is measured by the model, not set by hand.</li>")
    rest_li = ("<li><b>Fatigue:</b> when a team plays twice within 3 days, the model trims its chances slightly.</li>" if rest else "")
    xg_li = ("<li><b>More than goals:</b> the model also uses chance quality (xG, expected goals), which shows a team's real strength "
             "better than a lucky or unlucky scoreline. There is no xG data for Hungary's NB I, so there we estimate it from shots.</li>" if xg else "")
    league_li = ("<li><b>Every league is different:</b> scoring rates and home advantage are also measured separately for each competition.</li>"
                 if league else "")
    few_li = ("<li><b>Caution with little data:</b> rarely seen teams are pulled towards average until there is enough evidence. "
              "Newly promoted teams start slightly below average, because that is how they usually perform in their first season.</li>"
              if newc else
              "<li><b>Caution with little data:</b> promoted or rarely seen teams are pulled towards average until there is enough evidence.</li>")
    blind_li = ("<li>Line-ups and individual player form.</li>" if xg else
                "<li>xG, shots or player data – only final scores and match dates.</li>")
    return ("How it works",
            "A plain-language explanation of the GoalScoreLab model: Poisson forecasts, season simulation, self-checking and public accuracy tracking.",
            f"""
<h1>How it works</h1>
<p class="sub">In short: we estimate how many goals each team is likely to score from their past {"results and chances" if xg else "results"}, and turn that into probabilities.</p>
<div class="prose">
<h2>1. Attack and defence ratings</h2>
<p>Every team has two numbers: an <b>attack strength</b> (how much more than average it scores) and a <b>defensive weakness</b> (how much more than average it concedes). 1.00 is an average team. The model learns these from every tracked match of the current and the previous season.</p>
<ul>
<li><b>Recent matches count more.</b> A match loses half its weight over {_span_en(hl)}, so the model follows changes in form without throwing away what it knows after one or two bad results.</li>
{xg_li}
{home_li}
{league_li}
{rest_li}
{few_li}
<li><b>Learning across leagues:</b> Champions League matches connect teams from different countries, so the model can compare the strength of the big leagues. This does not apply to Hungary's NB I: no Hungarian team appears in the tracked Champions League matches, so NB I teams are only rated against each other.</li>
</ul>
<h2>2. Forecasting a match</h2>
<p>The two teams' ratings give the expected goals for each side (e.g. 1.6 and 1.1). Using the <b>Poisson distribution</b> we compute the probability of every possible score (0–0, 1–0, 2–1…). Low scores get a standard correction (Dixon–Coles), because 0–0 and 1–1 happen slightly more often than the simple model predicts.</p>
<p>The <b>home / draw / away</b> chances shown on the site are sums of these. The <b>forecast score</b> is the most likely exact score within the most likely outcome (home, draw or away), so it can differ from the top of the “most likely scores” list.</p>
<p><b>Reliability</b> shows how much data we have on both teams: high if both have at least 15 tracked matches, medium for 6–14, low below that. It does not mean the forecast is sure to come true.</p>
<h2>3. Season-end chances</h2>
<p>The model plays out every remaining league match {sims} times. If a team finishes first in 74% of the simulations, its title chance is 74%. European places and relegation are calculated the same way. When a league has not yet published all its fixtures (for example the third round of Hungary's NB I), the missing matches are treated as played on neutral ground until they are scheduled.</p>
<h2>4. Self-checking</h2>
<p>Every quarter the model tests itself: it replays past matches week by week as if it did not know the results, and tries other settings (for example how quickly to forget, or how big home advantage should be). It only adopts a new setting if it also forecasts better on a held-out period that was not used for tuning.</p>
<h2>5. Public accuracy</h2>
<p>Every forecast is <b>frozen at kick-off</b> and can't be changed afterwards. Anyone can see the hit rate on the “Accuracy” tab. The “Live” section only contains forecasts recorded before kick-off; “All evaluated” also includes forecasts calculated afterwards for earlier matches, always using only data from before each match.</p>
<p>For reference: always picking the home team gets about 45%; good statistical models reach 50–55%. Getting around 10% of exact scores right is also considered good. The <b>Brier score</b> measures how good the probabilities were, not just the pick. 0 would be perfect; random guessing scores about 0.67.</p>
<h2>6. What the model doesn't know</h2>
<ul>
<li>Injuries, suspensions, managerial changes or motivation.</li>
{blind_li}
<li>Football is highly random: a 70% chance fails 3 times out of 10.</li>
</ul>
<h2>7. Texts and news</h2>
<p>Match previews, featured match articles and the News section are written automatically by GoalScoreLab, using only our own data (results, tables and forecasts). They contain no invented facts.</p>
<h2>Data</h2>
<p>Results and tables come from football-data.org; Hungary's NB I data comes from Highlightly. The site updates automatically throughout the day, usually every 30–60 minutes, so live scores can lag behind. Forecasts are statistical estimates, not betting advice.</p>
</div>""")

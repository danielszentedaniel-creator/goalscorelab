"""A „Hogyan számolunk?” oldal szövege magyarul és angolul."""

METHOD = {
    "hu": ("Hogyan számolunk?", "A GoalScoreLab statisztikai modelljének közérthető leírása: Poisson-modell, szezon-szimuláció és nyilvános pontosságmérés.", """
<h1>Hogyan számolunk?</h1>
<p class="sub">Röviden: a csapatok eddigi góljaiból becsüljük meg, mennyi gól várható a következő meccseken, és ebből számolunk esélyeket.</p>
<div class="prose">
<h2>1. Támadóerő és védekezés</h2>
<p>Minden csapatnak két száma van: egy <b>támadóerő</b> (mennyivel lő több gólt az átlagnál) és egy <b>védekezési gyengeség</b> (mennyivel kap többet az átlagnál). Az 1,00 jelenti az átlagos csapatot. Ezeket a számokat a modell az elmúlt két szezon összes követett meccséből tanulja meg.</p>
<ul>
<li><b>A friss meccsek többet számítanak.</b> Egy fél évvel korábbi meccs már csak fele akkora súllyal szól bele, így a modell követi a forma változását.</li>
<li><b>A hazai pálya előnyét</b> is a modell méri, nem mi írjuk be kézzel.</li>
<li><b>Kevés adatnál óvatosság:</b> egy feljutott vagy ritkán szereplő csapatot a modell az átlag felé húz, amíg nincs róla elég adat.</li>
<li><b>Bajnokságok között is tanul:</b> mivel a Bajnokok Ligájában különböző országok csapatai találkoznak, a modell a bajnokságok erősségét is össze tudja mérni.</li>
</ul>
<h2>2. Egy meccs előrejelzése</h2>
<p>A két csapat számaiból kijön, hány gól várható mindkét oldalon (pl. 1,6 és 1,1). Ebből a <b>Poisson-eloszlás</b> segítségével kiszámoljuk minden lehetséges végeredmény valószínűségét (0–0, 1–0, 2–1…). Az alacsony gólszámú eredményeket egy ismert korrekcióval (Dixon–Coles) pontosítjuk, mert a valóságban a 0–0 és az 1–1 kicsit gyakoribb, mint amit az egyszerű modell mondana.</p>
<p>Az oldalon látható <b>hazai / döntetlen / vendég</b> esély ezeknek az összege, a „várható eredmény” pedig a legvalószínűbb pontos végeredmény.</p>
<h2>3. Szezonvégi esélyek</h2>
<p>A bajnokság hátralévő összes meccsét a modell több ezerszer lejátssza a gépen. Ha egy csapat a lejátszások 74%-ában végzett az élen, akkor 74% a bajnoki esélye. Ugyanígy számoljuk a nemzetközi helyeket és a kiesést is.</p>
<h2>4. Nyilvános pontosság</h2>
<p>Minden előrejelzés <b>a meccs kezdésekor befagy</b>, utólag nem módosítható. A „Pontosság” fülön mindenki láthatja, hány százalékban talált a modell. Viszonyításképp: aki mindig a hazai csapatot jósolja, kb. 45%-ot ér el, a jó statisztikai modellek 50–55% körül teljesítenek. A pontos végeredmény 10% körüli aránya is jónak számít.</p>
<p>A <b>Brier-pontszám</b> azt méri, mennyire voltak jók a megadott esélyek (nem csak a „győztes”). 0 lenne a tökéletes, a teljesen véletlenszerű becslés kb. 0,67.</p>
<h2>5. Amit a modell nem tud</h2>
<ul>
<li>Nem ismeri a sérüléseket, eltiltásokat, edzőváltást vagy a csapatok motivációját.</li>
<li>Nem lát xG-t, lövésszámot vagy játékosadatot, csak a végeredményeket.</li>
<li>A foci nagyon véletlenszerű sport: egy 70%-os esély 10-ből 3 alkalommal nem jön be.</li>
</ul>
<h2>Adatok</h2>
<p>Az eredmények a football-data.org-tól származnak, az oldal 10 percenként automatikusan frissül. Az előrejelzések statisztikai becslések, nem fogadási ajánlások.</p>
</div>"""),
    "en": ("How it works", "A plain-language explanation of the GoalScoreLab model: Poisson forecasts, season simulation and public accuracy tracking.", """
<h1>How it works</h1>
<p class="sub">In short: we estimate how many goals each team is likely to score from their past results, and turn that into probabilities.</p>
<div class="prose">
<h2>1. Attack and defence ratings</h2>
<p>Every team has two numbers: an <b>attack strength</b> (how much more than average it scores) and a <b>defensive weakness</b> (how much more than average it concedes). 1.00 is an average team. The model learns these from every tracked match of the last two seasons.</p>
<ul>
<li><b>Recent matches count more.</b> A match from six months ago carries half the weight, so the model follows changes in form.</li>
<li><b>Home advantage</b> is measured by the model, not set by hand.</li>
<li><b>Caution with little data:</b> promoted or rarely seen teams are pulled towards average until there is enough evidence.</li>
<li><b>Learning across leagues:</b> Champions League matches connect teams from different countries, so the model can compare league strength.</li>
</ul>
<h2>2. Forecasting a match</h2>
<p>The two teams' ratings give the expected goals for each side (e.g. 1.6 and 1.1). Using the <b>Poisson distribution</b> we compute the probability of every possible score (0–0, 1–0, 2–1…). Low scores get a standard correction (Dixon–Coles), because 0–0 and 1–1 happen slightly more often than the simple model predicts.</p>
<p>The <b>home / draw / away</b> chances shown on the site are sums of these, and the “expected score” is the single most likely result.</p>
<h2>3. Season-end chances</h2>
<p>The model plays out every remaining league match thousands of times. If a team finishes first in 74% of the simulations, its title chance is 74%. European places and relegation are calculated the same way.</p>
<h2>4. Public accuracy</h2>
<p>Every forecast is <b>frozen at kick-off</b> and can't be changed afterwards. Anyone can see the hit rate on the “Accuracy” tab. For reference: always picking the home team gets about 45%; good statistical models reach 50–55%. Getting around 10% of exact scores right is also considered good.</p>
<p>The <b>Brier score</b> measures how good the probabilities were, not just the pick. 0 would be perfect; random guessing scores about 0.67.</p>
<h2>5. What the model doesn't know</h2>
<ul>
<li>Injuries, suspensions, managerial changes or motivation.</li>
<li>xG, shots or player data – only final scores.</li>
<li>Football is highly random: a 70% chance fails 3 times out of 10.</li>
</ul>
<h2>Data</h2>
<p>Results come from football-data.org and the site updates automatically every 10 minutes. Forecasts are statistical estimates, not betting advice.</p>
</div>"""),
}


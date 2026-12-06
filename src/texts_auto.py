"""Automatikusan generált szövegek (magyarul és angolul) a statisztikai adatokból.

A mondatok a számoktól függően változnak (esélyes, kiegyenlített, gólgazdag stb.),
így minden meccs- és csapatoldal egyedi, olvasható szöveget kap – ez a Google-nek is fontos.
"""


NO_ARTICLE = {"La Liga", "Serie A", "Ligue 1", "Eredivisie", "Primeira Liga", "Brasileirão", "NB I"}


def the(comp):
    """Angol névelő a bajnokságnév elé: 'the Premier League', de 'La Liga'."""
    return comp if comp in NO_ARTICLE else f"the {comp}"


def az(n):
    """Magyar névelő szám előtt: 'az 1.', 'az 5.', 'a 11.'."""
    t = str(n)
    return "az" if t[0] == "5" or (t[0] == "1" and len(t) in (1, 4, 7)) else "a"


def art(name, cap=False):
    """Magyar névelő név előtt: 'a Premier League', de 'az NB I' (kiejtve: en-bé)."""
    t = str(name).strip()
    w = "az" if t[:1].lower() in "aáeéiíoóöőuúüű" or t.startswith(("NB", "SZ")) else "a"
    return w.capitalize() if cap else w


def _pct(x):
    return f"{round(x * 100)}%"


def _dec(x, lang, d=1):
    s = f"{x:.{d}f}"
    return s.replace(".", ",") if lang == "hu" else s


def _form_words(form, lang):
    """form: pl. 'WWDLW' (legrégebbi elöl)."""
    if not form:
        return ""
    w, d, l = form.count("W"), form.count("D"), form.count("L")
    if lang == "hu":
        return f"{w} győzelem, {d} döntetlen és {l} vereség"
    return f"{w} win{'s' if w != 1 else ''}, {d} draw{'s' if d != 1 else ''} and {l} defeat{'s' if l != 1 else ''}"


def _form_mood(form, lang):
    if not form:
        return ""
    pts = sum(3 if c == "W" else 1 if c == "D" else 0 for c in form)
    share = pts / (3 * len(form))
    if lang == "hu":
        return "remek formában van" if share >= .75 else "jó formában van" if share >= .55 else \
               "hullámzóan teljesít" if share >= .35 else "gyenge formában van"
    return "are in excellent form" if share >= .75 else "are in good form" if share >= .55 else \
           "have been inconsistent" if share >= .35 else "are out of form"


def match_preview(lang, i, labeled=False):
    """i: a meccs adatai (lásd site_builder.match_page). Visszaad: bekezdések listája
    (labeled=True esetén (kulcs, bekezdés) párok: intro, table, goals, h2h, pred, result)."""
    H, A = i["home"], i["away"]
    p = i.get("pred")
    out = []
    # 1. bevezető
    if lang == "hu":
        verb = "csapott össze" if i.get("result") else "csap össze"
        s = f"{H} és {A} {verb}: {i['when']}, {i['comp']}{', ' + i['round'] if i['round'] else ''}."
        if i.get("venue"):
            s += f" A helyszín: {i['venue']}."
    else:
        s = f"{H} {'hosted' if i.get('result') else 'host'} {A} on {i['when']} in {the(i['comp'])}{' (' + i['round'] + ')' if i['round'] else ''}."
        if i.get("venue"):
            s += f" Venue: {i['venue']}."
    out.append(("intro", s))

    # 2. tabella és forma
    parts = []
    for side, name in (("h", H), ("a", A)):
        pos, pts, form = i.get(f"{side}_pos"), i.get(f"{side}_pts"), i.get(f"{side}_form")
        if lang == "hu":
            t = f"{name}"
            if pos:
                t += f" jelenleg {az(pos)} {pos}. helyen áll {pts} ponttal"
            if form:
                t += (", és " if pos else " ") + _form_mood(form, lang) + \
                     f": az utolsó {len(form)} meccsén {_form_words(form, lang)}"
            parts.append(t + ".")
        else:
            t = f"{name}"
            if pos:
                t += f" sit {pos}{'st' if pos % 10 == 1 and pos != 11 else 'nd' if pos % 10 == 2 and pos != 12 else 'rd' if pos % 10 == 3 and pos != 13 else 'th'} with {pts} point{'' if pts == 1 else 's'}"
            if form:
                t += (" and " if pos else " ") + _form_mood(form, lang) + \
                     f", with {_form_words(form, lang)} in their last {len(form)}"
            parts.append(t + ".")
    out.append(("table", " ".join(parts)))

    # 3. gólátlagok
    if i.get("h_gf_home") is not None and i.get("a_gf_away") is not None:
        if lang == "hu":
            out.append(("goals", f"Hazai pályán {H} lőtt gólátlaga {_dec(i['h_gf_home'], lang)}, kapott gólátlaga "
                       f"{_dec(i['h_ga_home'], lang)} meccsenként. {A} idegenben {_dec(i['a_gf_away'], lang)} lőtt és "
                       f"{_dec(i['a_ga_away'], lang)} kapott gólt átlagol."))
        else:
            out.append(("goals", f"At home {H} average {_dec(i['h_gf_home'], lang)} goals scored and {_dec(i['h_ga_home'], lang)} "
                       f"conceded per game, while {A} average {_dec(i['a_gf_away'], lang)} scored and "
                       f"{_dec(i['a_ga_away'], lang)} conceded on the road."))

    # 4. egymás elleni
    h2h = i.get("h2h")
    if h2h:
        hw = sum(1 for x in h2h if x["winner"] == "h"); aw = sum(1 for x in h2h if x["winner"] == "a")
        dr = len(h2h) - hw - aw
        last = h2h[-1]
        if lang == "hu":
            out.append(("h2h", f"Az adatbázisunkban {len(h2h)} egymás elleni meccsük szerepel: {H} győzelme {hw}, {A} győzelme {aw}, "
                       f"döntetlen {dr}. A legutóbbi összecsapás eredménye {last['score']} volt ({last['date']})."))
        else:
            out.append(("h2h", f"Of the {len(h2h)} meetings in our database, {H} won {hw}, {A} won {aw} and {dr} ended level. "
                       f"The most recent finished {last['score']} ({last['date']})."))

    # 5. előrejelzés
    if p:
        ph, pd, pa = p["p_home"], p["p_draw"], p["p_away"]
        fav, fp = (H, ph) if ph >= pa else (A, pa)
        tot = p["xg_home"] + p["xg_away"]
        if lang == "hu":
            if fp >= .6:
                lead = f"A modell szerint {fav} egyértelmű esélyes ({_pct(fp)})."
            elif fp >= .45:
                lead = f"A modell enyhén {fav} felé billen ({_pct(fp)})."
            else:
                lead = f"A modell kiegyenlített meccset vár: hazai győzelem {_pct(ph)}, döntetlen {_pct(pd)}, vendéggyőzelem {_pct(pa)}."
            goals = ("Gólgazdag meccs várható" if tot >= 3.0 else "Kevés gólos meccs várható" if tot < 2.3 else "Átlagos gólszám várható")
            s = (f"{lead} {goals}: a várható gólok száma {_dec(p['xg_home'], lang, 2)}–{_dec(p['xg_away'], lang, 2)}, "
                 f"a legvalószínűbb végeredmény {p['score']}.")
            if i.get("over25") is not None:
                s += f" 2,5 gól feletti meccs esélye {_pct(i['over25'])}, annak esélye, hogy mindkét csapat betalál: {_pct(i['btts'])}."
        else:
            if fp >= .6:
                lead = f"The model makes {fav} clear favourites ({_pct(fp)})."
            elif fp >= .45:
                lead = f"The model leans towards {fav} ({_pct(fp)})."
            else:
                lead = f"The model expects a close game: home win {_pct(ph)}, draw {_pct(pd)}, away win {_pct(pa)}."
            goals = ("a high-scoring game is likely" if tot >= 3.0 else "a tight, low-scoring game is likely" if tot < 2.3
                     else "an average number of goals is likely")
            s = (f"{lead} Expected goals: {_dec(p['xg_home'], lang, 2)}–{_dec(p['xg_away'], lang, 2)}, so {goals}; "
                 f"the forecast score is {p['score']}.")
            if i.get("over25") is not None:
                s += f" Chance of over 2.5 goals: {_pct(i['over25'])}; both teams to score: {_pct(i['btts'])}."
        out.append(("pred", s))

    # 6. lejátszott meccs összegzése
    if i.get("result"):
        hg, ag = i["result"]
        if p and p.get("result"):
            ok = p["result"]["hit"]
            if lang == "hu":
                out.append(("result", f"Végeredmény: {H} {hg}–{ag} {A}. A modell {p['score']} eredményt várt, a kimenetelt "
                           f"{'eltalálta' if ok else 'nem találta el'}{' – sőt a pontos eredményt is' if p['result']['exact'] else ''}."))
            else:
                out.append(("result", f"Final score: {H} {hg}–{ag} {A}. The model expected {p['score']} and "
                           f"{'got the outcome right' if ok else 'missed the outcome'}{' – exact score included' if p['result']['exact'] else ''}."))
        else:
            out.append(("result", f"{'Végeredmény' if lang == 'hu' else 'Final score'}: {H} {hg}–{ag} {A}."))
    return out if labeled else [x[1] for x in out]


def team_summary(lang, i):
    """i: csapatadatok (lásd site_builder.team_page). Visszaad: egy bekezdés."""
    n = i["name"]
    s = []
    if lang == "hu":
        if i.get("pos"):
            s.append(f"{n} {art(i['comp'])} {i['comp']} tabelláján jelenleg {az(i['pos'])} {i['pos']}. helyen áll {i['pts']} ponttal.")
        if i.get("form"):
            s.append(f"A csapat {_form_mood(i['form'], lang)}: az utolsó {len(i['form'])} meccsén {_form_words(i['form'], lang)}.")
        if i.get("att") is not None:
            a = "az átlagnál erősebb" if i["att"] > 1.1 else "az átlagnál gyengébb" if i["att"] < 0.9 else "átlagos"
            d = "az átlagnál jobb" if i["dfn"] < 0.9 else "az átlagnál gyengébb" if i["dfn"] > 1.1 else "átlagos"
            s.append(f"A modell szerint a támadósora {a}, a védekezése {d}.")
        if i.get("zone_text"):
            s.append(i["zone_text"])
    else:
        if i.get("pos"):
            s.append(f"{n} are currently {i['pos']}{'st' if i['pos'] % 10 == 1 and i['pos'] != 11 else 'nd' if i['pos'] % 10 == 2 and i['pos'] != 12 else 'rd' if i['pos'] % 10 == 3 and i['pos'] != 13 else 'th'} in {the(i['comp'])} with {i['pts']} point{'' if i['pts'] == 1 else 's'}.")
        if i.get("form"):
            s.append(f"{n} {_form_mood(i['form'], lang)}, with {_form_words(i['form'], lang)} in their last {len(i['form'])}.")
        if i.get("att") is not None:
            a = "above average" if i["att"] > 1.1 else "below average" if i["att"] < 0.9 else "average"
            d = "better than average" if i["dfn"] < 0.9 else "weaker than average" if i["dfn"] > 1.1 else "average"
            s.append(f"The model rates their attack as {a} and their defence as {d}.")
        if i.get("zone_text"):
            s.append(i["zone_text"])
    return " ".join(s)


# ---------------------------------------------------------------- tévedések magyarázata
def classify_miss(p, hg, ag, home_resid=None, away_resid=None):
    """Egy nem eltalált meccs tévedéstípusa a számokból.

    p: az előrejelzés (p_home, p_draw, p_away, xg_home, xg_away, pick)
    *_resid: a csapat utolsó 5 meccsén a lőtt gólok és a várt gólok különbségének összege (formaváltozás)
    """
    res = "1" if hg > ag else "2" if hg < ag else "X"
    pr = {"1": p["p_home"], "X": p["p_draw"], "2": p["p_away"]}
    actual, picked = pr[res], pr[p["pick"]]
    if actual < 0.2:
        kind = "upset"
    elif res == "X":
        kind = "draw"
    elif picked - actual <= 0.08:
        kind = "close"
    else:
        kind = "other"
    out = {"type": kind, "res": res, "p_actual": round(actual, 3), "p_pick": round(picked, 3)}
    # gólok a várakozáshoz képest
    dh, da = hg - p["xg_home"], ag - p["xg_away"]
    if max(abs(dh), abs(da)) >= 1.5:
        side = "h" if abs(dh) >= abs(da) else "a"
        out["goals"] = {"side": side, "xg": p["xg_home"] if side == "h" else p["xg_away"], "g": hg if side == "h" else ag}
    # formaváltozás
    for side, r in (("h", home_resid), ("a", away_resid)):
        d = dh if side == "h" else da
        # csak akkor említjük, ha a mostani meccs is ugyanabba az irányba tért el (így tényleg magyarázza a tévedést)
        if r is not None and abs(r) >= 3.0 and r * d > 0 and abs(d) >= 0.5:
            out["form"] = {"side": side, "resid": round(r, 1)}
            break
    return out


def miss_text(lang, miss, H, A):
    """A tévedés magyarázata egy-két mondatban."""
    k = miss["type"]
    pa, pp = _pct(miss["p_actual"]), _pct(miss["p_pick"])
    winner = H if miss["res"] == "1" else A if miss["res"] == "2" else None
    if lang == "hu":
        base = {
            "upset": f"Nagy meglepetés: a modell csak {pa} esélyt adott erre a kimenetelre.",
            "draw": f"Döntetlen lett, amire a modell {pa} esélyt adott. A döntetlen ritkán a legvalószínűbb kimenetel, ezért a modell keveset jósol belőle, pedig a meccsek kb. negyede így végződik.",
            "close": f"Kiegyenlített meccs volt: a tényleges kimenetel esélye ({pa}) alig maradt el az előre jelzettől ({pp}), a tévedés itt szinte pénzfeldobás.",
            "other": f"A modell {pp} esélyt adott az előre jelzett kimenetelre, a tényleges eredményre {pa}-ot.",
        }[k]
        extra = []
        if "goals" in miss:
            g = miss["goals"]; nm = H if g["side"] == "h" else A
            extra.append(f"{nm} a várt {_dec(g['xg'], lang)} gól helyett {g['g']} gólt szerzett.")
        if "form" in miss:
            f = miss["form"]; nm = H if f["side"] == "h" else A
            extra.append(f"{nm} az utóbbi meccsein rendszeresen {'többet' if f['resid'] > 0 else 'kevesebbet'} lőtt a vártnál "
                         f"(összesen {_dec(abs(f['resid']), lang)} góllal), a modell ezt a formaváltozást csak fokozatosan követi.")
    else:
        base = {
            "upset": f"A big upset: the model gave this outcome only {pa}.",
            "draw": f"It ended in a draw, which the model rated at {pa}. A draw is rarely the single most likely outcome, so the model seldom predicts one – yet about a quarter of matches end level.",
            "close": f"A close call: the actual outcome ({pa}) was rated almost as likely as the forecast one ({pp}) – practically a coin flip.",
            "other": f"The model gave the forecast outcome {pp} and the actual result {pa}.",
        }[k]
        extra = []
        if "goals" in miss:
            g = miss["goals"]; nm = H if g["side"] == "h" else A
            extra.append(f"{nm} scored {g['g']} instead of the expected {_dec(g['xg'], lang)}.")
        if "form" in miss:
            f = miss["form"]; nm = H if f["side"] == "h" else A
            extra.append(f"{nm} have recently been scoring {'more' if f['resid'] > 0 else 'less'} than expected "
                         f"(by {abs(f['resid']):.1f} goals in total); the model only adapts to such changes gradually.")
    _ = winner
    return " ".join([base] + extra)

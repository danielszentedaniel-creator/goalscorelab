"""Hosszabb, cikkszerű elemzés a kiemelt meccsekhez – kizárólag a saját adatainkból.

Minden mondat számból készül (tabella, forma, szezonstatisztika, góllövők, modell),
így nincs benne kitalált tény. Kimenet: blokkok listája: ("h", cím) | ("p", bekezdés) | ("table", sorok).
"""
from texts_auto import _dec, _pct, art, az


# ------------------------------------------------------------------ adatgyűjtés
def side_stats(matches, tid, comp, season_start, before, where=None):
    """Egy csapat szezonbeli számai az adott sorozatban, a meccs előtti állapot szerint."""
    ms = [m for m in matches if m["comp"] == comp and m["date"] >= season_start and m["date"] < before
          and m["status"] == "FINISHED" and m["hg"] is not None and tid in (m["home"], m["away"])]
    if where == "home":
        ms = [m for m in ms if m["home"] == tid]
    elif where == "away":
        ms = [m for m in ms if m["away"] == tid]
    s = {"n": len(ms), "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "cs": 0, "fts": 0, "btts": 0, "o25": 0}
    for m in ms:
        gf, ga = (m["hg"], m["ag"]) if m["home"] == tid else (m["ag"], m["hg"])
        s["gf"] += gf; s["ga"] += ga
        s["w" if gf > ga else "d" if gf == ga else "l"] += 1
        s["cs"] += ga == 0; s["fts"] += gf == 0
        s["btts"] += gf > 0 and ga > 0; s["o25"] += gf + ga >= 3
    return s


def streak(matches, tid, before):
    """A meccs előtti aktuális sorozat (minden sorozatot figyelembe véve)."""
    ms = sorted((m for m in matches if m["date"] < before and m["status"] == "FINISHED" and m["hg"] is not None
                 and tid in (m["home"], m["away"])), key=lambda m: m["date"], reverse=True)
    res = []
    for m in ms:
        gf, ga = (m["hg"], m["ag"]) if m["home"] == tid else (m["ag"], m["hg"])
        res.append((gf, ga))
    def run(cond):
        n = 0
        for gf, ga in res:
            if not cond(gf, ga):
                break
            n += 1
        return n
    return {"wins": run(lambda f, a: f > a), "unbeaten": run(lambda f, a: f >= a), "winless": run(lambda f, a: f <= a),
            "losses": run(lambda f, a: f < a), "scoring": run(lambda f, a: f > 0), "clean": run(lambda f, a: a == 0)}


# ------------------------------------------------------------------ szövegépítők
REASON = {
    "hu": {"top": "A tabella élének két csapata csap össze.", "title": "Mindkét csapatnak reális esélye van a bajnoki címre.",
           "releg": "Kiesési rangadó: mindkét csapat a bennmaradásért küzd.", "ko": "Kieséses szakasz: itt nincs második esély.",
           "giants": "A modell szerint mindkét csapat a sorozat legerősebbjei közé tartozik.",
           "big": "A forduló egyik legfontosabb meccse."},
    "en": {"top": "Two of the top sides meet.", "title": "Both teams have a realistic shot at the title.",
           "releg": "A relegation six-pointer: both teams are fighting to stay up.", "ko": "A knockout tie: there are no second chances.",
           "giants": "The model rates both teams among the strongest in the competition.",
           "big": "One of the key games of the round."},
}


def _ord_en(n):
    return f"{n}{'st' if n % 10 == 1 and n % 100 != 11 else 'nd' if n % 10 == 2 and n % 100 != 12 else 'rd' if n % 10 == 3 and n % 100 != 13 else 'th'}"


def _rec(s, lang):
    if lang == "hu":
        return f"{s['w']} győzelem, {s['d']} döntetlen, {s['l']} vereség"
    return f"{s['w']} won, {s['d']} drawn, {s['l']} lost"


def _streak_text(name, st, lang, past=False):
    hu = lang == "hu"
    if hu:
        lead = f"A meccs előtt {name}" if past else name
        tmpl = [("wins", 3, f"{lead} sorozatban {{n}} meccset nyert meg."),
                ("unbeaten", 5, f"{lead} {{n}} meccse {'volt ' if past else ''}veretlen."),
                ("losses", 3, f"{lead} zsinórban {{n}} vereséget szenvedett."),
                ("winless", 4, f"{lead} {{n}} meccse {'volt ' if past else ''}nyeretlen."),
                ("clean", 3, f"{lead} {{n}} meccse nem kapott gólt."),
                ("scoring", 8, f"{lead} {{n}} meccs óta minden alkalommal {'betalált' if past else 'betalál'}.")]
    else:
        had = "had " if past else "have "
        tmpl = [("wins", 3, f"{name} {had}won {{n}} in a row."),
                ("unbeaten", 5, f"{name} {'were' if past else 'are'} unbeaten in {{n}}."),
                ("losses", 3, f"{name} {had}lost {{n}} in a row."),
                ("winless", 4, f"{name} {'were' if past else 'are'} winless in {{n}}."),
                ("clean", 3, f"{name} {had}kept {{n}} clean sheets in a row."),
                ("scoring", 8, f"{name} {had}scored in each of their last {{n}} games.")]
    for k, lim, t in tmpl:
        if st[k] >= lim:
            return t.format(n=st[k])
    return None


def feature_article(lang, i, pv=None):
    """i: lásd site_builder.match_page (featured ág). pv: az általános elemzés bekezdései kulcs szerint
    (intro, table, goals, h2h, pred) – ezekből egy folyó cikk lesz, ismétlés nélkül. Visszaad: blokkok listája."""
    pv = pv or {}
    H, A = i["home"], i["away"]
    hu = lang == "hu"
    out = []

    # 1. miért kiemelt
    was = i.get("result") is not None
    sent = []
    if i.get("derby"):
        d = i["derby"][0 if hu else 1]
        if hu:
            sent.append(f"Ez a meccs {art(d)} {d}{' volt' if was else ''}.")
        else:
            sent.append(f"This {'was' if was else 'is'} {d if d.startswith(('Der ', 'Le ', 'El ')) else 'the ' + d}.")
    reasons = [REASON[lang][w] for w in i.get("why", []) if w in REASON[lang]]
    if was:
        reasons = [r.replace(" csap össze.", " csapott össze.").replace(" meet.", " met.") for r in reasons]
    sent += reasons
    if not sent:
        sent = [REASON[lang]["big"]]
    out += [("h", ("Miért volt kiemelt ez a meccs?" if was else "Miért kiemelt ez a meccs?") if hu
             else ("Why this match stood out" if was else "Why this match stands out")), ("p", " ".join(sent))]
    if pv.get("intro"):
        out.append(("p", pv["intro"]))

    # 2. mi a tét
    past = i.get("result") is not None
    zh, za, labels = i.get("h_zones") or {}, i.get("a_zones") or {}, i.get("zone_labels") or {}
    zp = []
    if zh and za:
        for name, z in ((H, zh), (A, za)):
            bits = [f"{labels.get(k, k)}: {_pct(v)}" for k, v in z.items() if v >= .03]
            if hu:
                zp.append((f"{name} esélyei a szezon végére{' a meccs előtt' if past else ''}: " + ", ".join(bits) + ".") if bits else
                          f"{name} esetében a modell sem az élre, sem a kiesés közelébe nem {'várta' if past else 'várja'} a csapatot.")
            else:
                zp.append((f"{name}'s season-end chances{' before the game' if past else ''}: " + ", ".join(bits) + ".") if bits else
                          f"The model {'saw' if past else 'sees'} {name} settled in mid-table.")
    if pv.get("table") or zp:
        out.append(("h", ("Forma, tabella és tét" if hu else "Form, table and stakes")))
        if pv.get("table"):
            out.append(("p", pv["table"]))
        if zp:
            out.append(("p", " ".join(zp)))
            if not past:
                out.append(("p", "Az esélyeket a hátralévő meccsek több ezer lejátszásából számoljuk, így egy rangadó eredménye "
                                 "érezhetően megmozgathatja őket." if hu else
                                 "These chances come from simulating the rest of the season thousands of times, so a result "
                                 "in a game like this can shift them noticeably."))

    # 3. a szezon számokban
    sh, sa = i.get("h_stats"), i.get("a_stats")
    if sh and sa and sh["n"] >= 3 and sa["n"] >= 3:
        def row(lbl, f):
            return [lbl, f(sh), f(sa)]
        per = lambda s, k: _dec(s[k] / s["n"], lang, 2)
        share = lambda s, k: f"{round(s[k] / s['n'] * 100)}%"
        rows = [["", H, A],
                row("Meccsek" if hu else "Played", lambda s: str(s["n"])),
                row("Gy–D–V" if hu else "W–D–L", lambda s: f"{s['w']}–{s['d']}–{s['l']}"),
                row("Lőtt gól / meccs" if hu else "Goals scored / game", lambda s: per(s, "gf")),
                row("Kapott gól / meccs" if hu else "Goals conceded / game", lambda s: per(s, "ga")),
                row("Kapott gól nélkül" if hu else "Clean sheets", lambda s: share(s, "cs")),
                row("Mindkét csapat gólt szerzett" if hu else "Both teams scored", lambda s: share(s, "btts")),
                row("2,5 gól felett" if hu else "Over 2.5 goals", lambda s: share(s, "o25"))]
        hh, aa = i.get("h_home"), i.get("a_away")
        if hu:
            p = (f"A bajnokságban {H} {'a meccs előtt' if past else 'eddig'} {sh['n']} meccset játszott ({_rec(sh, lang)}), {A} pedig {sa['n']} meccset ({_rec(sa, lang)}).")
            if hh and aa and hh["n"] >= 2 and aa["n"] >= 2:
                p += (f" Otthon {H} mérlege {hh['w']}–{hh['d']}–{hh['l']}{' volt' if past else ''}, idegenben {A} mérlege {aa['w']}–{aa['d']}–{aa['l']}.")
        else:
            p = (f"In the league {H} {'had played' if past else 'have played'} {sh['n']} ({_rec(sh, lang)}) and {A} {sa['n']} "
                 f"({_rec(sa, lang)}){' before this game' if past else ''}.")
            if hh and aa and hh["n"] >= 2 and aa["n"] >= 2:
                p += (f" At home {H} {'were' if past else 'are'} {hh['w']}–{hh['d']}–{hh['l']}; on the road {A} "
                      f"{'were' if past else 'are'} {aa['w']}–{aa['d']}–{aa['l']}.")
        out += [("h", ("A szezon számokban a meccs előtt" if past else "A szezon számokban") if hu
                 else ("The season in numbers before the game" if past else "The season in numbers"))]
        if pv.get("goals"):
            out.append(("p", pv["goals"]))
        out += [("p", p), ("table", rows)]
    if pv.get("h2h"):
        out += [("h", "Egymás ellen" if hu else "Head to head"), ("p", pv["h2h"])]

    # 4. akikre figyelni kell
    ks = [(H, x) for x in i.get("h_scorers", [])] + [(A, x) for x in i.get("a_scorers", [])]
    if ks:
        bits = []
        for team, x in ks:
            g, ast, sh_ = x["goals"], x.get("assists") or 0, x.get("share")
            if hu:
                b = f"{x['name']} ({team}) {g} gólnál tart" + (f" és {ast} gólpasszt adott" if ast else "")
                if sh_ and sh_ >= .25:
                    b += f", vagyis csapata góljainak {round(sh_ * 100)}%-a az ő nevéhez fűződik"
            else:
                b = f"{x['name']} ({team}) has {g} goals" + (f" and {ast} assist{'s' if ast != 1 else ''}" if ast else "")
                if sh_ and sh_ >= .25:
                    b += f", {round(sh_ * 100)}% of his team's goals"
            bits.append(b)
        out += [("h", "Akikre figyelni kell" if hu else "Players to watch"), ("p", ". ".join(bits) + ".")]

    # 5. sorozatok
    past = i.get("result") is not None
    st = [x for x in (_streak_text(H, i["h_streak"], lang, past) if i.get("h_streak") else None,
                      _streak_text(A, i["a_streak"], lang, past) if i.get("a_streak") else None) if x]
    if st:
        out += [("h", ("Sorozatok a meccs előtt" if past else "Sorozatok") if hu
                 else ("Streaks going into the game" if past else "Streaks")), ("p", " ".join(st))]

    # modell
    if pv.get("pred"):
        out += [("h", ("Mire számított a modell?" if past else "Mire számít a modell?") if hu
                 else ("What the model expected" if past else "What the model expects")), ("p", pv["pred"])]

    # 6. meccs után
    if i.get("result") is not None:
        hg, ag = i["result"]
        p = i.get("pred")
        txt = []
        if p:
            res = 0 if hg > ag else 1 if hg == ag else 2
            pr = [p["p_home"], p["p_draw"], p["p_away"]][res]
            outcome = ([H + (" győzelme" if hu else " win"), "döntetlen" if hu else "a draw", A + (" győzelme" if hu else " win")])[res]
            if hu:
                txt.append(f"A végeredmény {H} {hg}–{ag} {A}. A modell a meccs előtt {_pct(pr)} esélyt adott erre a kimenetelre ({outcome}), "
                           + ("tehát a papírforma érvényesült." if pr >= .45 else "tehát kisebb meglepetés született." if pr >= .28
                              else "tehát komoly meglepetés született."))
                txt.append(f"A várható gólok száma {_dec(p['xg_home'], lang, 2)}–{_dec(p['xg_away'], lang, 2)} volt, "
                           f"a pályán végül {hg + ag} gól esett" + (", több a vártnál." if hg + ag > p["xg_home"] + p["xg_away"] + 1
                                                                   else ", kevesebb a vártnál." if hg + ag < p["xg_home"] + p["xg_away"] - 1 else ", nagyjából a várt mennyiség."))
            else:
                txt.append(f"It finished {H} {hg}–{ag} {A}. Before kick-off the model gave this outcome ({outcome}) a {_pct(pr)} chance, "
                           + ("so the favourite delivered." if pr >= .45 else "so it was a mild surprise." if pr >= .28 else "so it was a genuine upset."))
                txt.append(f"Expected goals were {_dec(p['xg_home'], lang, 2)}–{_dec(p['xg_away'], lang, 2)} and the game produced {hg + ag}"
                           + (", more than expected." if hg + ag > p["xg_home"] + p["xg_away"] + 1
                              else ", fewer than expected." if hg + ag < p["xg_home"] + p["xg_away"] - 1 else ", roughly as expected."))
        moves = []
        for name, mv in ((H, i.get("h_move")), (A, i.get("a_move"))):
            if not mv:
                continue
            lbl, before, after = mv
            if abs(after - before) >= .02:
                moves.append(f"{name} esélye ({lbl}) {_pct(before)}-ról {_pct(after)}-ra változott" if hu
                             else f"{name}'s chance ({lbl}) moved from {_pct(before)} to {_pct(after)}")
        if moves:
            txt.append(("A meccs után a szezon-előrejelzésben " if hu else "After the game, in the season forecast ")
                       + ("; ".join(moves)) + ".")
        if txt:
            out = [("h", "Meccs után" if hu else "After the match")] + [("p", x) for x in txt] + out
    return out

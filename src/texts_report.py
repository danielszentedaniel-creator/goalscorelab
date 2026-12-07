"""Meccsbeszámoló a lejátszott meccsek részletes adataiból (gólok, lapok, statisztika) – saját mondatokkal.

Bemenet: a saját meccsadatunk (csapatnevek, eredmény), a Highlightly-részletek (details.trim) és az előrejelzés.
Kimenet: (főcím, blokkok) – blokk: ("p", szöveg) | ("table", sorok). Csak tényekből dolgozik; ha az események
nem egyeznek a végeredménnyel, a gólok sorrendjét nem írja le (inkább kevesebb, mint téves).
"""
import json
from pathlib import Path

DDIR = Path(__file__).resolve().parent.parent / "data" / "match_details"


def load(mid):
    try:
        raw = json.loads((DDIR / f"{mid}.json").read_text(encoding="utf-8")).get("match")
    except (OSError, ValueError, AttributeError):
        return None
    if isinstance(raw, list) or (isinstance(raw, dict) and isinstance(raw.get("venue"), dict)):
        from details import trim  # régi (nyers) fájlok
        raw = trim(raw)
    return raw if isinstance(raw, dict) else None


def _pname(n):
    n = (n or "").strip()
    return " ".join(w[:1].upper() + w[1:] for w in n.split()) if n and n == n.lower() else n


def _az(t):
    """Névelő a percszám elé: „az 5.”, „a 34.”."""
    try:
        n = int(str(t).split("+")[0])
    except ValueError:
        return "a"
    return "az" if n in (1, 5) or 50 <= n <= 59 or 100 <= n <= 199 else "a"


def _minute(t):
    t = str(t or "0")
    base, _, extra = t.partition("+")
    try:
        return int(base) + (int(extra) / 100 if extra else 0)
    except ValueError:
        return 0.0


def _mtxt(t):
    return f"{t}."  # „45+2.” / „34.”


def _ord_en(t):
    b = str(t).split("+")[0]
    try:
        n = int(b)
    except ValueError:
        return str(t)
    sfx = lambda k: "th" if 10 <= k % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(k % 10, "th")
    if "+" in str(t):
        x = str(t).split("+")[1]
        return f"{b}+{x}{sfx(int(x))}" if x.isdigit() else str(t)
    return f"{t}{sfx(n)}"


def _stats(det):
    """{név: (hazai, vendég)} a statisztikákból (a Highlightly csapatazonosító szerint)."""
    hid = (det.get("homeTeam") or {}).get("id")
    out = {}
    for blk in det.get("statistics") or []:
        side = 0 if (blk.get("team") or {}).get("id") == hid else 1
        for s in blk.get("statistics") or []:
            out.setdefault(s.get("displayName"), [None, None])[side] = s.get("value")
    return {k: tuple(v) for k, v in out.items() if None not in v}


def goals_from(det, hg, ag):
    """Gólok időrendben: (perc, oldal 'h'/'a', játékos, gólpassz, büntető?). None, ha nem egyezik az eredménnyel."""
    hid = (det.get("homeTeam") or {}).get("id")
    gl = []
    for e in det.get("events") or []:
        tp = (e.get("type") or "").lower()
        if tp not in ("goal", "penalty", "own goal"):
            continue
        side = "h" if (e.get("team") or {}).get("id") == hid else "a"
        own = tp == "own goal"
        gl.append([_minute(e.get("time")), side, _pname(e.get("player")), _pname(e.get("assist")), tp == "penalty",
                   own, str(e.get("time"))])
    gl.sort(key=lambda g: g[0])

    def ok(lst):
        return sum(g[1] == "h" for g in lst) == hg and sum(g[1] == "a" for g in lst) == ag
    if not ok(gl):
        # öngólnál a forrás a vétkes csapatot is jelölheti: próbáljuk megfordítva
        flipped = [[g[0], ("a" if g[1] == "h" else "h") if g[5] else g[1]] + g[2:] for g in gl]
        if ok(flipped):
            gl = flipped
        else:
            return None
    return gl


def report(lang, m, det, pred=None):
    import random
    rnd = random.Random(m["id"])  # meccsenként más, de futásonként ugyanaz a megfogalmazás
    pick = lambda *opts: opts[rnd.randrange(len(opts))]
    hu = lang == "hu"
    H, A, hg, ag = m["home_name"], m["away_name"], m["hg"], m["ag"]
    name = {"h": H, "a": A}
    gl = goals_from(det, hg, ag)
    st = _stats(det)
    blocks = []

    # félidő és a meccs íve
    ht = None
    comeback = None
    late = None
    deficit = {"h": 0, "a": 0}
    if gl is not None:
        ht = (sum(1 for g in gl if g[1] == "h" and g[0] < 46), sum(1 for g in gl if g[1] == "a" and g[0] < 46))
        sh = sa = 0
        trailed = {"h": False, "a": False}
        deficit = {"h": 0, "a": 0}
        for g in gl:
            prev = (sh, sa)
            sh += g[1] == "h"; sa += g[1] == "a"
            if sh < sa: trailed["h"] = True
            if sa < sh: trailed["a"] = True
            deficit["h"] = max(deficit["h"], sa - sh); deficit["a"] = max(deficit["a"], sh - sa)
            if g[0] >= 85:
                if prev[0] == prev[1] and sh != sa:
                    late = ("winner", g[1])
                elif sh == sa and prev[0] != prev[1]:
                    late = ("equaliser", g[1])
        if hg != ag:
            w = "h" if hg > ag else "a"
            comeback = trailed[w]

    # főcím
    if hg != ag:
        w = "h" if hg > ag else "a"; l = "a" if w == "h" else "h"
        W, L = name[w], name[l]
        if comeback:
            head = (f"{W} fordított {L} ellen", f"{W} come from behind to beat {L}")
        elif late and late[0] == "winner" and late[1] == w:
            head = (f"{W} az utolsó percekben győzött {L} ellen", f"Late winner for {W} against {L}")
        elif ht and abs(ht[0] - ht[1]) >= 2 and (ht[0] > ht[1]) == (w == "h"):
            head = (f"{W} egy félidő alatt eldöntötte a meccset {L} ellen", f"{W} had it wrapped up by half-time against {L}")
        elif abs(hg - ag) >= 3:
            head = (f"{W} nagy arányban nyert {L} ellen", f"{W} thrash {L}")
        else:
            head = pick((f"{W} legyőzte {L} csapatát", f"{W} beat {L}"),
                        (f"{W} győzött {L} ellen", f"Victory for {W} against {L}"),
                        (f"Három pont {W} számára {L} ellen", f"Three points for {W} against {L}"))
    elif hg == 0:
        head = (f"Gól nélküli döntetlen: {H} – {A}", f"{H} and {A} play out a goalless draw")
    elif gl and max(deficit.values()) >= 2:
        T = "h" if deficit["h"] >= 2 else "a"
        T, O, d = name[T], name["a" if T == "h" else "h"], deficit[T]
        head = (f"{T} {'két' if d == 2 else d} gólos hátrányból mentett pontot {O} ellen",
                f"{T} fight back from {'two' if d == 2 else d} goals down to draw with {O}")
    elif late and late[0] == "equaliser":
        T, O = name[late[1]], name["a" if late[1] == "h" else "h"]
        head = (f"{T} az utolsó percekben mentett pontot {O} ellen", f"{T} snatch a late point against {O}")
    else:
        head = pick((f"Döntetlen: {H} – {A}", f"{H} and {A} share the points"),
                    (f"Pontosztozkodás: {H} – {A}", f"Honours even between {H} and {A}"))
    title = (head[0] if hu else head[1]) + f" ({max(hg, ag)}–{min(hg, ag)})"

    # 1. bevezető
    lead = (pick(f"A végeredmény {H} – {A} {hg}–{ag}", f"{H} – {A}: a lefújáskor {hg}–{ag} állt az eredményjelzőn")
            if hu else pick(f"It finished {H} {hg}–{ag} {A}", f"The final whistle went with the score at {H} {hg}–{ag} {A}"))
    if ht is not None:
        lead += (f", a félidőben {ht[0]}–{ht[1]} volt az állás." if hu else f", having been {ht[0]}–{ht[1]} at half-time.")
    else:
        lead += "."
    blocks.append(("p", lead))

    # 2. gólok időrendben
    if gl:
        sh = sa = 0
        sents = []
        for g in gl:
            mnt, side, pl, ast, pen, own = g[6], g[1], g[2], g[3], g[4], g[5]
            ps, pa_ = sh, sa
            sh += side == "h"; sa += side == "a"
            me, opp = (sh, sa) if side == "h" else (sa, sh)
            pme, popp = (ps, pa_) if side == "h" else (pa_, ps)
            T = name[side]
            if hu:
                if pme == popp:
                    verb = "vezetést szerzett"
                elif me == opp:
                    verb = "egyenlített"
                elif me > opp:
                    verb = "növelte előnyét"
                else:
                    verb = "szépített"
                if own:
                    who = "egy öngóllal"
                elif pen:
                    who = f"{pl} büntetőgóljával"
                else:
                    who = f"{pl} góljával"
                s = pick(f"{mnt}. perc: {who} {T} {verb} ({sh}–{sa})",
                         f"{_az(mnt)[0].upper()}{_az(mnt)[1:]} {mnt}. percben {who} {T} {verb} ({sh}–{sa})")
                if ast and not own and not pen:
                    s += f", a gólpasszt {ast} adta"
                sents.append(s + ".")
            else:
                if pme == popp:
                    verb = "put {T} ahead"
                elif me == opp:
                    verb = "levelled for {T}"
                elif me > opp:
                    verb = "extended {T}'s lead"
                else:
                    verb = "pulled one back for {T}"
                who = "An own goal" if own else (f"{pl}{' from the spot' if pen else ''}")
                s = pick(f"{who} {verb.format(T=T)} in the {_ord_en(mnt)} minute ({sh}–{sa})",
                         f"In the {_ord_en(mnt)} minute, {who[0].lower() + who[1:] if own else who} {verb.format(T=T)} ({sh}–{sa})")
                if ast and not own and not pen:
                    s += f", set up by {ast}"
                sents.append(s + ".")
        blocks.append(("p", " ".join(sents)))

    # 3. lapok, VAR
    hidt = (det.get("homeTeam") or {}).get("id")
    extra = []
    yel = {"h": 0, "a": 0}
    for e in det.get("events") or []:
        tp = (e.get("type") or "").lower()
        side = "h" if (e.get("team") or {}).get("id") == hidt else "a"
        if tp == "yellow card":
            yel[side] += 1
        elif tp == "red card":
            extra.append(f"{e.get('time')}. perc: {_pname(e.get('player'))} ({name[side]}) piros lapot kapott."
                         if hu else f"{_pname(e.get('player'))} ({name[side]}) was sent off in the {_ord_en(e.get('time'))} minute.")
        elif tp == "var goal cancelled":
            extra.append(f"{e.get('time')}. perc: {_pname(e.get('player'))} ({name[side]}) gólját a VAR érvénytelenítette."
                         if hu else f"A goal by {_pname(e.get('player'))} ({name[side]}) was ruled out by VAR in the {_ord_en(e.get('time'))} minute.")
    if yel["h"] + yel["a"]:
        extra.append(f"Sárga lapból {yel['h']}–{yel['a']} volt az arány." if hu else f"Yellow cards: {yel['h']}–{yel['a']}.")
    if extra:
        blocks.append(("p", " ".join(extra)))

    # 4. statisztika
    shots = None
    if "Shots on target" in st:
        shots = tuple((st.get("Shots on target", (0, 0))[i] or 0) + (st.get("Shots off target", (0, 0))[i] or 0)
                      + (st.get("Blocked shots", (0, 0))[i] or 0) for i in range(2))
    rows = [["", H, A]]
    def row(lbl_hu, lbl_en, key, fmt=lambda v: str(v)):
        if key in st:
            rows.append([lbl_hu if hu else lbl_en, fmt(st[key][0]), fmt(st[key][1])])
    row("Labdabirtoklás", "Possession", "Possession", lambda v: f"{round(v * 100)}%" if isinstance(v, float) and v <= 1 else f"{v}%")
    if shots:
        rows.append(["Lövések" if hu else "Shots", str(shots[0]), str(shots[1])])
    row("Kapura lövések", "Shots on target", "Shots on target")
    row("Nagy helyzetek", "Big chances", "Big Chances Created")
    row("Szögletek", "Corners", "Corners")
    row("Védések", "Saves", "Goalkeeper saves")
    row("Szabálytalanságok", "Fouls", "Fouls")
    if len(rows) >= 4:
        sent = []
        if hg != ag and "Shots on target" in st:
            w = 0 if hg > ag else 1; l = 1 - w
            W, L = (H, A) if w == 0 else (A, H)
            sot = st["Shots on target"]
            bc = st.get("Big Chances Created")
            if sot[l] > sot[w]:
                sent.append(f"Érdekesség: {L} több kapura lövést jegyzett ({sot[l]}–{sot[w]}), mégis {W} nyert: kevesebb lehetőségből hozott ki többet."
                            if hu else f"Notably, {L} had more shots on target ({sot[l]}–{sot[w]}), yet {W} won by making their chances count.")
            elif bc and bc[w] > bc[l]:
                sent.append(f"{W} több nagy helyzetet is kidolgozott ({bc[w]}–{bc[l]}), a győzelem a pályán mutatott játék alapján is megérdemelt volt."
                            if hu else f"{W} also created more big chances ({bc[w]}–{bc[l]}), so the win was deserved on the balance of play.")
        elif hg == ag and "Shots on target" in st:
            sot = st["Shots on target"]
            if abs(sot[0] - sot[1]) >= 4:
                d = 0 if sot[0] > sot[1] else 1
                T = H if d == 0 else A
                sent.append(f"{T} kapura lövésekben fölényben volt ({max(sot)}–{min(sot)}), de nem tudta győzelemre váltani."
                            if hu else f"{T} dominated the shots on target ({max(sot)}–{min(sot)}) but couldn't turn it into a win.")
        if sent:
            blocks.append(("p", " ".join(sent)))
        blocks.append(("table", rows))

    # 5. a modell
    if pred and not pred.get("void"):
        res = 0 if hg > ag else 1 if hg == ag else 2
        pr = [pred["p_home"], pred["p_draw"], pred["p_away"]][res]
        r = pred.get("result") or {}
        exact = r.get("exact")
        hit = r.get("hit")
        if hu:
            s = (f"A modell a meccs előtt {round(pr * 100)}% esélyt adott erre a kimenetelre (előrejelzés: {pred['score']}), "
                 + ("és a pontos eredményt is eltalálta." if exact else "a kimenetelt eltalálta." if hit else "ezúttal nem talált."))
        else:
            s = (f"Before kick-off the model gave this outcome a {round(pr * 100)}% chance (forecast: {pred['score']}) "
                 + ("and got the exact score right." if exact else "and called the outcome correctly." if hit else "and got it wrong this time."))
        if not hit and "Shots on target" in st and pred.get("pick") in ("1", "2"):
            pk = 0 if pred["pick"] == "1" else 1
            sot = st["Shots on target"]
            if sot[pk] > sot[1 - pk]:
                T = H if pk == 0 else A
                s += (f" A pályán látottak alapján a tipp nem volt alaptalan: {T} több kapura lövést jegyzett ({sot[pk]}–{sot[1 - pk]})."
                      if hu else f" On the balance of play the pick wasn't unreasonable: {T} had more shots on target ({sot[pk]}–{sot[1 - pk]}).")
        blocks.append(("p", s))
    if det.get("venue") or det.get("referee"):
        bits = []
        if det.get("venue"):
            bits.append(("Helyszín: " if hu else "Venue: ") + det["venue"])
        if det.get("referee"):
            bits.append(("Játékvezető: " if hu else "Referee: ") + det["referee"])
        blocks.append(("note", " · ".join(bits)))
    return title, blocks


def scorers_line(lang, m, det):
    gl = goals_from(det, m["hg"], m["ag"])
    if not gl:
        return ""
    order, mins = [], {}
    for g in gl:
        who = ("öngól" if lang == "hu" else "own goal") if g[5] else g[2]
        if who not in mins:
            order.append(who); mins[who] = []
        mins[who].append(f"{g[6]}'" + ((" (11m)" if lang == "hu" else " (pen)") if g[4] else ""))
    return ("Gólszerzők: " if lang == "hu" else "Scorers: ") + "; ".join(f"{w} {', '.join(mins[w])}" for w in order) + "."

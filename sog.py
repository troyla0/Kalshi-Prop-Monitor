"""
NHL shots on goal: sportsbook-only safest picks (Kalshi has no NHL shots-on-goal markets; checked Dec 12 2026).

For each NHL game at a pick snapshot, every star player the monitor tracks is checked at every shots line the books
post (main + alternates, from SportsGameOdds). A side qualifies when:
  - the price we'd bet (DraftKings if it posts that line, else the best price) implies 87-91%,
  - the books' no-vig consensus (median across books) is >= 85%,
  - our model (last 15 games of shots from ESPN, Poisson + hit rate) is >= 85%,
  - and the price is no more than VIG_ALLOW points above the no-vig consensus. A sportsbook price always carries
    the book's margin, so unlike Kalshi picks these cost a little more than fair; this caps how much more.
One line per player (the highest consensus). Graded from the player's ESPN game log. Never places a bet.
"""
import statistics
from datetime import datetime, timedelta

import monitor as M
import odds as O
import paper as P

STAT = "shots_onGoal"
PROMPT_NAME = "Book-Backed"   # Dec 26: tracked separately from the original "Sportsbook API" picks
LO, HI, MIN_P, VIG_ALLOW = 87, 91, 85, 3.0   # Dec 12: price cap 95 -> 91; Dec 24: floor 80 -> 87
BOOK_NAME = {"draftkings": "DK", "fanduel": "FanDuel", "betmgm": "BetMGM", "caesars": "Caesars",
             "espnbet": "ESPN BET", "bovada": "Bovada", "williamhill": "Caesars", "pointsbet": "PointsBet",
             "unibet": "Unibet"}


def dec(american):
    a = float(american)
    return 1 + (a / 100 if a > 0 else 100 / -a)


def lines_for(ev, player):
    """{line: {book: {"over": (american, deeplink), "under": (...)}}} for this player's shots on goal."""
    pn = M.norm(player)
    out = {}
    for oid, odd in (ev or {}).get("odds", {}).items():
        if odd.get("statID") != STAT or odd.get("periodID") != "game" or odd.get("betTypeID") != "ou":
            continue
        if M.norm(O._sgo_player_name(ev, odd.get("playerID") or odd.get("statEntityID"))) != pn:
            continue
        side = odd.get("sideID")
        if side not in ("over", "under"):
            continue
        for book, bm in (odd.get("byBookmaker") or {}).items():
            if not isinstance(bm, dict):
                continue
            for q in [bm] + [a for a in (bm.get("altLines") or []) if isinstance(a, dict)]:
                if q.get("available", True) is False or q.get("odds") in (None, ""):
                    continue
                ln = q.get("overUnder", bm.get("overUnder") if q is bm else None)
                try:
                    ln, _ = float(ln), dec(q["odds"])
                except (TypeError, ValueError):
                    continue
                out.setdefault(ln, {}).setdefault(book, {})[side] = (q["odds"], q.get("deeplink") or bm.get("deeplink") or "")
    return out


def consensus_over(by_book):
    fair = []
    for d in by_book.values():
        o = O.implied(d["over"][0]) if "over" in d else None
        u = O.implied(d["under"][0]) if "under" in d else None
        O._fair(fair, o, u)
    return (statistics.median(fair) * 100, len(fair)) if fair else (None, 0)


def best_side(player, line, by_book, model_over):
    """Return the qualifying pick dict for this line (over or under), or None."""
    cons, n = consensus_over(by_book)
    if cons is None:
        return None
    best = None
    for side in ("over", "under"):
        fair = cons if side == "over" else 100 - cons
        model = model_over if side == "over" else 100 - model_over
        offers = [(b, d[side]) for b, d in by_book.items() if side in d]
        if not offers:
            continue
        dk = [o for o in offers if o[0] == "draftkings"]
        book, (am, link) = dk[0] if dk else max(offers, key=lambda o: dec(o[1][0]))
        imp = O.implied(am) * 100
        if LO <= imp <= HI and fair >= MIN_P and model >= MIN_P and imp <= fair + VIG_ALLOW and model >= imp - VIG_ALLOW:
            c = {"player": player, "line": line, "side": side, "fair": fair, "books": n, "model": model,
                 "book": book, "american": str(am), "implied": imp, "link": link}
            if best is None or c["fair"] > best["fair"]:
                best = c
    return best


def near_misses(ev, players, logs, games_sample=15):
    """Sides with books no-vig >= 80%, for the preview: shows how close the checks were."""
    out = []
    for name in players:
        info = logs.get(M.norm(name))
        vals = M.stat_values(info, {"stats": ["shotsTotal"]}, games_sample) if info else []
        if len(vals) < 8:
            continue
        for line, by_book in lines_for(ev, name).items():
            m = M.true_prob(vals, line, 1.0, poisson=True)
            cons, n = consensus_over(by_book)
            if not m or cons is None:
                continue
            for side in ("over", "under"):
                fair = cons if side == "over" else 100 - cons
                offers = [(b, d[side]) for b, d in by_book.items() if side in d]
                if fair < 80 or not offers:
                    continue
                dk = [o for o in offers if o[0] == "draftkings"]
                book, (am, _) = dk[0] if dk else max(offers, key=lambda o: dec(o[1][0]))
                out.append((name, side, line, fair, n, O.implied(am) * 100, book, am,
                            (m["p"] if side == "over" else 1 - m["p"]) * 100))
    return sorted(out, key=lambda x: -x[3])


def picks_for_game(ev, players, logs, games_sample=15, min_games=8):
    """players: names of the star players in this game (from the monitor's rows)."""
    out = []
    for name in players:
        info = logs.get(M.norm(name))
        vals = M.stat_values(info, {"stats": ["shotsTotal"]}, games_sample) if info else []
        if len(vals) < min_games:
            continue
        best = None
        for line, by_book in lines_for(ev, name).items():
            m = M.true_prob(vals, line, 1.0, poisson=True)
            if not m:
                continue
            c = best_side(name, line, by_book, m["p"] * 100)
            if c:
                c["hit"] = sum(1 for v in vals if (v > line) == (c["side"] == "over")) / len(vals)
                c["games"] = len(vals)
                if best is None or c["fair"] > best["fair"]:
                    best = c
        if best:
            out.append(best)
    return out


def _entry(c, lg, game, start, snapshot, rank):
    d = dec(c["american"])
    import tracker as T
    units = T.stake_units(c["fair"] - c["implied"])   # book picks pay the margin, so this is usually 0.5u
    stake = units * T.UNIT
    st = datetime.strptime(start, "%Y-%m-%d %H:%M")
    ou = "Over" if c["side"] == "over" else "Under"
    sel = f"{c['player']} {ou} {c['line']:g} Shots on Goal"
    book = BOOK_NAME.get(c["book"], c["book"].title())
    note = (f"Sportsbook API (SAFEST, shots on goal; not on Kalshi), {snapshot} before start (game "
            f"{st.strftime('%b %-d %-I:%M %p')} PT). {book} {c['american']} (implied {c['implied']:.1f}%); "
            f"books no-vig {c['fair']:.1f}% across {c['books']} book{'s' if c['books'] != 1 else ''}; model {c['model']:.1f}%; "
            f"this side hit in {round(c['hit'] * c['games'])} of last {c['games']} games. Price is "
            f"{c['implied'] - c['fair']:+.1f} pts vs no-vig fair (book margin). Stake {units:g}u (${stake:.0f}) sized by edge, wins ${stake * (d - 1):.2f}. "
            f"Auto-added; not placed.")
    key = f"sog|{game}|{start}|{M.norm(c['player'])}|{c['line']:g}|{c['side']}"
    link = c["link"] or f"https://sportsbook.draftkings.com/#{key.replace('|', '-').replace(' ', '')}"
    row = [st.strftime("%m/%d/%Y"), lg, game, "Shots on Goal", sel, ou, c["american"], "Sportsbook API",
           PROMPT_NAME, "", str(rank), "Not Placed", book, "", "", "", "Pending", "", "", note, "INDOOR", link]
    return {"key": key, "ticker": None, "side": c["side"], "kind": "SAFEST", "source": "book", "start_pt": start,
            "added": None, "result": "Pending", "row": row, "book_pct": round(c["fair"], 1), "books": c["books"],
            "grade": {"league": lg, "player": c["player"], "line": c["line"], "side": c["side"], "stat": "shotsTotal"}}


ENABLED = False   # Dec 30: user stopped shots-on-goal picks (66-8 but -0.4%: book margin eats the hit rate).
                  # Already-logged picks are still graded by settle().


def queue(q, rows, now, pick_snapshots):
    if not ENABLED:
        return 0
    have = {e["key"] for e in q}
    taken = {(e["row"][2], e["start_pt"], M.norm(e["grade"]["player"])) for e in q if e.get("source") == "book"}
    games = {}
    for r in rows:
        if r.get("league") == "NHL" and r.get("snapshot") in pick_snapshots and r.get("flag") != "PLAYER OUT":
            games.setdefault((r["game"], r["start_pt"], r["snapshot"]), set()).add(r["player"])
    n = 0
    for (game, start, snap), players in sorted(games.items(), key=lambda kv: kv[0][1]):
        players = [p for p in players if (game, start, M.norm(p)) not in taken]
        if not players:
            continue
        if not O.sgo_key():
            return 0
        ev = O.sgo_find_event(O.sgo_events("NHL", start), "NHL", game)
        if not ev:
            continue
        logs = M.player_logs(M.LEAGUES["NHL"], players)
        for c in picks_for_game(ev, players, logs):
            rank = 1 + sum(1 for e in q if e["start_pt"][:10] == start[:10])
            e = _entry(c, "NHL", game, start, snap, rank)
            if e["key"] in have:
                continue
            e["added"] = now.isoformat()
            q.append(e)
            have.add(e["key"])
            n += 1
    if n:
        M.log(f"sog: queued {n} NHL shots-on-goal picks")
    return n


def settle(q, now):
    """Grade book picks from the player's ESPN game log, 4+ hours after start."""
    due = [e for e in q if e.get("source") == "book" and e["result"] == "Pending"
           and now - datetime.strptime(e["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT) >= timedelta(hours=4)]
    if not due:
        return 0
    n = 0
    logs = M.player_logs(M.LEAGUES["NHL"], [e["grade"]["player"] for e in due])
    for e in due:
        g = e["grade"]
        info = logs.get(M.norm(g["player"])) or {}
        start = datetime.strptime(e["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
        val = None
        names = info.get("names") or []
        k = names.index(g["stat"]) if g["stat"] in names else None
        for r in info.get("rows") or []:
            try:
                gd = datetime.fromisoformat(r["date"].replace("Z", "+00:00"))
            except (KeyError, ValueError):
                continue
            if abs(gd - start) <= timedelta(hours=14) and k is not None and k < len(r["stats"]):
                try:
                    val = float(str(r["stats"][k]))
                except ValueError:
                    pass
                break
        if val is None:
            if now - start > timedelta(hours=36):
                e["result"] = "Void"   # no game-log row: did not play (most books void the bet)
            else:
                continue
        else:
            won = val > g["line"] if g["side"] == "over" else val < g["line"]
            e["result"] = "Win" if won else "Loss"
            e["row"][17] = f"{val:g}"
        e["row"][16] = e["result"]
        e["settled"] = now.isoformat()
        n += 1
    if n:
        M.log(f"sog: graded {n} shots-on-goal picks")
    return n

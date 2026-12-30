"""
Bet Tracker queue: the picks the monitor identifies, ready to copy into the Google Sheet "Bet Tracker" (Bet Log tab).

At each game's first pick snapshot (12h, with 6h/3h/1h as fallbacks) the monitor queues:
  SAFEST - every qualifying bet in the game (one per player per stat; until Dec 12 only the single best): a side priced 80-95c whose model probability is at least 85% and
           no more than 1 point below the price (Kalshi's price is usually the better estimate, so we only take
           favorites the model agrees with). Since Dec 11 the sportsbooks must agree too: the no-vig book
           consensus (odds.py) must be >= 85% and >= the price - 1, and the highest book % wins. If no book prices
           any candidate, the model-only pick is logged and labeled as such.
  EDGE   - every prop the monitor flagged EDGE (model 3-15 points above the price). Backtests show these are mostly
           model error; they are logged so the tracker can show how they actually do.
After the game, Kalshi's own market result fills in Win / Loss / Void.

Nothing here places an order. Queue: data/tracker_queue.json. Each entry's `row` is Bet Log columns A-V.
The sync into Google Sheets is done by a scheduled Claude task that reads this file; it dedupes on column V
(the Kalshi market link) and fills in column Q (Result).
"""
import json
import re
import os
from datetime import datetime, timedelta

import monitor as M
import paper as P

MIN_PRICE, MAX_PRICE, MIN_MODEL, MAX_BELOW_PRICE = 87, 91, 85, 1   # Dec 12: cap 95 -> 91 (losses were at 92-95c); Dec 24: floor 80 -> 87 (84-86c went 57-21)
BOOK_BELOW_PRICE = 0   # Dec 26: books' no-vig % must be >= the Kalshi ask (books below the ask went 97-17, -5.3%; at/above 122-6, +6.6%)
PROMPT_NAME = "Book-Backed"   # Dec 26: Bet Log "Prompt" column for picks under the 87-91c + books>=ask rules (was "Sportsbook API")
REQUIRE_BOOKS = True   # Dec 26: no model-only fallback when no book prices the game (those went 25-3, -4.7%)
UNIT = 10.0   # $ per unit of stake (Dec 12: user set 1u = $10)


def stake_units(edge):
    """Size by edge (Dec 12): edge = sportsbook no-vig % minus the price we pay, in points. None = no book line."""
    if edge is None or edge < 0:
        return 0.5
    if edge < 1:
        return 1.0
    if edge < 2:
        return 1.5
    return 2.0
PICK_SNAPSHOTS = ("12h", "6h", "3h", "1h")   # pick at the morning (12h) snapshot so picks are in the sheet by morning; later snapshots are fallbacks
LOG_EDGES = False   # Dec 11: user asked to log only the safest bet per game (edges went 54-92 on Dec 10)


def _path(root):
    return os.path.join(root, "data", "tracker_queue.json")


def load(root):
    p = _path(root)
    return json.load(open(p)) if os.path.exists(p) else []


def save(root, q):
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    json.dump(q, open(_path(root), "w"), indent=1)


def american(p):
    """p is a probability 0-1. Favorites get negative odds."""
    if p >= 0.5:
        return f"-{round(p / (1 - p) * 100)}"
    return f"+{round((1 - p) / p * 100)}"


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def sides(r):
    """Yield (side, price_c, model_pct, hit_pct) for both sides of a snapshot row that have a price and a model."""
    tp, hr = _f(r.get("true_pct")), _f(r.get("hit_rate_pct"))
    for side, ask in (("YES", _f(r.get("yes_ask_c"))), ("NO", _f(r.get("no_ask_c")))):
        if ask is None or tp is None or not 0 < ask < 100:
            continue
        m = tp if side == "YES" else 100 - tp
        h = None if hr is None else (hr if side == "YES" else 100 - hr)
        yield side, ask, m, h


def candidates(rows):
    """Every side that passes the model rule: priced MIN_PRICE-MAX_PRICE (now 87-91c), model >= 85% and no more than 1 pt below the price."""
    out = []
    for r in rows:
        if r.get("flag") in ("PLAYER OUT", "NO STATS"):
            continue
        for side, ask, m, h in sides(r):
            if MIN_PRICE <= ask <= MAX_PRICE and m >= MIN_MODEL and m >= ask - MAX_BELOW_PRICE:
                out.append((r, side, ask, m, h))
    return out


def safest(rows, books=None):
    """The game's safest bet. books: {(ticker, side): (book_pct, n_books)} from odds.book_pct.
    With sportsbook odds: only sides the books confirm (book % >= 85 and >= price), highest book % first.
    If the books price none of the candidates (or there is no odds key), fall back to the highest model %.
    Returns (row, side, ask, model, hit, book) where book is (pct, n) or None."""
    cs = candidates(rows)
    books = books or {}
    priced = [c for c in cs if (c[0]["ticker"], c[1]) in books]
    if priced:
        ok = [c + (books[(c[0]["ticker"], c[1])],) for c in priced]
        ok = [c for c in ok if c[5][0] >= MIN_MODEL and c[5][0] >= c[2] - BOOK_BELOW_PRICE]
        return max(ok, key=lambda c: (c[5][0], c[3])) if ok else None
    if REQUIRE_BOOKS:
        return None
    return (*max(cs, key=lambda c: c[3]), None) if cs else None


def qualifying(rows, books=None):
    """Every side that passes the model rule AND the sportsbook check, best line per player per stat
    (lines on the same stat win or lose together), highest book % first. Same tuple shape as safest().
    With no book prices for any candidate: just the single best model-only pick, as before."""
    cs = candidates(rows)
    books = books or {}
    if not any((c[0]["ticker"], c[1]) in books for c in cs):
        s = safest(rows, books)
        return [s] if s else []
    ok = [c + (books[(c[0]["ticker"], c[1])],) for c in cs if (c[0]["ticker"], c[1]) in books]
    ok = [c for c in ok if c[5][0] >= MIN_MODEL and c[5][0] >= c[2] - BOOK_BELOW_PRICE]
    best = {}
    for c in sorted(ok, key=lambda c: (-c[5][0], -c[3])):
        best.setdefault((c[0]["player"], c[0]["ticker"].split("-")[0]), c)
    return list(best.values())


def _entry(r, side, ask, m, h, kind, rank, book=None):
    p = ask / 100
    edge = (book[0] - ask) if book else None
    units = stake_units(edge)
    c = max(1, int(units * UNIT // p))
    while c > 1 and c * p + P.fee(c, p) > units * UNIT:
        c -= 1
    stake = round(c * p, 2)
    fee = P.fee(c, p)
    win = c * (1 - p) - fee
    stat = r["prop"].split(" ", 1)[1].title() if " " in r["prop"] else r["prop"]
    if side == "YES":
        sel, ou = f"{r['player']} {r['prop'].split(' ', 1)[0]} {stat}", "Over"
    else:
        sel, ou = f"{r['player']} Under {r['line']} {stat} (No on {r['prop'].split(' ', 1)[0]})", "Under"
    st = datetime.strptime(r["start_pt"], "%Y-%m-%d %H:%M")
    games = r.get("games_used") or "?"
    hits = "" if h is None else f"; this side hit in {round(h / 100 * float(games)) if games != '?' else '?'} of last {games} games"
    if kind == "SAFEST" and book:
        why = (f"Sportsbooks agree: {book[0]:.1f}% no-vig across {book[1]} book{'s' if book[1] != 1 else ''} "
               f"({book[0] - ask:+.1f} pts vs Kalshi). Safest bet in the game.")
    elif kind == "SAFEST":
        why = "No sportsbook line found for this prop; model-only pick. Safest bet in the game: favorite the model agrees with."
    else:
        why = None
    why = why or ("Safest bet in the game: favorite the model agrees with." if kind == "SAFEST"
           else "Model EDGE flag. Backtests show most model edges are model error, so treat as a test.")
    note = (f"Kalshi API monitor ({kind}), {r['snapshot']} before start (game {st.strftime('%b %-d %-I:%M %p')} PT). "
            f"{side} ask {ask:.0f}¢ (implied {ask:.0f}%); model {m:.1f}%{hits}. Edge {m - ask:+.1f} pts. {why} "
            f"Stake {units:g}u (${units * UNIT:.0f}) sized by edge "
            f"({'no book line' if edge is None else f'books {edge:+.1f} pts vs price'}): {c} contracts, ${stake:.2f} + "
            f"${fee:.2f} fee, wins ${win:.2f}. Auto-added; not placed."
            + (f" Role: {r['role']} (tracked only)." if r.get("role") else "")
            + (f" Note: {r['back']} (tracked only)." if r.get("back") else ""))
    weather = r.get("weather") or ""
    weather = "INDOOR" if weather.lower() in ("indoor", "") and r["league"] != "NFL" else weather
    link = f"https://kalshi.com/markets/{r['ticker'].split('-')[0].lower()}#{r['ticker']}-{side}"
    row = [st.strftime("%m/%d/%Y"), r["league"], r["game"], stat, sel, ou, american(p), "Kalshi API", PROMPT_NAME,
           "", str(rank), "Not Placed", "Kalshi", "", "", "", "Pending", "", "", note, weather, link]
    return {"key": f"{r['ticker']}|{side}", "ticker": r["ticker"], "side": side, "kind": kind,
            "start_pt": r["start_pt"], "added": None, "result": "Pending", "row": row}


def odds_lookup(lg, game, start, cands):
    try:
        import odds
        return odds.book_pct(lg, game, start, cands)
    except Exception as ex:   # sportsbook odds are a cross-check; never let them stop the tracker
        M.log(f"tracker: odds lookup failed for {game}: {ex}")
        return {}


def queue(q, rows, now):
    """rows: this run's snapshot rows. Queues picks from games that just took their 1h snapshot."""
    have = {e["key"] for e in q}
    by_game = {}
    for r in rows:
        if r.get("snapshot") in PICK_SNAPSHOTS:
            by_game.setdefault((r["league"], r["game"], r["start_pt"]), []).append(r)
    n = 0
    for (lg, game, start), rs in sorted(by_game.items(), key=lambda kv: kv[0][2]):
        picks = []
        # Every qualifying bet in the game (Dec 12: user asked for multiple per game, not one). Rechecked at each
        # pick snapshot so bets that qualify later are added; one bet per player per stat per game.
        taken = {(e["ticker"].split("-")[0], e["ticker"].split("-")[2]) for e in q   # (stat series, player code)
                 if e["kind"] == "SAFEST" and e["start_pt"] == start and e["row"][2] == game}
        cs = [c for c in candidates(rs) if (c[0]["ticker"].split("-")[0], c[0]["ticker"].split("-")[2]) not in taken]
        if cs:
            books = odds_lookup(lg, game, start, [(c[0], c[1]) for c in cs])
            got = qualifying([c[0] for c in cs], books)
            if not any(b for *_, b in got) and taken:
                got = []   # model-only fallback is for games with no pick at all
            picks += [(*g, "SAFEST") for g in got]
        for r in (rs if LOG_EDGES else []):
            if r.get("flag") == "EDGE":
                side = "YES" if (r.get("best_side") or "").startswith("YES") else "NO"
                for sd, ask, m, h in sides(r):
                    if sd == side:
                        picks.append((r, sd, ask, m, h, None, "EDGE"))
        day = start[:10]
        for r, side, ask, m, h, book, kind in picks:
            key = f"{r['ticker']}|{side}"
            if key in have:
                continue
            rank = 1 + sum(1 for e in q if e["start_pt"][:10] == day)
            e = _entry(r, side, ask, m, h, kind, rank, book)
            if book:
                e["book_pct"], e["books"] = round(book[0], 1), book[1]
            e["added"] = now.isoformat()
            q.append(e)
            have.add(key)
            n += 1
    if n:
        M.log(f"tracker: queued {n} picks for the Bet Tracker")
    return n


def settle(q, now):
    due = []
    for e in q:
        if e["result"] != "Pending" or e.get("source") == "book":   # sportsbook picks are graded by sog.py
            continue
        st = datetime.strptime(e["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
        if now - st >= timedelta(hours=3):
            due.append(e)
    if not due:
        return 0
    res = M.get_many([f"{M.KALSHI}/markets/{e['ticker']}" for e in due], workers=6)
    n = 0
    for e, j in zip(due, res):
        m = (j or {}).get("market") or {}
        r = m.get("result")
        if r in ("yes", "no"):
            e["result"] = "Win" if r == e["side"].lower() else "Loss"
        elif m.get("status") in ("settled", "finalized") or now - datetime.fromisoformat(e["added"]) > timedelta(days=4):
            e["result"] = "Void"
        else:
            continue
        e["row"][16] = e["result"]
        e["settled"] = now.isoformat()
        n += 1
    if n:
        M.log(f"tracker: graded {n} picks")
    return n


ACTUAL_MAX_TRIES = 6     # monitor runs to keep looking for a box-score line before giving up
ACTUAL_PER_RUN = 400     # cap ESPN lookups per run (the first run backfills older picks)


def _player(sel):
    m = re.match(r"^(.*?) (?:Under |Over )?\d", sel or "")
    return m.group(1) if m else None


def fill_actuals(q, now):
    """Write the player's real stat (from his ESPN game log) into column R of graded Kalshi picks.
    Kalshi's settlement only says win/loss; this adds the number, e.g. '4' rebounds against a 2+ line."""
    due = [e for e in q if e.get("ticker") and e["result"] in ("Win", "Loss") and not e["row"][17]
           and e.get("actual_tries", 0) < ACTUAL_MAX_TRIES]
    due = sorted(due, key=lambda e: e["start_pt"], reverse=True)[:ACTUAL_PER_RUN]   # newest picks first
    n = 0
    for lg in sorted({e["row"][1] for e in due}):
        L = M.LEAGUES.get(lg)
        es = [e for e in due if e["row"][1] == lg and _player(e["row"][4])]
        if not L or not es:
            continue
        try:
            logs = M.player_logs(L, sorted({_player(e["row"][4]) for e in es}))
        except Exception as ex:   # box scores are a nice-to-have; never block grading
            M.log(f"tracker: actual-stat lookup failed for {lg}: {ex}")
            continue
        for e in es:
            e["actual_tries"] = e.get("actual_tries", 0) + 1
            info = logs.get(M.norm(_player(e["row"][4]))) or {}
            pd = M.prop_def(L, e["row"][3])
            if not pd or not info.get("rows"):
                continue
            start = datetime.strptime(e["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
            for k, r in enumerate(info["rows"]):
                try:
                    gd = datetime.fromisoformat(r["date"].replace("Z", "+00:00"))
                except (KeyError, ValueError):
                    continue
                if abs(gd - start) <= timedelta(hours=14):
                    vals = M.stat_values({"names": info["names"], "rows": [r]}, pd, 1)
                    if vals:
                        e["row"][17] = f"{vals[0]:g}"
                        e["actual"] = vals[0]
                        n += 1
                    break
    if n:
        M.log(f"tracker: filled {n} actual stats")
    return n


CLOSE_MAX_TRIES = 6
CLOSE_PER_RUN = 150


def close_price(ticker, side, start):
    """Price to buy our side in the last minutes before start (1-minute candles, hourly as fallback), in cents."""
    import urllib.parse
    ts = int(start.timestamp())
    series = ticker.split("-")[0]
    for period, back in ((1, 45 * 60), (60, 3 * 3600)):
        q = urllib.parse.urlencode({"start_ts": ts - back, "end_ts": ts, "period_interval": period})
        j = M.get_json(f"{M.KALSHI}/series/{series}/markets/{ticker}/candlesticks?{q}")
        if not j or not j.get("candlesticks"):
            j = M.get_json(f"{M.KALSHI}/historical/markets/{ticker}/candlesticks?{q}")
        for c in reversed([c for c in (j or {}).get("candlesticks", []) if c.get("end_period_ts", 0) <= ts]):
            b = (c.get("yes_bid") or {}).get("close_dollars", (c.get("yes_bid") or {}).get("close"))
            a = (c.get("yes_ask") or {}).get("close_dollars", (c.get("yes_ask") or {}).get("close"))
            try:
                a, b = float(a), float(b)
            except (TypeError, ValueError):
                continue
            if 0 < a <= 1 and 0 <= b < 1 and a > b:
                return round(100 * (a if side == "YES" else 1 - b))
    return None


def fill_close(q, now):
    """Closing-line check: the Kalshi price of our side at game time vs the price we picked at.
    Adds 'Price at game time: 91¢ (+3¢ vs pick).' to the pick's note (column T)."""
    due = [e for e in q if e.get("ticker") and "close_c" not in e and e.get("close_tries", 0) < CLOSE_MAX_TRIES
           and now - datetime.strptime(e["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT) >= timedelta(minutes=10)]
    due = sorted(due, key=lambda e: e["start_pt"], reverse=True)[:CLOSE_PER_RUN]
    n = 0
    for e in due:
        e["close_tries"] = e.get("close_tries", 0) + 1
        m = re.search(r"(YES|NO) ask (\d+)", e["row"][19])
        if not m:
            continue
        start = datetime.strptime(e["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
        try:
            c = close_price(e["ticker"], e["side"], start)
        except Exception as ex:   # never block grading
            M.log(f"tracker: close price failed for {e['ticker']}: {ex}")
            continue
        if c is None:
            continue
        move = c - int(m.group(2))
        e["close_c"], e["clv"] = c, move
        if "Price at game time" not in e["row"][19]:
            e["row"][19] += f" Price at game time: {c}¢ ({move:+d}¢ vs pick)."
        n += 1
    if n:
        M.log(f"tracker: recorded {n} game-time prices")
    return n


def preview_md(rows, path, now):
    """Manual preview: the safest pick per game for the upcoming slate, with each candidate's sportsbook check."""
    by_game = {}
    for r in rows:
        by_game.setdefault((r["league"], r["game"], r["start_pt"]), []).append(r)
    out = [f"# Safest picks preview ({now.astimezone(M.PT).strftime('%b %-d %-I:%M %p')} PT)", "",
           "Rule: Kalshi side priced 87-91c, model >= 85% and >= price - 1, and the sportsbooks' no-vig % >= 85 and "
           ">= the price (no book line, no pick). Every qualifying bet is a pick, best line per player per stat. Prices move; the morning run makes the official picks.", ""]
    picks = []
    for (lg, game, start), rs in sorted(by_game.items(), key=lambda kv: kv[0][2]):
        cs = candidates(rs)
        books = odds_lookup(lg, game, start, [(c[0], c[1]) for c in cs]) if cs else {}
        got = qualifying(rs, books)
        out.append(f"## {lg} {game} ({start[5:]} PT)")
        if not cs:
            out += ["No candidate (nothing priced 87-91c that the model agrees with).", ""]
            continue
        for r, side, ask, m, h in sorted(cs, key=lambda c: -c[3]):
            b = books.get((r["ticker"], side))
            sel = f"{r['player']} {r['prop']}" if side == "YES" else f"{r['player']} under {r['line']} ({r['prop']} NO)"
            bt = f"books {b[0]:.1f}% ({b[1]})" if b else "no book line"
            ok = b and b[0] >= MIN_MODEL and b[0] >= ask - BOOK_BELOW_PRICE
            mark = "PICK" if any(g[0] is r and g[1] == side for g in got) else ("pass, same player/stat" if ok else ("reject" if b else "-"))
            out.append(f"- {mark}: {sel}, {side} {ask:.0f}c, model {m:.1f}%, {bt}")
        picks += [(lg, game, start, g) for g in got]
        out.append("")
    out[4:4] = ["## Picks", ""] + [
        f"- {lg} {game} {start[11:]} PT: {s[0]['player']} {s[0]['prop'] if s[1] == 'YES' else f"under {s[0]['line']} ({s[0]['prop']} NO)"}"
        f" at {s[2]:.0f}c, model {s[3]:.1f}%, " + (f"books {s[5][0]:.1f}% ({s[5][1]} books)" if s[5] else "no book line (model only)")
        for lg, game, start, s in picks] + [""]
    try:   # NHL shots on goal: sportsbook-only picks (Kalshi has no such markets); off since Dec 30
        import sog as S
        if not S.ENABLED:
            open(path, "w").write("\n".join(out))
            return picks
        import odds as O
        import sog as S
        games = {}
        for r in rows:
            if r["league"] == "NHL" and r.get("flag") != "PLAYER OUT":
                games.setdefault((r["game"], r["start_pt"]), set()).add(r["player"])
        sl = ["## NHL shots on goal (sportsbook only)", ""]
        for (game, start), players in sorted(games.items(), key=lambda kv: kv[0][1]):
            ev = O.sgo_find_event(O.sgo_events("NHL", start), "NHL", game) if O.sgo_key() else None
            if not ev:
                continue
            logs = M.player_logs(M.LEAGUES["NHL"], sorted(players))
            for nm, sd, ln, fair, n, imp, bk, am, mdl in S.near_misses(ev, sorted(players), logs)[:8]:
                sl.append(f"  - checked: {game} {nm} {sd} {ln:g}: {S.BOOK_NAME.get(bk, bk)} {am} ({imp:.1f}%), "
                          f"no-vig {fair:.1f}% ({n}), model {mdl:.1f}%")
            for c in S.picks_for_game(ev, sorted(players), logs):
                sl.append(f"- NHL {game} {start[11:]} PT: {c['player']} {c['side']} {c['line']:g} shots at "
                          f"{S.BOOK_NAME.get(c['book'], c['book'])} {c['american']} ({c['implied']:.1f}%), books no-vig "
                          f"{c['fair']:.1f}% ({c['books']}), model {c['model']:.1f}%")
        if len(sl) == 2:
            sl.append("No shots-on-goal bet passed the checks.")
        out[4:4] = sl + [""]
    except Exception as ex:
        M.log(f"preview: shots on goal failed: {ex}")
    open(path, "w").write("\n".join(out))
    return picks

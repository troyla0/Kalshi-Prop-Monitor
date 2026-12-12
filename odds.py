"""
Sportsbook player-prop odds (The Odds API, https://the-odds-api.com) used to corroborate Kalshi picks.

For a Kalshi prop "N+" (line N-0.5) we look up each US book's Over/Under at the same line (main and alternate
markets), remove the vig, and take the median across books as the "book %". The safest-pick rule then only takes
a Kalshi side when the books agree it is at least as likely as Kalshi's price says (see tracker.py).

Needs the ODDS_API_KEY secret. Without it every lookup returns None and picks fall back to the model-only rule.
Credits: The Odds API charges (markets returned x regions) per event call. We call only for games we are about to
pick, only for the stats of the candidate props, once per game per run. The events list call is free.
"""
import json
import os
import re
import statistics
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import monitor as M

BASE = "https://api.the-odds-api.com/v4"
SPORT = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}
# Kalshi series -> Odds API markets. "yes" markets are Yes/No (anytime scorer): Yes = over 0.5.
MARKETS = {
    "KXNBAPTS": ["player_points", "player_points_alternate"],
    "KXNBAREB": ["player_rebounds", "player_rebounds_alternate"],
    "KXNBAAST": ["player_assists", "player_assists_alternate"],
    "KXNBA3PT": ["player_threes", "player_threes_alternate"],
    "KXNHLPTS": ["player_points", "player_points_alternate"],
    "KXNHLGOAL": ["player_goals", "player_goals_alternate"],
    "KXNHLANYGOAL": ["player_goal_scorer_anytime", "player_goals"],
    "KXNHLAST": ["player_assists", "player_assists_alternate"],
    "KXNFLPASSYDS": ["player_pass_yds", "player_pass_yds_alternate"],
    "KXNFLPASSTDS": ["player_pass_tds", "player_pass_tds_alternate"],
    "KXNFLRSHYDS": ["player_rush_yds", "player_rush_yds_alternate"],
    "KXNFLRECYDS": ["player_reception_yds", "player_reception_yds_alternate"],
    "KXNFLREC": ["player_receptions", "player_receptions_alternate"],
    "KXNFLANYTD": ["player_anytime_td"],
}
YESNO = {"player_goal_scorer_anytime", "player_anytime_td"}
ONE_SIDED_VIG = 1.05   # an Over with no Under at that book: assume ~5% margin on that side

_events, _odds, _nick = {}, {}, {}
credits = {"used": 0, "remaining": None}


def key():
    return os.environ.get("ODDS_API_KEY", "").strip()


def _get(path, **params):
    params["apiKey"] = key()
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=M.UA), timeout=25) as r:
            used, rem = r.headers.get("x-requests-last"), r.headers.get("x-requests-remaining")
            if used:
                credits["used"] += int(float(used))
            if rem:
                credits["remaining"] = int(float(rem))
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        M.log(f"odds api: HTTP {e.code} for {path}")
    except Exception as e:
        M.log(f"odds api: {path} failed: {e}")
    return None


def implied(american):
    a = float(american)
    return 100 / (a + 100) if a > 0 else -a / (-a + 100)


def nicknames(lg):
    """ESPN abbreviation -> team nickname ('BOS' -> 'celtics'), to match The Odds API's full team names."""
    if lg not in _nick:
        L = M.LEAGUES[lg]
        j = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/{L['sport']}/{L['league']}/teams") or {}
        out = {}
        for sp in j.get("sports", []):
            for lgx in sp.get("leagues", []):
                for t in lgx.get("teams", []):
                    t = t.get("team", t)
                    if t.get("abbreviation") and t.get("name"):
                        out[t["abbreviation"]] = M.norm(t["name"])
        _nick[lg] = out
    return _nick[lg]


def _team_ok(code, full, lg):
    nick = nicknames(lg).get(code) or next((nicknames(lg).get(a) for a in M.TEAM_ALIASES.get(code, []) if nicknames(lg).get(a)), None)
    return bool(nick) and M.norm(full).endswith(nick)


def find_event(lg, game, start_pt):
    """game 'SA @ BOS', start_pt '2026-12-11 17:00' -> Odds API event id."""
    if lg not in _events:
        _events[lg] = _get(f"/sports/{SPORT[lg]}/events") or []
    away, home = [s.strip() for s in game.split("@")]
    st = datetime.strptime(start_pt, "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
    for e in _events[lg]:
        try:
            ct = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if abs(ct - st) <= timedelta(hours=3) and _team_ok(home, e.get("home_team", ""), lg) and _team_ok(away, e.get("away_team", ""), lg):
            return e["id"]
    return None


def event_odds(lg, event_id, series):
    markets = sorted({mk for s in series for mk in MARKETS.get(s, [])})
    if not markets:
        return None
    k = (event_id, tuple(markets))
    if k not in _odds:
        _odds[k] = _get(f"/sports/{SPORT[lg]}/events/{event_id}/odds", regions="us", markets=",".join(markets),
                        oddsFormat="american")
    return _odds[k]


def book_over_pct(data, series, player, line):
    """Median no-vig probability across books that the player goes OVER `line` (i.e. Kalshi YES). (pct, n_books)."""
    want = set(MARKETS.get(series, []))
    pn = M.norm(player)
    fair = []
    for bk in (data or {}).get("bookmakers", []):
        over = under = None
        for mk in bk.get("markets", []):
            if mk.get("key") not in want:
                continue
            yesno = mk["key"] in YESNO
            for o in mk.get("outcomes", []):
                if M.norm(o.get("description")) != pn:
                    continue
                name = (o.get("name") or "").lower()
                pt = 0.5 if yesno else o.get("point")
                if pt is None or abs(float(pt) - float(line)) > 1e-6:
                    continue
                p = implied(o["price"])
                if name in ("over", "yes"):
                    over = p if over is None else max(over, p)
                elif name in ("under", "no"):
                    under = p if under is None else max(under, p)
        if over is not None and under is not None:
            fair.append(over / (over + under))
        elif over is not None:
            fair.append(over / ONE_SIDED_VIG)
        elif under is not None:
            fair.append(1 - under / ONE_SIDED_VIG)
    if not fair:
        return None, 0
    return statistics.median(fair) * 100, len(fair)


def book_pct(lg, game, start_pt, candidates):
    """candidates: [(row, side)]. Returns {(ticker, side): (pct for that side, n_books)} for those the books price.
    Empty dict when there's no API key or no event match."""
    if not key() or not candidates:
        return {}
    eid = find_event(lg, game, start_pt)
    if not eid:
        M.log(f"odds api: no event for {lg} {game} {start_pt}")
        return {}
    series = {r["ticker"].split("-")[0] for r, _ in candidates}
    data = event_odds(lg, eid, series)
    out = {}
    for r, side in candidates:
        p, n = book_over_pct(data, r["ticker"].split("-")[0], r["player"], r["line"])
        if p is not None:
            out[(r["ticker"], side)] = (p if side == "YES" else 100 - p, n)
    return out

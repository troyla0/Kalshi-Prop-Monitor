#!/usr/bin/env python3
"""
Kalshi star player prop edge monitor.

Runs on GitHub Actions on a schedule (see .github/workflows/monitor.yml). Standard library only.

Every run:
  1. Finds open NFL / NBA player prop markets on Kalshi (public market data, no API key).
  2. Finds each game's start time (ESPN scoreboard).
  3. When a game reaches roughly 12h, 6h, 3h and 1h before start, snapshots every prop:
       implied %  = Kalshi YES ask (a 42c contract = 42%). American odds are shown too;
                    for plus odds, 100/(odds+100)*100 gives back the same %.
       true %     = historical hit rate on that line, adjusted for the opponent's defense,
                    weather at outdoor NFL games, and injuries.
       edge       = true % - implied %, for YES (over) and NO (under).
  4. Compares with the previous snapshot of the same market and logs line moves.

Outputs (committed back to the repo by the workflow):
  EDGES.md             current flagged edges for games that have not started
  MOVES.md             recent line moves
  data/snapshots.csv   every snapshot row
  data/moves.csv       every logged move
  state.json           which windows were already taken, last implied % per market

Monitoring only. This script never places orders.
"""
import argparse
import csv
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
PT = ZoneInfo("America/Los_Angeles")
ET = ZoneInfo("America/New_York")
UA = {"User-Agent": "prop-monitor/1.0", "Accept": "application/json"}

LEAGUES = {
    "NFL": {
        "sport": "football", "league": "nfl", "prefix": "KXNFL", "outdoor": True, "teammate_bump": 0.04,
        "props": [
            (r"passing yards", ["passingYards"], "pass", False),
            (r"passing (touchdowns?|tds?)", ["passingTouchdowns"], "passtd", True),
            (r"rushing yards", ["rushingYards"], "rush", False),
            (r"receiving yards", ["receivingYards"], "rec", False),
            (r"receptions", ["receptions"], "rec", False),
            (r"touchdown|\btds?\b", ["rushingTouchdowns", "receivingTouchdowns"], "td", True),
        ],
    },
    "NHL": {
        "sport": "hockey", "league": "nhl", "prefix": "KXNHL", "outdoor": False, "teammate_bump": 0.04,
        "props": [
            (r"assist", ["assists"], "reg", True),
            (r"goal", ["goals"], "reg", True),
            (r"point", ["points"], "reg", True),
        ],
    },
    "NBA": {
        "sport": "basketball", "league": "nba", "prefix": "KXNBA", "outdoor": False, "teammate_bump": 0.05,
        "props": [
            (r"three|3-?pointers?|3pt|threes", ["threePointFieldGoalsMade"], "reg", False),
            (r"rebounds", ["totalRebounds"], "reg", False),
            (r"assists", ["assists"], "reg", False),
            (r"points", ["points"], "reg", False),
        ],
    },
}

TEAM_ALIASES = {
    "WSH": ["WAS"], "WAS": ["WSH"], "JAX": ["JAC"], "LAR": ["LA"], "GS": ["GSW"], "NY": ["NYK"], "SA": ["SAS"],
    "NO": ["NOP", "NOR"], "UTAH": ["UTA"], "PHX": ["PHO"], "BKN": ["BRK"], "LV": ["LVR"], "NE": ["NWE"],
    "KC": ["KAN"], "SF": ["SFO"], "TB": ["TAM"], "GB": ["GNB"],
}

SNAP_COLS = [
    "run_time_pt", "league", "game", "start_pt", "hrs_to_start", "snapshot", "player", "team", "opp",
    "prop", "line", "yes_bid_c", "yes_ask_c", "no_ask_c", "last_c", "volume",
    "implied_pct", "american_odds", "games_used", "hit_rate_pct", "avg", "adj_avg",
    "defense_factor", "proj_avg", "def_vs_pos", "vacated_pct", "weather", "weather_factor", "injury_status", "star_teammates_out",
    "model_raw_pct", "true_pct", "edge_yes", "edge_no", "best_side", "flag", "move_vs_prev", "prev_snapshot", "ticker",
]
MOVE_COLS = ["run_time_pt", "league", "game", "start_pt", "player", "prop", "from", "to",
             "implied_before", "implied_now", "move_pts", "true_pct_now", "read", "ticker"]


# ------------------------------------------------------------------------------------------------
# HTTP
# ------------------------------------------------------------------------------------------------

_cache = {}


def get_json(url, retries=2):
    if url in _cache:
        return _cache[url]
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=25) as r:
                data = json.loads(r.read().decode("utf-8"))
                _cache[url] = data
                return data
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            log(f"HTTP {e.code} for {url}")
            return None
        except Exception as e:  # network hiccup
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            log(f"fetch failed for {url}: {e}")
            return None


def get_many(urls, workers=8):
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(get_json, urls))


def log(msg):
    print(f"[{datetime.now(PT):%Y-%m-%d %H:%M}] {msg}", flush=True)


# ------------------------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------------------------

def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\s+(jr|sr|ii|iii|iv)$", "", s.strip())
    return s.replace(" ", "")


def fmt_pt(dt):
    return dt.astimezone(PT).strftime("%Y-%m-%d %H:%M")


def american(p):
    """Probability (0-1) -> American odds string. For plus odds, 100/(odds+100)*100 returns p as %."""
    if not (0 < p < 1):
        return ""
    return f"+{round(100 * (1 - p) / p)}" if p < 0.5 else f"-{round(100 * p / (1 - p))}"


def implied_from_american(odds):
    """The user's formula for positive odds; the standard one for negative odds. Returns %."""
    return 100 / (odds + 100) * 100 if odds > 0 else -odds / (-odds + 100) * 100


def r1(x):
    return None if x is None else round(x, 1)


def same_team(a, b):
    if not a or not b:
        return False
    return a == b or b in TEAM_ALIASES.get(a, []) or a in TEAM_ALIASES.get(b, [])


# ------------------------------------------------------------------------------------------------
# Probability model
# ------------------------------------------------------------------------------------------------

def norm_cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def poisson_cdf(k, lam):
    term, total = math.exp(-lam), 0.0
    for i in range(int(k) + 1):
        if i:
            term *= lam / i
        total += term
    return min(1.0, total)


def true_prob(vals, line, adj, poisson=False):
    """
    vals: recent game values (newest first). line: Kalshi floor strike (YES if stat > line).
    adj: matchup x weather x teammate multiplier on the player's average.
    true p = 50% smoothed hit rate on adjusted history + 50% distribution model around the adjusted average.
    """
    if not vals or len(vals) < 3 or line is None:
        return None
    n = len(vals)
    mean = sum(vals) / n
    adj_mean = mean * adj
    hits = sum(1 for v in vals if v > line)
    adj_hits = sum(1 for v in vals if v * adj > line)
    hit_smoothed = (adj_hits + 1) / (n + 2)
    if poisson:
        p_model = 1 - poisson_cdf(math.floor(line), max(adj_mean, 0.01))
    else:
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / max(n - 1, 1))
        sd = max(sd * adj, 0.25 * max(adj_mean, 1), 1)
        p_model = 1 - norm_cdf((line - adj_mean) / sd)
    p = min(0.99, max(0.01, 0.5 * hit_smoothed + 0.5 * p_model))
    return {"p": p, "hit": hits / n, "mean": mean, "adj_mean": adj_mean}


# ------------------------------------------------------------------------------------------------
# Kalshi
# ------------------------------------------------------------------------------------------------

def prop_def(L, text):
    for pat, stats, kind, poisson in L["props"]:
        if re.search(pat, text or "", re.I):
            return {"stats": stats, "kind": kind, "poisson": poisson}
    return None


# Standard single-game over/under player prop series on Kalshi (checked Dec 2026).
DEFAULT_SERIES = {
    "NFL": ["KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLRSHYDS", "KXNFLRECYDS", "KXNFLREC", "KXNFLANYTD"],
    "NBA": ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"],
    "NHL": ["KXNHLPTS", "KXNHLGOAL", "KXNHLANYGOAL", "KXNHLAST"],
}


def prop_series(lg, cfg):
    wanted = [s.strip() for s in (cfg.get("series_override", {}).get(lg) or DEFAULT_SERIES[lg]) if s.strip()]
    data = get_json(f"{KALSHI}/series?category=Sports") or {}
    titles = {s.get("ticker"): s.get("title", "") for s in data.get("series", [])}
    out = [(t, titles.get(t, "")) for t in wanted if t in titles or not titles]
    log(f"{lg} prop series: {', '.join(t for t, _ in out) or 'none'}")
    return out


def open_markets(lg, cfg):
    L = LEAGUES[lg]
    out = []
    for ticker, title in prop_series(lg, cfg):
        cursor = ""
        for _ in range(10):
            q = {"series_ticker": ticker, "status": "open", "limit": 1000}
            if cursor:
                q["cursor"] = cursor
            d = get_json(f"{KALSHI}/markets?{urllib.parse.urlencode(q)}") or {}
            if not cursor and d.get("markets") and os.environ.get("DEBUG"):
                for m in d["markets"][:2]:
                    log(f"  sample {ticker}: {m.get('event_ticker')} | {m.get('title')} | {m.get('yes_sub_title')} | strike {m.get('floor_strike')} | ask {m.get('yes_ask_dollars')}")
            for m in d.get("markets", []):
                pd = prop_def(L, f"{m.get('yes_sub_title', '')} {m.get('title', '')}") or prop_def(L, title)
                if pd:
                    out.append({"m": m, "series": ticker, "def": pd})
            cursor = d.get("cursor") or ""
            if not cursor:
                break
    return out


def parse_market(m):
    """'Josh Cuevas: 50+ receiving yards', floor_strike 49.5,
    ticker KXNFLRECYDS-26OCT25CINBAL-BALJCUEVAS85-50 -> player, prop text, line, team code."""
    text = m.get("title") or m.get("yes_sub_title") or ""
    name, prop = "", text
    if ":" in text:
        name, prop = [x.strip() for x in text.split(":", 1)]
    elif m.get("yes_sub_title"):
        mm = re.match(r"^(.*?)\s+(\d+(\.\d+)?\+.*)$", m["yes_sub_title"])
        if mm:
            name, prop = mm.group(1).strip(), mm.group(2)
    if not name and m.get("floor_strike") is not None:
        # e.g. anytime goalscorer markets titled just "Connor McDavid" or "Connor McDavid to score"
        cand = re.sub(r"\s*(to score.*|anytime.*|scores?.*|goal.*|\?)$", "", (m.get("yes_sub_title") or text).strip(), flags=re.I)
        if cand and len(cand.split()) >= 2 and not re.search(r"\d", cand):
            name, prop = cand, prop if prop != text else "1+ goals"
    if not name:
        return None
    line = m.get("floor_strike")
    line = float(line) if line is not None else None
    if line is None:
        t = re.search(r"(\d+(\.\d+)?)\s*\+", prop)
        if t:
            line = float(t.group(1)) - 0.5
    if line is None and re.search(r"touchdown|\btd\b", prop, re.I):
        line = 0.5
    if line is None:
        return None
    parts = (m.get("ticker") or "").split("-")
    return {"player": name, "prop": prop, "line": line, "code": parts[2] if len(parts) >= 3 else "", "team_code": ""}


def resolve_team(code, game):
    """Player segment 'BALJCUEVAS85' starts with the team abbreviation; pick the game team it starts with."""
    best = ""
    for t in (game["home"], game["away"]):
        for a in [t] + TEAM_ALIASES.get(t, []):
            if code.startswith(a) and len(a) > len(best):
                best = t
    return best


def price(m, field):
    d = m.get(f"{field}_dollars")
    if d not in (None, ""):
        return float(d)
    if m.get(field) is not None:
        return float(m[field]) / 100
    return None


# ------------------------------------------------------------------------------------------------
# ESPN: schedule, players, defense, injuries
# ------------------------------------------------------------------------------------------------

def espn_games(L, now):
    days = [(now + timedelta(days=i)).astimezone(ET).strftime("%Y%m%d") for i in range(-1, 3)]
    pages = get_many([f"https://site.api.espn.com/apis/site/v2/sports/{L['sport']}/{L['league']}/scoreboard?dates={d}" for d in days])
    events = {e["id"]: e for j in pages if j for e in j.get("events", [])}
    games = []
    for e in events.values():
        c = (e.get("competitions") or [{}])[0]
        home = away = ""
        for t in c.get("competitors", []):
            if t.get("homeAway") == "home":
                home = t["team"]["abbreviation"]
            else:
                away = t["team"]["abbreviation"]
        start = datetime.fromisoformat(e["date"].replace("Z", "+00:00"))
        v = c.get("venue") or {}
        games.append({
            "id": e["id"], "name": f"{away} @ {home}", "start": start, "home": home, "away": away,
            "et_date": start.astimezone(ET).strftime("%y%b%d").upper(),
            "indoor": bool(v.get("indoor")), "city": (v.get("address") or {}).get("city", ""),
            "state": (v.get("address") or {}).get("state", ""),
        })
    return games


def match_game(event_ticker, games):
    """'KXNFLRECYDS-26OCT25CINBAL' -> the ESPN game on 26OCT25 with CIN and BAL."""
    seg = (event_ticker or "").split("-")
    if len(seg) < 2:
        return None
    m = re.match(r"^(\d{2}[A-Z]{3}\d{2})(?:\d{4})?([A-Z]+)$", seg[1])
    if not m:
        return None
    date, teams = m.groups()
    try:
        d0 = datetime.strptime(date, "%y%b%d")
    except ValueError:
        return None
    best = None
    for g in games:
        try:
            gap = abs((datetime.strptime(g["et_date"], "%y%b%d") - d0).days)
        except ValueError:
            continue
        if gap > 1:   # allow a 1-day slip (late games / time zones); prefer the exact date
            continue
        aa = [g["away"]] + TEAM_ALIASES.get(g["away"], [])
        hh = [g["home"]] + TEAM_ALIASES.get(g["home"], [])
        if any(teams in (a + h, h + a) for a in aa for h in hh):
            if best is None or gap < best[0]:
                best = (gap, g)
    return best[1] if best else None


def parse_gamelog(j):
    if not j:
        return {"names": [], "rows": [], "season": None}
    names = j.get("names") or []
    ev = j.get("events") or {}
    season = None
    for f in j.get("filters") or []:
        if f.get("name") == "season" and f.get("value"):
            try:
                season = int(f["value"])
            except ValueError:
                pass
    rows, seen = [], set()
    for st in j.get("seasonTypes") or []:
        if re.search(r"pre\s*season", st.get("displayName", ""), re.I):
            continue
        for cat in st.get("categories") or []:
            for e in cat.get("events") or []:
                eid = e.get("eventId")
                if not e.get("stats") or eid in seen:
                    continue
                seen.add(eid)
                rows.append({"date": (ev.get(eid) or {}).get("gameDate", ""), "stats": e["stats"]})
    rows.sort(key=lambda r: r["date"], reverse=True)
    return {"names": names, "rows": rows, "season": season}


def player_logs(L, names):
    """{norm name: {id, team, names, rows}}"""
    names = list(dict.fromkeys(names))
    search = get_many([
        "https://site.web.api.espn.com/apis/common/v3/search?" +
        urllib.parse.urlencode({"type": "player", "limit": 10, "query": n}) for n in names])
    ids = {}
    for n, j in zip(names, search):
        items = [it for it in (j or {}).get("items", [])
                 if it.get("type") == "player" and L["league"] in (it.get("league"), it.get("defaultLeagueSlug"))]
        exact = [it for it in items if norm(it.get("displayName")) == norm(n)]
        pick = (exact or items or [None])[0]
        if pick:
            tr = (pick.get("teamRelationships") or [{}])[0]
            team = (tr.get("core") or tr).get("abbreviation", "")
            ids[n] = (pick["id"], team)
    base = f"https://site.web.api.espn.com/apis/common/v3/sports/{L['sport']}/{L['league']}/athletes/"
    have = [n for n in names if n in ids]
    logs = get_many([f"{base}{ids[n][0]}/gamelog" for n in have])
    out, thin = {}, []
    for n, j in zip(have, logs):
        p = parse_gamelog(j)
        out[norm(n)] = {"id": ids[n][0], "team": ids[n][1], **p}
        if len(p["rows"]) < 8 and p["season"]:
            thin.append(n)
    if thin:
        prev = get_many([f"{base}{ids[n][0]}/gamelog?season={out[norm(n)]['season'] - 1}" for n in thin])
        for n, j in zip(thin, prev):
            p, o = parse_gamelog(j), out[norm(n)]
            if not o["names"]:
                o["names"] = p["names"]
            if p["names"] == o["names"]:
                o["rows"] = o["rows"] + p["rows"]
    return out


def role_tag(info):
    """Dec 30 (tracked, not a filter): NBA role from minutes. 'steady' = 15+ games with minutes and the last 5 games'
    average within 15% of the earlier games'; else 'minutes rising', 'minutes falling' or 'short record'."""
    names = (info or {}).get("names") or []
    if "minutes" not in names:
        return ""
    k = names.index("minutes")
    mins = []
    for r in info.get("rows") or []:   # newest first; the log only holds games already played
        try:
            v = float(str(r["stats"][k]))
        except (ValueError, IndexError):
            continue
        if v > 0:
            mins.append(v)
    if len(mins) < 15:
        return "short record"
    ch = (sum(mins[:5]) / 5) / (sum(mins[5:]) / len(mins[5:])) - 1
    return "minutes rising" if ch >= 0.15 else "minutes falling" if ch <= -0.15 else "steady"


def back_tag(info, start, league):
    """Dec 30 (tracked, not a filter): 'first game back' when the player's last game with stats is long enough ago
    that he likely missed his team's last game(s): 6+ days in NBA/NHL, 13+ days in the NFL."""
    last = None
    for r in (info or {}).get("rows") or []:   # newest first
        try:
            gd = datetime.fromisoformat(r["date"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if gd.tzinfo is None:
            gd = gd.replace(tzinfo=timezone.utc)
        if gd < start - timedelta(hours=6):
            last = gd
            break
    if last is None:
        return ""
    days = (start - last).days
    return f"first game back ({days} days since his last game)" if days >= (13 if league == "NFL" else 6) else ""


def stat_values(info, pd, n):
    idx = []
    for s in pd["stats"]:
        for k, nm in enumerate(info["names"]):
            if nm == s or nm.split("-")[0] == s:
                idx.append(k)
                break
    if not idx:
        return []
    vals = []
    for r in info["rows"][:n]:
        tot = 0.0
        for k in idx:
            v = str(r["stats"][k]) if k < len(r["stats"]) else "0"
            try:
                tot += float(v.split("-")[0].replace(",", ""))
            except ValueError:
                pass
        vals.append(tot)
    return vals


def is_star(info, thresholds, n):
    """Star = recent per-game average at or above any threshold, e.g. NBA 20+ points or NFL 60+ receiving yards."""
    if not info or not info.get("rows"):
        return False
    for stat, minimum in thresholds.items():
        vals = stat_values(info, {"stats": stat.split("+")}, n)
        if len(vals) >= 3 and sum(vals) / len(vals) >= minimum:
            return True
    return False


def defense_factors(L):
    """Opponent points allowed per game vs league average (dampened, clamped 0.85-1.15)."""
    j = get_json(f"https://site.api.espn.com/apis/v2/sports/{L['sport']}/{L['league']}/standings")
    per = {}

    def walk(node):
        if not isinstance(node, dict):
            return
        for e in (node.get("standings") or {}).get("entries", []):
            s = {}
            for x in e.get("stats", []):
                try:
                    s[x.get("name") or x.get("type")] = float(x.get("value"))
                except (TypeError, ValueError):
                    pass
            gp = s.get("gamesPlayed") or (s.get("wins", 0) + s.get("losses", 0) + s.get("ties", 0))
            pa = s.get("avgPointsAgainst") or (s.get("pointsAgainst", 0) / gp if gp else 0)
            if pa > 0:
                per[e["team"]["abbreviation"]] = pa
        for c in node.get("children", []):
            walk(c)

    walk(j or {})
    if not per:
        return {}
    avg = sum(per.values()) / len(per)
    return {k: max(0.85, min(1.15, 1 + 0.75 * (v / avg - 1))) for k, v in per.items()}


def injuries(L):
    j = get_json(f"https://site.api.espn.com/apis/site/v2/sports/{L['sport']}/{L['league']}/injuries") or {}
    out = {}
    for t in j.get("injuries", []):
        for x in t.get("injuries", []):
            a = x.get("athlete") or {}
            if a.get("displayName"):
                out[norm(a["displayName"])] = x.get("status", "")
    return out


def injury_info(ctx, player, team_code):
    status = ctx["inj"].get(norm(player), "")
    own = 1.0
    if re.match(r"^out$", status, re.I) or re.search(r"injured reserve|suspend", status, re.I):
        status, own = "Out", 0.0
    elif re.search(r"doubtful", status, re.I):
        own = 0.5
    elif re.search(r"questionable", status, re.I):
        own = 0.9
    elif re.search(r"day-to-day|probable", status, re.I):
        own = 0.97
    mates = ctx["stars"].get(team_code, {})
    out = [disp for k, disp in mates.items() if k != norm(player)
           and re.search(r"^out$|injured reserve", ctx["inj"].get(k, ""), re.I)]
    bump = min(1 + ctx["L"]["teammate_bump"] * len(out), 1.12)
    return {"status": status, "own": own, "mates_out": out, "bump": bump}


# ------------------------------------------------------------------------------------------------
# Weather (outdoor NFL only), Open-Meteo: free and keyless
# ------------------------------------------------------------------------------------------------

def weather(g):
    if g["indoor"]:
        return {"text": "Indoor / dome", "wind": 0, "precip": 0, "temp": 60}
    if not g["city"]:
        return None
    geo = get_json("https://geocoding-api.open-meteo.com/v1/search?" +
                   urllib.parse.urlencode({"name": g["city"], "count": 5, "country": "US"})) or {}
    res = geo.get("results") or []
    r = next((x for x in res if g["state"] and g["state"].lower() in (x.get("admin1", "").lower(), x.get("admin1_code", "").lower())), None) or (res[0] if res else None)
    if not r:
        return None
    day = g["start"].astimezone(timezone.utc).strftime("%Y-%m-%d")
    w = get_json("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
        "latitude": r["latitude"], "longitude": r["longitude"],
        "hourly": "temperature_2m,precipitation,wind_speed_10m,wind_gusts_10m",
        "wind_speed_unit": "mph", "temperature_unit": "fahrenheit", "precipitation_unit": "inch",
        "timezone": "UTC", "start_date": day, "end_date": day}))
    if not w or "hourly" not in w:
        return None
    hh = g["start"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00")
    times = w["hourly"]["time"]
    k = times.index(hh) if hh in times else 0
    H = w["hourly"]
    wind, gust, precip, temp = H["wind_speed_10m"][k], H["wind_gusts_10m"][k], H["precipitation"][k], H["temperature_2m"][k]
    return {"wind": wind, "precip": precip, "temp": temp,
            "text": f"{round(temp)}F, wind {round(wind)} mph (gusts {round(gust)}), precip {precip} in/h"}


def weather_factor(w, kind):
    if not w:
        return 1.0
    f = 1.0
    if kind in ("pass", "rec", "passtd"):
        if w["wind"] >= 20:
            f *= 0.88
        elif w["wind"] >= 15:
            f *= 0.94
        if w["precip"] >= 0.1:
            f *= 0.95
        if w["temp"] <= 20:
            f *= 0.96
    elif kind == "rush":
        if w["wind"] >= 15:
            f *= 1.03
        if w["precip"] >= 0.1:
            f *= 1.03
    elif kind == "td" and w["wind"] >= 20:
        f *= 0.95
    return f


# ------------------------------------------------------------------------------------------------
# Snapshot
# ------------------------------------------------------------------------------------------------

def snapshot_game(G, ctx, state, moves):
    L, cfg, game = ctx["L"], ctx["cfg"], G["game"]
    watch = {norm(x) for x in cfg.get("watchlist", []) if x.strip()}
    items = []
    for it in G["items"]:
        p = parse_market(it["m"])
        if not p or (watch and norm(p["player"]) not in watch):
            continue
        p.update(m=it["m"], d=it["def"], team_code=resolve_team(p["code"], game))
        items.append(p)
    if not items:
        return []

    logs = player_logs(L, [p["player"] for p in items])
    if not watch:  # no watchlist: keep only players whose recent averages make them a star
        keep = {n for n, info in logs.items() if is_star(info, cfg["star_thresholds"].get(ctx["lg"], {}), cfg["games_sample"])}
        dropped = {p["player"] for p in items if norm(p["player"]) not in keep}
        items = [p for p in items if norm(p["player"]) in keep]
        ctx.setdefault("non_stars", set()).update(dropped)
        if not items:
            return []
    wx = weather(game) if L["outdoor"] else None
    prev_key = f"{ctx['lg']}:{game['id']}"
    prev = state["prev"].get(prev_key, {}).get("m", {})
    nxt = {}
    run_t, start_s, label = fmt_pt(ctx["now"]), fmt_pt(game["start"]), f"{G['bucket']}h".replace("-h", "")
    thr, lo, hi = cfg["edge_threshold_pts"], cfg["min_price_cents"], cfg["max_price_cents"]
    rows = []

    for p in items:
        m = p["m"]
        info = logs.get(norm(p["player"]))
        team = p["team_code"] or (info or {}).get("team", "")
        if same_team(team, game["home"]):
            opp = game["away"]
        elif same_team(team, game["away"]):
            opp = game["home"]
        else:
            opp = ""
        dF = ctx["def"].get(opp) or next((ctx["def"][a] for a in TEAM_ALIASES.get(opp, []) if a in ctx["def"]), 1.0)
        wF = weather_factor(wx, p["d"]["kind"])
        inj = injury_info(ctx, p["player"], p["team_code"])
        adj = dF * wF * inj["bump"]

        vals = stat_values(info, p["d"], cfg["games_sample"]) if info else []
        model = true_prob(vals, p["line"], adj, p["d"]["poisson"])
        raw = model["p"] * 100 * inj["own"] if model else None
        # Context only (backtest: these did not beat the market, so they don't drive "true %"):
        # projected average from minutes/opportunities, defense vs position, usage vacated by teammates out.
        pj, vac = None, 0.0
        series = m["ticker"].split("-")[0]
        if ctx.get("feats") and series in F.SERIES_STAT:
            ft = ctx["feats"]
            vk = "min" if ctx["lg"] == "NBA" else F.SERIES_STAT[series][1]
            regs = ft.team_regulars(team, vk, min_share=0.12 if ctx["lg"] == "NBA" else 0.15)
            outs = [n for n in regs if re.search(r"^out$|injured reserve|doubtful", ctx["inj"].get(norm(n), ""), re.I)]
            vac = ft.vacated_share(team, outs, vk)
            pj = F.project(ft, p["player"], series, p["line"], opp, vacated=vac, own_factor=inj["own"] or 1)

        yb, ya, na, lp = price(m, "yes_bid"), price(m, "yes_ask"), price(m, "no_ask"), price(m, "last_price")
        vol = float(m.get("volume_fp") or m.get("volume") or 0)
        imp = ya * 100 if ya is not None else None
        # Backtest: Kalshi's price beat the raw model, so "true %" leans on the market and uses the model as a nudge.
        mid = ((yb if yb is not None else ya) + ya) / 2 * 100 if ya is not None else None
        w = cfg["model_weight"]
        tp = (w * raw + (1 - w) * mid) if raw is not None and mid is not None else raw
        nimp = na * 100 if na is not None else None
        ey = tp - imp if tp is not None and imp is not None else None
        en = (100 - tp) - nimp if tp is not None and nimp is not None else None

        best = flag = ""
        yes_ok = ey is not None and lo <= imp <= hi
        no_ok = en is not None and lo <= nimp <= hi
        if yes_ok and (not no_ok or ey >= en):
            best = "YES (over)"
        elif no_ok:
            best = "NO (under)"
        be = ey if best.startswith("YES") else en if best.startswith("NO") else None
        if (be is not None and be >= thr and vol >= cfg["min_volume"] and inj["status"] != "Out"
                and len(vals) >= cfg["min_games"]):
            # Backtest: the biggest disagreements with the market were mostly model errors.
            flag = "EDGE" if be <= cfg["edge_max_pts"] else "CHECK: too big, likely model error"
        if inj["status"] == "Out":
            flag = "PLAYER OUT"
        if not info:
            flag = flag or "NO STATS"
        elif len(vals) < cfg["min_games"]:
            flag = flag or "SMALL SAMPLE"

        pv, move = prev.get(m["ticker"]), None
        if pv and imp is not None:
            move = round(imp - pv["i"], 1)
            if abs(move) >= cfg["move_threshold_pts"]:
                read = ""
                if tp is not None:
                    read = ("Market moving toward model (edge shrinking)" if abs(tp - imp) < abs(tp - pv["i"])
                            else "Market moving away from model (edge growing)")
                moves.append(dict(zip(MOVE_COLS, [run_t, ctx["lg"], game["name"], start_s, p["player"], p["prop"],
                                                   pv["s"], label, pv["i"], r1(imp), move, r1(tp), read, m["ticker"]])))
        if imp is not None:
            nxt[m["ticker"]] = {"i": r1(imp), "s": label}

        c = lambda x: "" if x is None else round(x * 100)
        rows.append(dict(zip(SNAP_COLS, [
            run_t, ctx["lg"], game["name"], start_s, round(G["hrs"], 2), label, p["player"], team, opp,
            p["prop"], p["line"], c(yb), c(ya), c(na), c(lp), vol,
            r1(imp), american(imp / 100) if imp is not None else "", len(vals),
            r1(model["hit"] * 100) if model else "", round(model["mean"], 2) if model else "",
            round(model["adj_mean"], 2) if model else "", round(dF, 3),
            round(pj["mean"], 2) if pj else "", pj["def_txt"] if pj else "", round(vac * 100, 1),
            wx["text"] if wx else ("n/a" if L["outdoor"] else "Indoor"), round(wF, 3),
            inj["status"] or "Active", ", ".join(inj["mates_out"]),
            r1(raw), r1(tp), r1(ey), r1(en), best, flag, move if move is not None else "", pv["s"] if pv else "", m["ticker"],
        ])))
        if ctx["lg"] == "NBA":
            try:
                rows[-1]["role"] = role_tag(info)
            except Exception:
                rows[-1]["role"] = ""
        try:   # tags are informational; never let them stop a snapshot
            rows[-1]["back"] = back_tag(info, game["start"], ctx["lg"])
        except Exception:
            rows[-1]["back"] = ""

    # One flag per player per stat per game: lines on the same stat win or lose together.
    best_by = {}
    for r in rows:
        if r["flag"] != "EDGE":
            continue
        k = (r["player"], r["ticker"].split("-")[0])
        e = max(x for x in (r["edge_yes"], r["edge_no"]) if x is not None)
        if k not in best_by or e > best_by[k][0]:
            best_by[k] = (e, r)
    keep = {id(v[1]) for v in best_by.values()}
    for r in rows:
        if r["flag"] == "EDGE" and id(r) not in keep:
            r["flag"] = "same player/stat (weaker line)"

    state["prev"][prev_key] = {"ts": ctx["now"].timestamp(), "start": game["start"].timestamp(), "m": nxt}
    rows.sort(key=lambda r: -max(r["edge_yes"] if r["edge_yes"] is not None else -99,
                                 r["edge_no"] if r["edge_no"] is not None else -99))
    return rows


# ------------------------------------------------------------------------------------------------
# Output
# ------------------------------------------------------------------------------------------------

def append_csv(path, cols, rows):
    if not rows:
        return
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def best_edge(r):
    vals = [float(x) for x in (r.get("edge_yes"), r.get("edge_no")) if x not in (None, "")]
    return max(vals) if vals else -99


def write_edges_md(path_snap, path_md, now):
    latest = {}
    if os.path.exists(path_snap):
        with open(path_snap, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                latest[r["ticker"]] = r
    live = []
    for r in latest.values():
        try:
            st = datetime.strptime(r["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=PT)
        except ValueError:
            continue
        if st > now and r["flag"] == "EDGE":
            live.append(r)
    live.sort(key=best_edge, reverse=True)
    title = "Preview (not part of the 12/6/3/1h history)" if "PREVIEW" in path_md else "Current edges"
    out = [f"# {title}\n",
           f"Updated {fmt_pt(now)} PT. Games that have not started yet. Monitoring only, no orders are placed.\n",
           "Kalshi = price of the side shown (its implied %). Model = true % for that side. Edge = model minus Kalshi, in points. "
           "Hit rate = how often that side won in the player's recent games.\n\n"
           "> **Unproven.** In backtests these flags have not shown a reliable profit yet. See BACKTEST.md before betting.\n"]
    if not live:
        out.append("\n_No edges above the threshold right now._\n")
    else:
        out.append("\n| Start (PT) | Snap | Game | Player | Prop | Side | Kalshi | Odds | Model | Edge | Hit rate | Proj avg | Defense vs position | Weather | Injury |\n"
                   "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
        for r in live:
            yes = r["best_side"].startswith("YES")
            kal = r["implied_pct"] if yes else (f"{float(r['no_ask_c']):.1f}" if r["no_ask_c"] else "")
            model = r["true_pct"] if yes else (f"{100 - float(r['true_pct']):.1f}" if r["true_pct"] else "")
            edge = r["edge_yes"] if yes else r["edge_no"]
            odds = r["american_odds"] if yes else (american(float(r["no_ask_c"]) / 100) if r["no_ask_c"] else "")
            hr = r["hit_rate_pct"] if yes or not r["hit_rate_pct"] else f"{100 - float(r['hit_rate_pct']):.1f}"
            inj = r["injury_status"] + (f" (out: {r['star_teammates_out']})" if r["star_teammates_out"] else "")
            if r.get("vacated_pct") not in (None, "", "0.0", 0.0):
                inj += f", {r['vacated_pct']}% of team usage out"
            out.append(f"| {r['start_pt'][5:]} | {r['snapshot']} | {r['game']} | {r['player']} | {r['prop']} | {r['best_side']} | "
                       f"{kal}% | {odds} | {model}% | **+{edge}** | {hr}% of {r['games_used']} | "
                       f"{r.get('proj_avg', '')} | {r.get('def_vs_pos') or r['defense_factor']} | {r['weather']} | {inj} |\n")
    with open(path_md, "w", encoding="utf-8") as f:
        f.writelines(out)


def write_moves_md(path_csv, path_md, now, keep_hours=48):
    rows = []
    if os.path.exists(path_csv):
        with open(path_csv, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    cutoff = now - timedelta(hours=keep_hours)
    recent = []
    for r in rows:
        try:
            t = datetime.strptime(r["run_time_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=PT)
        except ValueError:
            continue
        if t >= cutoff:
            recent.append(r)
    recent.reverse()
    out = [f"# Line moves (last {keep_hours}h)\n", f"Updated {fmt_pt(now)} PT.\n"]
    if not recent:
        out.append("\n_No moves above the threshold yet._\n")
    else:
        out.append("\n| When (PT) | Game | Player | Prop | From → to | Implied % | Move | Model now | Read |\n|---|---|---|---|---|---|---|---|---|\n")
        for r in recent:
            out.append(f"| {r['run_time_pt'][5:]} | {r['game']} | {r['player']} | {r['prop']} | {r['from']} → {r['to']} | "
                       f"{r['implied_before']} → {r['implied_now']} | {float(r['move_pts']):+.1f} | {r['true_pct_now']} | {r['read']} |\n")
    with open(path_md, "w", encoding="utf-8") as f:
        f.writelines(out)


# ------------------------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------------------------

def _lazy_modules():
    global F, NEWS, PAPER
    import features as F  # noqa: F811
    import news as NEWS  # noqa: F811
    import paper as PAPER  # noqa: F811


F = NEWS = PAPER = None


def load_config():
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("leagues", ["NFL", "NBA"])
    cfg.setdefault("snapshot_hours", [12, 6, 3, 1])
    cfg.setdefault("edge_threshold_pts", 3)
    cfg.setdefault("edge_max_pts", 15)
    cfg.setdefault("model_weight", 0.33)
    cfg.setdefault("move_threshold_pts", 4)
    cfg.setdefault("min_price_cents", 5)
    cfg.setdefault("max_price_cents", 95)
    cfg.setdefault("min_volume", 0)
    cfg.setdefault("games_sample", 15)
    cfg.setdefault("watchlist", [])
    cfg.setdefault("min_games", 8)
    cfg.setdefault("star_thresholds", {
        "NBA": {"points": 20, "totalRebounds": 10, "assists": 7},
        "NFL": {"passingYards": 220, "rushingYards": 65, "receivingYards": 60,
                "rushingTouchdowns+receivingTouchdowns": 0.6},
        "NHL": {"points": 0.9, "goals": 0.4},
    })
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true",
                    help="snapshot every game in the window now, without marking the window as taken")
    ap.add_argument("--preview", type=float, default=0, metavar="HOURS",
                    help="score every game starting within HOURS and write PREVIEW.md only (no snapshot history touched)")
    args = ap.parse_args()

    _lazy_modules()
    cfg = load_config()
    now = datetime.now(timezone.utc)
    state_path = os.path.join(ROOT, "state.json")
    state = {"done": {}, "prev": {}}
    if os.path.exists(state_path):
        with open(state_path, encoding="utf-8") as f:
            state.update(json.load(f))
    hours = sorted(h for h in cfg["snapshot_hours"] if h > 0)
    all_rows, moves = [], []
    ctx_non_stars = set()

    for lg in [x.upper() for x in cfg["leagues"] if x.upper() in LEAGUES]:
        L = LEAGUES[lg]
        markets = open_markets(lg, cfg)
        log(f"{lg}: {len(markets)} open prop markets")
        if not markets:
            continue
        games = espn_games(L, now)
        by_game = {}
        unmatched = set()
        for it in markets:
            g = match_game(it["m"].get("event_ticker"), games)
            if not g:
                unmatched.add((it["m"].get("event_ticker") or "").split("-")[-1])
                continue
            by_game.setdefault(g["id"], {"game": g, "items": []})["items"].append(it)
        if unmatched:
            log(f"{lg}: could not match games for {sorted(unmatched)[:10]}")

        due = []
        for gid, G in by_game.items():
            hrs = (G["game"]["start"] - now).total_seconds() / 3600
            if args.preview:
                if 0 < hrs <= args.preview:
                    G.update(hrs=hrs, bucket="preview-", key="")
                    due.append(G)
                continue
            # GitHub can run the schedule late or skip runs, so each window has some slack:
            # the 1h snapshot is taken anywhere up to 1.5h out, 3h up to 4.5h, 6h up to 9h, 12h up to 13h.
            limit = lambda h: h + 1 if h == hours[-1] else h * 1.5
            if hrs <= 0 or hrs > limit(hours[-1]):
                continue
            bucket = next(h for h in hours if hrs <= limit(h))
            key = f"{lg}:{gid}:{bucket}"
            if not args.force and key in state["done"]:
                continue
            G.update(hrs=hrs, bucket=bucket, key=key)
            due.append(G)
        log(f"{lg}: {len(by_game)} games with props, {len(due)} due for a snapshot")
        feats = None
        if (not args.preview or due) and lg in ("NFL", "NBA"):
            try:
                bc = F.BoxCache(ROOT, L)
                bc.update(now)
                feats = F.Features(bc, now.strftime("%Y-%m-%dT%H:%MZ"))
            except Exception as e:  # features are context; never block the snapshot
                log(f"{lg}: box score features unavailable: {e}")
        if not args.preview:
            try:
                NEWS.track(lg, L, by_game, feats, now, state, cfg)
            except Exception as e:
                log(f"{lg}: news tracking failed: {e}")
        if not due:
            continue

        stars = {}  # every player Kalshi lists a prop for counts as a star (used for the teammate-out bump)
        for G in by_game.values():
            for it in G["items"]:
                p = parse_market(it["m"])
                if p:
                    stars.setdefault(resolve_team(p["code"], G["game"]), {})[norm(p["player"])] = p["player"]
        ctx = {"L": L, "lg": lg, "cfg": cfg, "now": now, "def": defense_factors(L), "inj": injuries(L), "stars": stars,
               "feats": feats}
        for G in due:
            rows = snapshot_game(G, ctx, json.loads(json.dumps(state)) if args.preview else state,
                                 [] if args.preview else moves)
            all_rows += rows
            if not args.force and not args.preview:
                state["done"][G["key"]] = now.timestamp()
            edges = sum(1 for r in rows if r["flag"] == "EDGE")
            log(f"{lg} {G['game']['name']}: {G['bucket']}h snapshot, {len(rows)} star props, {edges} edges")
        ctx_non_stars |= ctx.get("non_stars", set())

    if args.preview:
        tmp = os.path.join(ROOT, "data", ".preview.csv")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        if os.path.exists(tmp):
            os.remove(tmp)
        append_csv(tmp, SNAP_COLS, all_rows)
        write_edges_md(tmp, os.path.join(ROOT, "PREVIEW.md"), now)
        os.remove(tmp) if os.path.exists(tmp) else None
        try:
            import tracker as TR
            TR.preview_md(all_rows, os.path.join(ROOT, "PREVIEW_PICKS.md"), now)
        except Exception as e:
            log(f"preview picks failed: {e}")
        flagged = sum(1 for r in all_rows if r["flag"] == "EDGE")
        nostats = sum(1 for r in all_rows if r["flag"] == "NO STATS")
        log(f"preview: skipped non-stars: {len(ctx_non_stars)}")
        log(f"preview: {len(all_rows)} props scored, {flagged} edges, {nostats} without stats")
        return 0

    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    append_csv(os.path.join(ROOT, "data", "snapshots.csv"), SNAP_COLS, all_rows)
    append_csv(os.path.join(ROOT, "data", "moves.csv"), MOVE_COLS, moves)
    write_edges_md(os.path.join(ROOT, "data", "snapshots.csv"), os.path.join(ROOT, "EDGES.md"), now)
    write_moves_md(os.path.join(ROOT, "data", "moves.csv"), os.path.join(ROOT, "MOVES.md"), now)
    NEWS.write_md(state, os.path.join(ROOT, "NEWS.md"), now, cfg)
    if not args.force:
        try:
            ledger = PAPER.load(ROOT)
            PAPER.place(ledger, all_rows, now)
            PAPER.settle(ledger, now)
            PAPER.save(ROOT, ledger)
            PAPER.write_md(ledger, os.path.join(ROOT, "PAPER.md"), now)
        except Exception as e:  # paper trading must never block snapshots
            log(f"paper trading failed: {e}")
        try:
            import tracker as TR
            q = TR.load(ROOT)
            TR.queue(q, all_rows, now)
            TR.settle(q, now)
            try:
                TR.fill_actuals(q, now)
                TR.fill_close(q, now)
            except Exception as e:  # actual stats are a nice-to-have
                log(f"actual stats failed: {e}")
            try:
                import sog as SOG
                SOG.queue(q, all_rows, now, TR.PICK_SNAPSHOTS)
                SOG.settle(q, now)
            except Exception as e:  # shots-on-goal picks must never block the Kalshi picks
                log(f"sog failed: {e}")
            TR.save(ROOT, q)
            import odds as OD
            if OD.credits["used"]:
                log(f"odds api: {OD.credits['used']} credits used this run, {OD.credits['remaining']} left")
            if OD.sgo_usage["objects"]:
                log(f"sportsgameodds: {OD.sgo_usage['objects']} objects used this run")
        except Exception as e:  # the tracker queue must never block snapshots
            log(f"tracker queue failed: {e}")

    cutoff = now.timestamp() - 3 * 86400
    state["done"] = {k: v for k, v in state["done"].items() if v >= cutoff}
    state["prev"] = {k: v for k, v in state["prev"].items() if v.get("start", v.get("ts", 0)) >= cutoff}
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(state, f, separators=(",", ":"))
    log(f"done: {len(all_rows)} snapshot rows, {len(moves)} moves")


if __name__ == "__main__":
    sys.exit(main())

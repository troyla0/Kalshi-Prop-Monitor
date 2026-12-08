"""
Box-score features for the prop model.

Everything here is built from ESPN box scores cached in data/box/<league>/, so the live monitor and the
backtest see exactly the same data, and the backtest can use only games played before each prop's date.

  * player history:    per-game stat lines with minutes (NBA) or opportunities (NFL targets/carries/attempts)
  * projections:       per-minute / per-opportunity rate x projected minutes / opportunities
  * positional defense: what each team allowed to each position (G/F/C, QB/RB/WR/TE) in its recent games
  * vacated usage:      share of team minutes / targets / carries held by teammates who are out
"""
import json
import math
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import monitor as M

SEASON_START = {"nfl": "2026-09-08", "nba": "2026-10-19"}
NBA_POS = {"G": "G", "PG": "G", "SG": "G", "F": "F", "SF": "F", "PF": "F", "C": "C"}
NFL_POS = {"QB": "QB", "RB": "RB", "FB": "RB", "HB": "RB", "WR": "WR", "TE": "TE"}

# Kalshi series -> (stat key in our box rows, opportunity key used for the rate, Poisson?)
SERIES_STAT = {
    "KXNBAPTS": ("pts", "min", False),
    "KXNBAREB": ("reb", "min", False),
    "KXNBAAST": ("ast", "min", False),
    "KXNBA3PT": ("fg3", "min", False),
    "KXNFLPASSYDS": ("pass_yds", "pass_att", False),
    "KXNFLPASSTDS": ("pass_td", "pass_att", True),
    "KXNFLRSHYDS": ("rush_yds", "rush_att", False),
    "KXNFLRECYDS": ("rec_yds", "tgt", False),
    "KXNFLREC": ("rec", "tgt", False),
    "KXNFLANYTD": ("td", "touches", True),
}


def _num(v):
    try:
        return float(str(v).split("-")[0].split("/")[0].replace(",", ""))
    except (TypeError, ValueError):
        return 0.0


def _pair(v, i):
    try:
        return float(re.split(r"[-/]", str(v))[i])
    except (IndexError, ValueError):
        return 0.0


# ------------------------------------------------------------------------------------------------
# Box score cache
# ------------------------------------------------------------------------------------------------

class BoxCache:
    def __init__(self, root, L):
        self.L, self.lg = L, L["league"]
        self.dir = os.path.join(root, "data", "box", self.lg)
        os.makedirs(self.dir, exist_ok=True)
        self.days_path = os.path.join(self.dir, "_days.json")
        self.roster_path = os.path.join(self.dir, "_positions.json")
        self.days = json.load(open(self.days_path)) if os.path.exists(self.days_path) else {}
        self.pos = json.load(open(self.roster_path)) if os.path.exists(self.roster_path) else {}
        self.games = {}
        for f in os.listdir(self.dir):
            if f.endswith(".json") and not f.startswith("_"):
                try:
                    g = json.load(open(os.path.join(self.dir, f)))
                    self.games[g["id"]] = g
                except (ValueError, KeyError):
                    pass

    def update(self, now):
        """Fetch any finished games not cached yet, from the season start to today."""
        start = datetime.strptime(SEASON_START[self.lg], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        today = now.astimezone(M.ET).strftime("%Y%m%d")
        days, d = [], start
        while d.astimezone(M.ET).strftime("%Y%m%d") <= today:
            k = d.strftime("%Y%m%d")
            if self.days.get(k) != "done" or k >= (now - timedelta(days=2)).astimezone(M.ET).strftime("%Y%m%d"):
                days.append(k)
            d += timedelta(days=1)
        pages = M.get_many([f"https://site.api.espn.com/apis/site/v2/sports/{self.L['sport']}/{self.lg}/scoreboard?dates={k}" for k in days])
        need = []
        for k, j in zip(days, pages):
            if j is None:
                continue
            evs = j.get("events", [])
            all_final = True
            for e in evs:
                done = ((e.get("status") or {}).get("type") or {}).get("completed")
                if not done:
                    all_final = False
                    continue
                if e["id"] not in self.games:
                    need.append(e["id"])
            if all_final and k < today:
                self.days[k] = "done"
        if need:
            M.log(f"{self.lg}: caching {len(need)} new box scores")
        sums = M.get_many([f"https://site.api.espn.com/apis/site/v2/sports/{self.L['sport']}/{self.lg}/summary?event={i}" for i in need])
        for i, s in zip(need, sums):
            g = self._compact(i, s)
            if g:
                self.games[i] = g
                with open(os.path.join(self.dir, f"{i}.json"), "w") as f:
                    json.dump(g, f, separators=(",", ":"))
        if self.lg == "nfl":
            self._fill_positions()
        json.dump(self.days, open(self.days_path, "w"), separators=(",", ":"), sort_keys=True)
        json.dump(self.pos, open(self.roster_path, "w"), separators=(",", ":"), sort_keys=True)

    def _compact(self, eid, s):
        if not s or "boxscore" not in s:
            return None
        comp = ((s.get("header") or {}).get("competitions") or [{}])[0]
        date = comp.get("date", "")
        teams = {}
        for c in comp.get("competitors", []):
            teams[c.get("homeAway")] = (c.get("team") or {}).get("abbreviation", "")
        players = {}
        for tb in s["boxscore"].get("players", []):
            team = (tb.get("team") or {}).get("abbreviation", "")
            tid = (tb.get("team") or {}).get("id", "")
            for blk in tb.get("statistics", []):
                keys = blk.get("keys") or []
                bname = blk.get("name", "")
                for a in blk.get("athletes", []):
                    ath = a.get("athlete") or {}
                    pid = ath.get("id")
                    if not pid:
                        continue
                    p = players.setdefault(pid, {"id": pid, "name": ath.get("displayName", ""), "team": team, "tid": tid,
                                                 "pos": ((ath.get("position") or {}).get("abbreviation") or ""), "s": {}})
                    if a.get("didNotPlay"):
                        p["dnp"] = 1
                    st = a.get("stats") or []
                    for k, v in zip(keys, st):
                        p["s"][(bname + ":" if bname and self.lg == "nfl" else "") + k] = v
        rows = []
        for p in players.values():
            s = p["s"]
            if self.lg == "nba":
                mins = _num(s.get("minutes"))
                if p.get("dnp") or mins <= 0:
                    rows.append({"id": p["id"], "n": p["name"], "t": p["team"], "p": NBA_POS.get(p["pos"].split("-")[0], ""), "dnp": 1})
                    continue
                rows.append({"id": p["id"], "n": p["name"], "t": p["team"], "p": NBA_POS.get(p["pos"].split("-")[0], ""),
                             "min": mins, "pts": _num(s.get("points")), "reb": _num(s.get("rebounds")),
                             "ast": _num(s.get("assists")),
                             "fg3": _pair(s.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted"), 0)})
            else:
                r = {"id": p["id"], "n": p["name"], "t": p["team"], "tid": p["tid"],
                     "pass_att": _pair(s.get("passing:completions/passingAttempts"), 1),
                     "pass_yds": _num(s.get("passing:passingYards")), "pass_td": _num(s.get("passing:passingTouchdowns")),
                     "rush_att": _num(s.get("rushing:rushingAttempts")), "rush_yds": _num(s.get("rushing:rushingYards")),
                     "rush_td": _num(s.get("rushing:rushingTouchdowns")),
                     "tgt": _num(s.get("receiving:receivingTargets")), "rec": _num(s.get("receiving:receptions")),
                     "rec_yds": _num(s.get("receiving:receivingYards")), "rec_td": _num(s.get("receiving:receivingTouchdowns"))}
                r["td"] = r["rush_td"] + r["rec_td"]
                r["touches"] = r["rush_att"] + r["tgt"]
                if r["pass_att"] + r["touches"] == 0:
                    continue
                rows.append(r)
        return {"id": eid, "date": date, "home": teams.get("home", ""), "away": teams.get("away", ""), "pl": rows}

    def _fill_positions(self):
        unknown_teams = set()
        for g in self.games.values():
            for r in g["pl"]:
                if r["id"] not in self.pos and r.get("tid"):
                    unknown_teams.add(r["tid"])
        if not unknown_teams:
            return
        js = M.get_many([f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/{t}/roster" for t in unknown_teams])
        for j in js:
            for grp in (j or {}).get("athletes", []):
                for it in grp.get("items", []) if isinstance(grp, dict) else []:
                    ab = ((it.get("position") or {}).get("abbreviation") or "")
                    self.pos[it["id"]] = NFL_POS.get(ab, ab)
        # players no longer on a roster: infer from usage
        for g in self.games.values():
            for r in g["pl"]:
                if r["id"] not in self.pos:
                    self.pos[r["id"]] = "QB" if r["pass_att"] >= 5 else ("RB" if r["rush_att"] > r["tgt"] else "WR")

    # -------------------------------------------------------------------------------------------

    def position(self, r):
        return r.get("p") or self.pos.get(r["id"], "")

    def sorted_games(self, before=None):
        gs = [g for g in self.games.values() if g["date"] and (before is None or g["date"] < before)]
        return sorted(gs, key=lambda g: g["date"])


# ------------------------------------------------------------------------------------------------
# Feature index (built once per run / per backtest date)
# ------------------------------------------------------------------------------------------------

class Features:
    """Point-in-time view of the box cache: only games that started before `before` (ISO string)."""

    def __init__(self, cache, before=None, def_games=8):
        self.c, self.lg = cache, cache.lg
        games = cache.sorted_games(before)
        self.by_player = defaultdict(list)       # norm name -> [(date, row, team)] oldest first
        self.team_games = defaultdict(list)       # team -> [game]
        for g in games:
            for t in (g["home"], g["away"]):
                self.team_games[t].append(g)
            for r in g["pl"]:
                self.by_player[M.norm(r["n"])].append((g["date"], r))
        self.allowed = self._allowed(def_games)

    # ---- positional defense ---------------------------------------------------------------------

    def _allowed(self, n):
        """allowed[team][(pos, stat)] = avg per game allowed over the team's last n games; plus league avg."""
        stats = ("pts", "reb", "ast", "fg3") if self.lg == "nba" else ("pass_yds", "pass_td", "rush_yds", "rec_yds", "rec", "td")
        out = {}
        for team, gs in self.team_games.items():
            tot, cnt = defaultdict(float), 0
            for g in gs[-n:]:
                cnt += 1
                for r in g["pl"]:
                    if r["t"] == team or r.get("dnp"):
                        continue
                    pos = self.c.position(r)
                    for s in stats:
                        tot[(pos, s)] += r.get(s, 0)
            if cnt:
                out[team] = ({k: v / cnt for k, v in tot.items()}, cnt)
        league = defaultdict(list)
        for team, (d, _) in out.items():
            for k, v in d.items():
                league[k].append(v)
        self.league_avg = {k: sum(v) / len(v) for k, v in league.items() if v}
        return out

    def defense_factor(self, opp, pos, stat):
        if opp not in self.allowed or not pos:
            return 1.0, "n/a"
        d, cnt = self.allowed[opp]
        avg = self.league_avg.get((pos, stat))
        if not avg:
            return 1.0, "n/a"
        ratio = d.get((pos, stat), 0) / avg
        shrink = cnt / (cnt + 4)                    # few games -> trust it less
        f = 1 + 0.75 * shrink * (ratio - 1)
        f = max(0.8, min(1.2, f))
        return f, f"{opp} allows {ratio * 100:.0f}% of avg to {pos}"

    # ---- player history and projection ----------------------------------------------------------

    def history(self, name):
        return [r for _, r in self.by_player.get(M.norm(name), []) if not r.get("dnp")]

    def player_team_pos(self, name):
        h = self.by_player.get(M.norm(name), [])
        if not h:
            return "", ""
        r = h[-1][1]
        return r["t"], self.c.position(r)

    def vacated_share(self, team, out_names, opp_key, n=6):
        """Share of the team's minutes / opportunities held (recently) by players who are out."""
        gs = self.team_games.get(team, [])[-n:]
        if not gs or not out_names:
            return 0.0
        out = {M.norm(x) for x in out_names}
        tot = held = 0.0
        for g in gs:
            for r in g["pl"]:
                if r["t"] != team or r.get("dnp"):
                    continue
                v = r.get(opp_key, 0)
                tot += v
                if M.norm(r["n"]) in out:
                    held += v
        return held / tot if tot else 0.0

    def team_regulars(self, team, opp_key, n=6, min_share=0.12):
        """Players with a big share of the team's minutes / opportunities: used for 'who is out' checks."""
        gs = self.team_games.get(team, [])[-n:]
        tot, per = 0.0, defaultdict(float)
        for g in gs:
            for r in g["pl"]:
                if r["t"] == team and not r.get("dnp"):
                    v = r.get(opp_key, 0)
                    tot += v
                    per[r["n"]] += v
        if not tot:
            return {}
        # NBA: 5 players on court -> a regular holds >= ~12% of team minutes (~29 min)
        return {k: v / tot for k, v in per.items() if v / tot >= min_share}


def project(feat, name, series, line, opp, vacated=0.0, own_factor=1.0, n=15, recent=5):
    """
    Projection-based probability that the stat goes over `line`.
    rate     = stat per minute (NBA) or per opportunity (NFL), last n games
    volume   = 60% last `recent` games + 40% last n games, bumped by vacated teammate usage
    mean     = rate x volume x positional defense factor
    p        = 70% distribution model around the mean + 30% smoothed (scaled) hit rate
    """
    stat, opp_key, poisson = SERIES_STAT[series]
    h = feat.history(name)[-n:]
    if len(h) < 3:
        return None
    vals = [r.get(stat, 0) for r in h]
    vols = [r.get(opp_key, 0) for r in h]
    if sum(vols) <= 0:
        return None
    rate = sum(vals) / sum(vols)
    rv = vols[-recent:]
    vol = 0.6 * (sum(rv) / len(rv)) + 0.4 * (sum(vols) / len(vols))
    vol_adj = vol * min(1.25, 1 + 0.5 * vacated)
    team, pos = feat.player_team_pos(name)
    dF, dtxt = feat.defense_factor(opp, pos, stat)
    mean = rate * vol_adj * dF
    raw_mean = sum(vals) / len(vals)
    # spread: residual of each game vs its own rate x volume, scaled to the projection
    resid = [v - rate * o for v, o in zip(vals, vols)]
    sd = math.sqrt(sum(x * x for x in resid) / max(len(resid) - 1, 1))
    sd = max(sd, math.sqrt(max(mean, 0.25)), 0.15 * mean, 0.5)
    if poisson:
        p_model = 1 - M.poisson_cdf(math.floor(line), max(mean, 0.01))
    else:
        p_model = 1 - M.norm_cdf((line - mean) / sd)
    scale = mean / raw_mean if raw_mean > 0 else 1
    hits = sum(1 for v in vals if v * scale > line)
    p_hit = (hits + 1) / (len(vals) + 2)
    p = (0.7 * p_model + 0.3 * p_hit) * own_factor
    return {"p": min(0.99, max(0.01, p)), "mean": mean, "raw_mean": raw_mean, "rate": rate, "vol": vol,
            "vol_adj": vol_adj, "def": dF, "def_txt": dtxt, "pos": pos, "games": len(vals),
            "hit": sum(1 for v in vals if v > line) / len(vals)}

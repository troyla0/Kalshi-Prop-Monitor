"""Offline tests: no network. Run with  python -m unittest discover -s tests"""
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import monitor as M  # noqa: E402


class Math(unittest.TestCase):
    def test_user_formula_roundtrip(self):
        # +150 -> 100/(150+100)*100 = 40%
        self.assertAlmostEqual(M.implied_from_american(150), 40.0)
        self.assertEqual(M.american(0.40), "+150")
        self.assertEqual(M.american(0.60), "-150")
        self.assertAlmostEqual(M.implied_from_american(-150), 60.0)

    def test_true_prob_direction(self):
        vals = [80, 95, 60, 110, 72, 88, 101, 66, 93, 79]
        base = M.true_prob(vals, 89.5, 1.0)
        tough = M.true_prob(vals, 89.5, 0.9)
        soft = M.true_prob(vals, 89.5, 1.1)
        self.assertTrue(tough["p"] < base["p"] < soft["p"])
        self.assertAlmostEqual(base["hit"], 0.4)

    def test_poisson_td(self):
        r = M.true_prob([1, 0, 1, 2, 0, 1, 0, 1], 0.5, 1.0, poisson=True)
        self.assertTrue(0.5 < r["p"] < 0.75)


class Parsing(unittest.TestCase):
    def test_parse_market(self):
        m = {"title": "Josh Cuevas: 50+ receiving yards", "floor_strike": 49.5,
             "ticker": "KXNFLRECYDS-26OCT25CINBAL-BALJCUEVAS85-50"}
        p = M.parse_market(m)
        self.assertEqual((p["player"], p["line"], p["code"]), ("Josh Cuevas", 49.5, "BALJCUEVAS85"))
        g = {"home": "BAL", "away": "CIN"}
        self.assertEqual(M.resolve_team(p["code"], g), "BAL")
        self.assertEqual(M.resolve_team("GBCWATSON9", {"home": "GB", "away": "DAL"}), "GB")
        self.assertEqual(M.resolve_team("GSWSCURRY30", {"home": "GS", "away": "LAL"}), "GS")

    def test_parse_market_no_strike(self):
        p = M.parse_market({"title": "LeBron James: 25+ points", "ticker": "KXNBAPTS-26DEC08LALBOS-LALLJAMES23-25"})
        self.assertEqual(p["line"], 24.5)

    def test_match_game(self):
        start = datetime(2026, 10, 25, 17, 0, tzinfo=timezone.utc)
        g = {"id": "1", "home": "BAL", "away": "CIN", "et_date": "26OCT25", "start": start}
        self.assertIs(M.match_game("KXNFLRECYDS-26OCT25CINBAL", [g]), g)
        w = {"id": "2", "home": "WSH", "away": "DAL", "et_date": "26OCT25", "start": start}
        self.assertIs(M.match_game("KXNFLRECYDS-26OCT25DALWAS", [w]), w)
        self.assertIs(M.match_game("KXNFLRECYDS-26OCT26CINBAL", [g]), g)   # 1-day slip allowed
        self.assertIsNone(M.match_game("KXNFLRECYDS-26OCT28CINBAL", [g]))

    def test_gamelog(self):
        j = {"names": ["points", "totalRebounds", "assists", "threePointFieldGoalsMade-threePointFieldGoalsAttempted"],
             "events": {"a": {"gameDate": "2026-12-01"}, "b": {"gameDate": "2026-12-03"}, "c": {"gameDate": "2026-10-01"}},
             "seasonTypes": [
                 {"displayName": "2026-27 Regular Season", "categories": [{"events": [
                     {"eventId": "a", "stats": ["30", "8", "5", "4-9"]},
                     {"eventId": "b", "stats": ["22", "10", "7", "2-6"]}]}]},
                 {"displayName": "2026-27 Preseason", "categories": [{"events": [
                     {"eventId": "c", "stats": ["10", "2", "1", "0-2"]}]}]}]}
        p = M.parse_gamelog(j)
        self.assertEqual(len(p["rows"]), 2)
        self.assertEqual(M.stat_values(p, {"stats": ["threePointFieldGoalsMade"]}, 10), [2.0, 4.0])
        self.assertEqual(M.stat_values(p, {"stats": ["points"]}, 10), [22.0, 30.0])


class EndToEnd(unittest.TestCase):
    """Full run against canned API responses, checks windows, edges and moves."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        with open(os.path.join(self.tmp, "config.json"), "w") as f:
            json.dump({"leagues": ["NFL"]}, f)
        self.root = M.ROOT
        M.ROOT = self.tmp
        self.now = datetime.now(timezone.utc)
        self.start = (self.now + timedelta(hours=5, minutes=50)).replace(second=0, microsecond=0)
        self.et = self.start.astimezone(M.ET).strftime("%y%b%d").upper()   # Kalshi's ticker date stays fixed
        self.ask = 0.40

    def tearDown(self):
        M.ROOT = self.root
        shutil.rmtree(self.tmp)

    def fake(self, url):
        et = self.et
        if "/series?" in url:
            return {"series": [{"ticker": "KXNFLRECYDS", "title": "Pro Football Receiving Yards"},
                               {"ticker": "KXNFLWINS", "title": "Pro football exact wins"}]}
        if "/markets?" in url:
            return {"markets": [{
                "ticker": f"KXNFLRECYDS-{et}DALGB-GBCWATSON9-70", "event_ticker": f"KXNFLRECYDS-{et}DALGB",
                "title": "Christian Watson: 70+ receiving yards", "floor_strike": 69.5,
                "yes_bid_dollars": f"{self.ask - 0.01:.2f}", "yes_ask_dollars": f"{self.ask:.2f}",
                "no_ask_dollars": f"{1 - self.ask + 0.01:.2f}", "last_price_dollars": f"{self.ask:.2f}", "volume_fp": "1200.00"}],
                "cursor": ""}
        if "scoreboard" in url:
            return {"events": [{"id": "999", "date": self.start.strftime("%Y-%m-%dT%H:%MZ"), "competitions": [{
                "competitors": [{"homeAway": "home", "team": {"abbreviation": "GB"}},
                                {"homeAway": "away", "team": {"abbreviation": "DAL"}}],
                "venue": {"indoor": False, "address": {"city": "Green Bay", "state": "WI"}}}]}]}
        if "/search?" in url and "espn" in url:
            return {"items": [{"id": "1", "type": "player", "league": "nfl", "displayName": "Christian Watson",
                               "teamRelationships": [{"core": {"abbreviation": "GB"}}]}]}
        if "gamelog" in url:
            yds = [88, 72, 95, 40, 110, 76, 81, 64, 102, 70]
            return {"names": ["receptions", "receivingYards"],
                    "events": {str(i): {"gameDate": f"2026-11-{10 + i:02d}"} for i in range(len(yds))},
                    "seasonTypes": [{"displayName": "Regular Season", "categories": [{"events": [
                        {"eventId": str(i), "stats": ["5", str(y)]} for i, y in enumerate(yds)]}]}]}
        if "standings" in url:
            return {"children": [{"standings": {"entries": [
                {"team": {"abbreviation": "DAL"}, "stats": [{"name": "pointsAgainst", "value": 330}, {"name": "gamesPlayed", "value": 12}]},
                {"team": {"abbreviation": "GB"}, "stats": [{"name": "pointsAgainst", "value": 230}, {"name": "gamesPlayed", "value": 12}]}]}}]}
        if "injuries" in url:
            return {"injuries": []}
        if "geocoding" in url:
            return {"results": [{"latitude": 44.5, "longitude": -88.0, "admin1": "Wisconsin"}]}
        if "open-meteo.com/v1/forecast" in url:
            hh = self.start.strftime("%Y-%m-%dT%H:00")
            return {"hourly": {"time": [hh], "temperature_2m": [28], "precipitation": [0.0],
                               "wind_speed_10m": [8], "wind_gusts_10m": [14]}}
        raise AssertionError("unexpected url " + url)

    def run_once(self):
        M._cache.clear()
        orig = M.get_json
        M.get_json = lambda url, retries=2: self.fake(url)
        try:
            sys.argv = ["monitor.py"]
            M.main()
        finally:
            M.get_json = orig

    def test_windows_edges_moves(self):
        self.run_once()
        snaps = open(os.path.join(self.tmp, "data", "snapshots.csv")).read().splitlines()
        self.assertEqual(len(snaps), 2)  # header + 1 prop, 6h window
        self.assertIn(",6h,", snaps[1])
        self.assertIn("EDGE", snaps[1])  # ~80% hit rate vs 40c ask, soft DAL defense
        self.assertIn("Christian Watson", open(os.path.join(self.tmp, "EDGES.md")).read())

        self.run_once()  # same window again: nothing new
        self.assertEqual(len(open(os.path.join(self.tmp, "data", "snapshots.csv")).read().splitlines()), 2)

        self.start = self.now + timedelta(hours=2, minutes=50)  # now inside the 3h window, price moved
        self.ask = 0.55
        self.run_once()
        rows = open(os.path.join(self.tmp, "data", "snapshots.csv")).read().splitlines()
        self.assertEqual(len(rows), 3)
        self.assertIn(",3h,", rows[2])
        moves = open(os.path.join(self.tmp, "MOVES.md")).read()
        self.assertIn("6h → 3h", moves)
        self.assertIn("+15.0", moves)



class SportsbookOdds(unittest.TestCase):
    DATA = {"bookmakers": [
        {"key": "draftkings", "markets": [
            {"key": "player_assists_alternate", "outcomes": [
                {"name": "Over", "description": "A B", "point": 1.5, "price": 900},
                {"name": "Under", "description": "A B", "point": 1.5, "price": -2000}]},
            {"key": "player_points_alternate", "outcomes": [
                {"name": "Over", "description": "J K", "point": 2.5, "price": 400}]}]},
        {"key": "fanduel", "markets": [
            {"key": "player_assists_alternate", "outcomes": [
                {"name": "Over", "description": "A B", "point": 1.5, "price": 1000},
                {"name": "Under", "description": "A B", "point": 1.5, "price": -2500}]}]},
        {"key": "betmgm", "markets": [
            {"key": "player_goal_scorer_anytime", "outcomes": [
                {"name": "Yes", "description": "C D", "price": 150}]}]}]}

    def test_no_vig_consensus(self):
        import odds as O
        p, n = O.book_over_pct(self.DATA, "KXNHLAST", "A B", "1.5")
        self.assertEqual(n, 2)
        self.assertAlmostEqual(p, 9.07, delta=0.01)   # two-sided, vig removed (median of 9.50 and 8.64)
        p, n = O.book_over_pct(self.DATA, "KXNHLPTS", "J K", "2.5")
        self.assertAlmostEqual(p, 20 / 1.05, delta=0.01)   # one-sided Over: assumed margin removed
        p, n = O.book_over_pct(self.DATA, "KXNHLANYGOAL", "C D", "0.5")
        self.assertAlmostEqual(p, 40 / 1.05, delta=0.01)
        self.assertEqual(O.book_over_pct(self.DATA, "KXNHLAST", "A B", "2.5"), (None, 0))

    def test_books_drive_safest(self):
        import tracker as T
        base = {"snapshot": "12h", "league": "NHL", "start_pt": "2026-12-08 19:00", "game": "EDM @ VAN",
                "games_used": "15", "weather": "Indoor", "flag": "", "best_side": "", "hit_rate_pct": "0"}
        a = dict(base, player="A B", prop="2+ assists", line="1.5", yes_ask_c="8", no_ask_c="90", true_pct="5",
                 ticker="KXNHLAST-26DEC08EDMVAN-EDMAB1-2")   # model 95% NO
        j = dict(base, player="J K", prop="3+ points", line="2.5", yes_ask_c="10", no_ask_c="91", true_pct="8",
                 ticker="KXNHLPTS-26DEC08EDMVAN-EDMJK5-3")   # model 92% NO
        # no odds: no pick (Dec 26: books required)
        self.assertIsNone(T.safest([a, j]))
        # with the fallback switched on: model-only pick (highest model)
        T.REQUIRE_BOOKS = False
        try:
            self.assertEqual(T.safest([a, j])[0]["player"], "A B")
            self.assertIsNone(T.safest([a, j])[5])
        finally:
            T.REQUIRE_BOOKS = True
        # books at or above the ask pass; one point below no longer does
        self.assertIsNone(T.safest([j], {(j["ticker"], "NO"): (90.5, 3)}))
        self.assertEqual(T.safest([j], {(j["ticker"], "NO"): (91.0, 3)})[0]["player"], "J K")
        # books say A B under is only 90% (< 93c - 1) and J K under 95%: J K wins
        books = {(a["ticker"], "NO"): (87.0, 3), (j["ticker"], "NO"): (95.0, 4)}
        s = T.safest([a, j], books)
        self.assertEqual((s[0]["player"], s[5]), ("J K", (95.0, 4)))
        # books price a candidate but disagree with all of them: no pick
        self.assertIsNone(T.safest([a, j], {(a["ticker"], "NO"): (88.0, 2)}))
        # end to end through queue() with a stubbed odds lookup
        orig = T.odds_lookup
        T.odds_lookup = lambda lg, g, st, c: books
        try:
            q = []
            T.queue(q, [a, j], datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc))
        finally:
            T.odds_lookup = orig
        self.assertEqual(q[0]["row"][4], "J K Under 2.5 Points (No on 3+)")
        self.assertIn("Sportsbooks agree: 95.0% no-vig across 4 books", q[0]["row"][19])
        self.assertEqual(q[0]["book_pct"], 95.0)
        # multiple per game: both pass the books -> both logged, best first; a rerun adds nothing
        both = {(a["ticker"], "NO"): (94.0, 3), (j["ticker"], "NO"): (95.0, 4)}
        T.odds_lookup = lambda lg, g, st, c: {k: v for k, v in both.items() if k in {(r["ticker"], sd) for r, sd in c}}
        try:
            q = []
            when = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)
            self.assertEqual(T.queue(q, [a, j], when), 2)
            self.assertEqual(T.queue(q, [a, j], when), 0)
        finally:
            T.odds_lookup = orig
        self.assertEqual([e["row"][4].split(" ")[0] for e in q], ["J", "A"])

    def test_sportsgameodds_parse(self):
        import odds as O
        ev = {"eventID": "e1", "teams": {"home": {"names": {"long": "Vancouver Canucks"}},
                                         "away": {"names": {"long": "Edmonton Oilers"}}},
              "players": {"AB_1_NHL": {"name": "A B"}},
              "odds": {
                  "goals+assists-AB_1_NHL-game-ou-over": {
                      "statID": "goals+assists", "statEntityID": "AB_1_NHL", "playerID": "AB_1_NHL", "periodID": "game",
                      "betTypeID": "ou", "sideID": "over",
                      "byBookmaker": {"draftkings": {"odds": "-150", "overUnder": "0.5", "available": True,
                                                     "altLines": [{"odds": "+400", "overUnder": "2.5", "available": True}]},
                                      "fanduel": {"odds": "+450", "overUnder": "2.5", "available": True}}},
                  "goals+assists-AB_1_NHL-game-ou-under": {
                      "statID": "goals+assists", "statEntityID": "AB_1_NHL", "playerID": "AB_1_NHL", "periodID": "game",
                      "betTypeID": "ou", "sideID": "under",
                      "byBookmaker": {"fanduel": {"odds": "-700", "overUnder": "2.5", "available": True}}},
                  "points-AB_1_NHL-game-ou-over": {   # SGO NHL "points" = goals: must not count as points
                      "statID": "points", "statEntityID": "AB_1_NHL", "playerID": "AB_1_NHL", "periodID": "game",
                      "betTypeID": "ou", "sideID": "over",
                      "byBookmaker": {"draftkings": {"odds": "+900", "overUnder": "2.5", "available": True}}}}}
        O._nick["NHL"] = {"EDM": "oilers", "VAN": "canucks"}
        self.assertIs(O.sgo_find_event([ev], "NHL", "EDM @ VAN"), ev)
        self.assertIsNone(O.sgo_find_event([ev], "NHL", "VAN @ EDM"))
        self.assertIs(O.sgo_find_event([ev], "NHL", "UTA @ VAN"), ev)   # unknown away nickname, home matches
        p, n = O.sgo_over_pct(ev, "KXNHLPTS", "A B", "2.5")
        self.assertEqual(n, 2)   # DK alt line (one-sided) + FD two-sided
        dk, fd = 20 / 1.05, (1 / 5.5) / (1 / 5.5 + 0.875)
        self.assertAlmostEqual(p, (dk / 100 + fd) / 2 * 100, delta=0.01)
        p, n = O.sgo_over_pct(ev, "KXNHLGOAL", "A B", "2.5")
        self.assertAlmostEqual(p, 10 / 1.05, delta=0.01)

    def test_no_key_means_no_calls(self):
        import odds as O
        os.environ.pop("ODDS_API_KEY", None)
        os.environ.pop("SGO_API_KEY", None)
        self.assertEqual(O.book_pct("NHL", "EDM @ VAN", "2026-12-08 19:00", [({"ticker": "X"}, "NO")]), {})


class ShotsOnGoal(unittest.TestCase):
    def ev(self):
        def odd(side, books):
            return {"statID": "shots_onGoal", "playerID": "KK_1_NHL", "statEntityID": "KK_1_NHL", "periodID": "game",
                    "betTypeID": "ou", "sideID": side, "byBookmaker": books}
        return {"teams": {"home": {"names": {"long": "Minnesota Wild"}}, "away": {"names": {"long": "Winnipeg Jets"}}},
                "players": {"KK_1_NHL": {"name": "Kirill Kaprizov"}},
                "odds": {"shots_onGoal-KK_1_NHL-game-ou-over": odd("over", {
                            "draftkings": {"odds": "-130", "overUnder": "3.5", "deeplink": "https://dk/x",
                                           "altLines": [{"odds": "-900", "overUnder": "1.5"}]},
                            "fanduel": {"odds": "-125", "overUnder": "3.5", "altLines": [{"odds": "-900", "overUnder": "1.5"}]}}),
                         "shots_onGoal-KK_1_NHL-game-ou-under": odd("under", {
                            "draftkings": {"odds": "+100", "overUnder": "3.5", "altLines": [{"odds": "+700", "overUnder": "1.5"}]},
                            "fanduel": {"odds": "-105", "overUnder": "3.5", "altLines": [{"odds": "+700", "overUnder": "1.5"}]}})}}

    def test_pick_and_grade(self):
        import sog as S
        ev = self.ev()
        ls = S.lines_for(ev, "Kirill Kaprizov")
        self.assertEqual(sorted(ls), [1.5, 3.5])
        info = {"names": ["goals", "shotsTotal"], "rows": [{"date": "2026-12-01T01:00Z", "stats": ["0", str(v)]}
                                                          for v in [4, 5, 3, 6, 4, 2, 5, 4, 3, 5, 6, 4, 3, 4, 5]]}
        picks = S.picks_for_game(ev, ["Kirill Kaprizov"], {"kirillkaprizov": info})
        self.assertEqual(len(picks), 1)
        c = picks[0]
        self.assertEqual((c["side"], c["line"], c["book"], c["american"]), ("over", 1.5, "draftkings", "-900"))
        self.assertGreaterEqual(c["fair"], 85)
        e = S._entry(c, "NHL", "WPG @ MIN", "2026-12-12 12:30", "12h", 1)
        self.assertEqual(e["row"][4], "Kirill Kaprizov Over 1.5 Shots on Goal")
        self.assertEqual((e["row"][12], e["row"][7], len(e["row"])), ("DK", "Sportsbook API", 22))
        # grade from the game log
        info2 = {"names": ["goals", "shotsTotal"], "rows": [{"date": "2026-12-12T20:30:00Z", "stats": ["1", "4"]}]}
        orig = S.M.player_logs
        S.M.player_logs = lambda L, names: {"kirillkaprizov": info2}
        try:
            q = [e]
            self.assertEqual(S.settle(q, datetime(2026, 12, 13, 6, 0, tzinfo=timezone.utc)), 1)
        finally:
            S.M.player_logs = orig
        self.assertEqual((q[0]["result"], q[0]["row"][16], q[0]["row"][17]), ("Win", "Win", "4"))

class Actuals(unittest.TestCase):
    def test_fill_actuals_from_game_log(self):
        import tracker as T
        row = ["12/28/2026", "NBA", "MIN @ DEN", "Rebounds", "Jamal Murray 2+ Rebounds", "Over", "-1011", "Kalshi API",
               "Book-Backed", "", "15", "Not Placed", "Kalshi", "", "", "", "Win", "", "", "note", "INDOOR", "link"]
        e = {"key": "K|YES", "ticker": "KXNBAREB-26DEC28MINDEN-DENJMURRAY27-2", "side": "YES", "kind": "SAFEST",
             "start_pt": "2026-12-28 19:30", "result": "Win", "row": row}
        info = {"names": ["minutes", "totalRebounds", "assists"],
                "rows": [{"date": "2026-12-29T03:30:00Z", "stats": ["37", "4", "9"]},
                         {"date": "2026-12-27T03:00:00Z", "stats": ["30", "7", "5"]}]}
        orig = T.M.player_logs
        T.M.player_logs = lambda L, names: {"jamalmurray": info}
        try:
            q = [e]
            self.assertEqual(T.fill_actuals(q, datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)), 1)
            self.assertEqual(q[0]["row"][17], "4")
            self.assertEqual(T.fill_actuals(q, datetime(2026, 12, 29, 13, 0, tzinfo=timezone.utc)), 0)
        finally:
            T.M.player_logs = orig

    def test_fill_close(self):
        import tracker as T
        row = [""] * 22
        row[19] = "Kalshi API monitor (SAFEST), 12h before start. YES ask 88¢ (implied 88%); stuff."
        e = {"ticker": "KXNBAAST-26DEC28CLEBOS-CLEJHARDEN1-4", "side": "YES", "start_pt": "2026-12-28 17:00",
             "result": "Win", "row": row}
        orig = T.close_price
        T.close_price = lambda t, s, st: 91
        try:
            q = [e]
            self.assertEqual(T.fill_close(q, datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)), 1)
            self.assertEqual((q[0]["close_c"], q[0]["clv"]), (91, 3))
            self.assertIn("Price at game time: 91¢ (+3¢ vs pick).", q[0]["row"][19])
            self.assertEqual(T.fill_close(q, datetime(2026, 12, 29, 13, 0, tzinfo=timezone.utc)), 0)
        finally:
            T.close_price = orig


if __name__ == "__main__":
    unittest.main()


class Features(unittest.TestCase):
    def test_projection_and_defense(self):
        import random
        import features as F
        tmp = tempfile.mkdtemp()
        c = F.BoxCache(tmp, M.LEAGUES["NBA"])
        keys = ["minutes", "points", "fieldGoalsMade-fieldGoalsAttempted", "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                "freeThrowsMade-freeThrowsAttempted", "rebounds", "assists", "turnovers", "steals", "blocks",
                "offensiveRebounds", "defensiveRebounds", "fouls", "plusMinus"]

        def summ(date, roster):
            pl = []
            for team, players in roster.items():
                ath = [{"athlete": {"id": n, "displayName": n, "position": {"abbreviation": pos}}, "didNotPlay": mins == 0,
                        "stats": [str(mins), str(pts), "5-10", "2-5", "1-1", "6", "4", "1", "1", "0", "1", "5", "2", "+3"] if mins else []}
                       for n, pos, mins, pts in players]
                pl.append({"team": {"abbreviation": team, "id": team}, "statistics": [{"keys": keys, "athletes": ath}]})
            return {"header": {"competitions": [{"date": date, "competitors": [
                {"homeAway": "home", "team": {"abbreviation": "ATL"}}, {"homeAway": "away", "team": {"abbreviation": "BOS"}}]}]},
                "boxscore": {"players": pl}}

        random.seed(1)
        for d in range(1, 13):
            g = c._compact(str(d), summ(f"2026-11-{d:02d}T23:00Z", {
                "BOS": [("Tatum", "F", 36, random.randint(18, 34)), ("Brown", "G", 34, 22), ("White", "G", 30, 14)],
                "ATL": [("Young", "G", 35, 25), ("Johnson", "F", 33, 20)]}))
            c.games[g["id"]] = g
        ft = F.Features(c, "2026-11-20T08:00Z")
        self.assertEqual(ft.player_team_pos("Tatum"), ("BOS", "F"))
        self.assertAlmostEqual(ft.vacated_share("BOS", ["Brown"], "min"), 0.34)
        base = F.project(ft, "Tatum", "KXNBAPTS", 24.5, "ATL")
        bumped = F.project(ft, "Tatum", "KXNBAPTS", 24.5, "ATL", vacated=0.3)
        self.assertGreater(bumped["p"], base["p"])
        self.assertIsNone(F.project(F.Features(c, "2026-11-02T08:00Z"), "Tatum", "KXNBAPTS", 24.5, "ATL"))
        shutil.rmtree(tmp)


class Paper(unittest.TestCase):
    def test_place_settle_report(self):
        import paper as P
        now = datetime(2026, 12, 9, 2, 0, tzinfo=timezone.utc)
        rows = [{"snapshot": "1h", "league": "NHL", "yes_ask_c": 20, "flag": "", "start_pt": "2026-12-08 19:00",
                 "game": "EDM @ VAN", "player": "Connor McDavid", "prop": "1+ goals", "ticker": "KXNHLGOAL-26DEC08EDMVAN-EDMCMCDAVID97-1"},
                {"snapshot": "1h", "league": "NHL", "yes_ask_c": 40, "flag": "", "start_pt": "2026-12-08 19:00",
                 "game": "EDM @ VAN", "player": "Leon Draisaitl", "prop": "2+ points", "ticker": "KXNHLPTS-26DEC08EDMVAN-EDMLDRAISAITL29-2"},
                {"snapshot": "3h", "league": "NHL", "yes_ask_c": 40, "flag": "", "start_pt": "2026-12-08 19:00",
                 "game": "EDM @ VAN", "player": "X Y", "prop": "1+ points", "ticker": "KXNHLPTS-X-1"}]
        ledger = []
        self.assertEqual(P.place(ledger, rows, now), 2)
        self.assertEqual(P.place(ledger, rows, now), 0)   # no duplicates
        self.assertEqual(ledger[0]["contracts"], P.size(0.2))
        self.assertGreaterEqual(ledger[0]["contracts"] * 0.8 - ledger[0]["fee"], 10)
        orig = M.get_many
        M.get_many = lambda urls, workers=8: [{"market": {"result": "yes", "status": "finalized"}},
                                              {"market": {"result": "no", "status": "finalized"}}]
        try:
            later = now + timedelta(hours=6)
            self.assertEqual(P.settle(ledger, later), 2)
        finally:
            M.get_many = orig
        self.assertEqual(ledger[0]["status"], "won")
        self.assertAlmostEqual(ledger[0]["pnl"], ledger[0]["contracts"] - ledger[0]["stake"] - ledger[0]["fee"], places=2)
        self.assertEqual(ledger[1]["pnl"], round(-ledger[1]["stake"] - ledger[1]["fee"], 2))
        tmp = tempfile.mkdtemp()
        P.write_md(ledger, os.path.join(tmp, "PAPER.md"), later)
        txt = open(os.path.join(tmp, "PAPER.md")).read()
        self.assertIn("NHL_YES", txt)
        self.assertIn("Connor McDavid", txt)
        shutil.rmtree(tmp)


class Tracker(unittest.TestCase):
    def test_queue_picks(self):
        import tracker as T
        self.addCleanup(setattr, T, 'REQUIRE_BOOKS', True)
        T.REQUIRE_BOOKS = False   # these check queueing, not the book rule
        now = datetime(2026, 12, 9, 2, 0, tzinfo=timezone.utc)
        base = {"snapshot": "1h", "league": "NHL", "start_pt": "2026-12-08 19:00", "game": "EDM @ VAN",
                "games_used": "15", "line": "1.5", "weather": "Indoor"}
        rows = [dict(base, player="A B", prop="2+ assists", yes_ask_c="8", no_ask_c="90", true_pct="6.4",
                     hit_rate_pct="0", flag="", best_side="NO (under)", ticker="KXNHLAST-26DEC08EDMVAN-EDMAB1-2"),
                dict(base, player="C D", prop="1+ goals", yes_ask_c="36", no_ask_c="66", true_pct="41",
                     hit_rate_pct="50", flag="EDGE", best_side="YES (over)", ticker="KXNHLGOAL-26DEC08EDMVAN-EDMCD2-1"),
                dict(base, player="E F", prop="1+ points", yes_ask_c="97", no_ask_c="4", true_pct="99",
                     hit_rate_pct="100", flag="", best_side="", ticker="KXNHLPTS-26DEC08EDMVAN-EDMEF3-1")]
        q = []
        self.assertEqual(T.queue(q, rows, now), 1)   # safest only; edge flags are not logged
        self.assertEqual(T.queue(q, rows, now), 0)   # no duplicates
        T.LOG_EDGES = True
        self.assertEqual(T.queue(q, rows, now), 1)
        T.LOG_EDGES = False
        safe = q[0]
        self.assertEqual(safe["kind"], "SAFEST")
        self.assertEqual(safe["row"][4], "A B Under 1.5 Assists (No on 2+)")
        self.assertEqual(safe["row"][6], "-900")
        self.assertEqual(len(safe["row"]), 22)
        self.assertEqual(q[1]["row"][4], "C D 1+ Goals")
        self.assertEqual(T.american(0.36), "+178")

    def test_one_safest_per_game_across_snapshots(self):
        import tracker as T
        self.addCleanup(setattr, T, 'REQUIRE_BOOKS', True)
        T.REQUIRE_BOOKS = False   # these check queueing, not the book rule
        now = datetime(2026, 12, 9, 0, 0, tzinfo=timezone.utc)
        base = {"league": "NHL", "start_pt": "2026-12-08 19:00", "game": "EDM @ VAN", "games_used": "15",
                "line": "1.5", "weather": "Indoor", "flag": "", "best_side": "", "hit_rate_pct": "0"}
        r3 = dict(base, snapshot="3h", player="A B", prop="2+ assists", yes_ask_c="8", no_ask_c="90", true_pct="6.4",
                  ticker="KXNHLAST-26DEC08EDMVAN-EDMAB1-2")
        r1 = dict(base, snapshot="1h", player="G H", prop="2+ goals", yes_ask_c="6", no_ask_c="90", true_pct="5.0",
                  ticker="KXNHLGOAL-26DEC08EDMVAN-EDMGH4-2")
        q = []
        self.assertEqual(T.queue(q, [r3], now), 1)
        self.assertIn("3h before start", q[0]["row"][19])
        self.assertEqual(T.queue(q, [r1], now), 0)   # game already has its safest bet

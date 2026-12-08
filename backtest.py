#!/usr/bin/env python3
"""
Backtest the prop model on settled Kalshi star player props.

For each settled prop in the last N days:
  - price  = Kalshi YES bid/ask from the hourly candle closing ~H hours before game start
  - model  = monitor.true_prob using ONLY the player's games before that date
  - result = how the market settled (yes / no)

Known look-ahead and gaps (stated in the report too):
  - defense factor uses today's standings, not standings as of the game date
  - star status uses the player's current-season averages
  - no historical injury or weather data, so those adjustments are off in the backtest

Writes BACKTEST.md and data/backtest.csv.  Usage: python backtest.py --days 21 --hours-before 1
"""
import argparse
import csv
import math
import os
import random
import sys
import time
import urllib.parse
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import monitor as M

ROOT = os.path.dirname(os.path.abspath(__file__))


def settled_markets(series, since_ts):
    out, cursor = [], ""
    for _ in range(40):
        q = {"series_ticker": series, "status": "settled", "limit": 1000, "min_settled_ts": since_ts}
        if cursor:
            q["cursor"] = cursor
        d = M.get_json(f"{M.KALSHI}/markets?{urllib.parse.urlencode(q)}") or {}
        out += d.get("markets", [])
        cursor = d.get("cursor") or ""
        if not cursor:
            break
    return out


def games_between(L, start, end):
    days, d = [], start
    while d <= end + timedelta(days=1):
        days.append(d.astimezone(M.ET).strftime("%Y%m%d"))
        d += timedelta(days=1)
    pages = M.get_many([f"https://site.api.espn.com/apis/site/v2/sports/{L['sport']}/{L['league']}/scoreboard?dates={x}" for x in days])
    games = {}
    for j in pages:
        for e in (j or {}).get("events", []):
            c = (e.get("competitions") or [{}])[0]
            home = away = ""
            for t in c.get("competitors", []):
                if t.get("homeAway") == "home":
                    home = t["team"]["abbreviation"]
                else:
                    away = t["team"]["abbreviation"]
            st = datetime.fromisoformat(e["date"].replace("Z", "+00:00"))
            games[e["id"]] = {"id": e["id"], "name": f"{away} @ {home}", "start": st, "home": home, "away": away,
                              "et_date": st.astimezone(M.ET).strftime("%y%b%d").upper(), "indoor": True, "city": "", "state": ""}
    return list(games.values())


def candle_price(series, ticker, ts):
    """YES bid/ask from the hourly candle that closed at or just before ts."""
    q = urllib.parse.urlencode({"start_ts": ts - 6 * 3600, "end_ts": ts, "period_interval": 60})
    j = M.get_json(f"{M.KALSHI}/series/{series}/markets/{ticker}/candlesticks?{q}")
    if not j or not j.get("candlesticks"):
        j = M.get_json(f"{M.KALSHI}/historical/markets/{ticker}/candlesticks?{q}")
    cs = [c for c in (j or {}).get("candlesticks", []) if c.get("end_period_ts", 0) <= ts]
    for c in reversed(cs):
        b = (c.get("yes_bid") or {}).get("close_dollars")
        a = (c.get("yes_ask") or {}).get("close_dollars")
        if a not in (None, "") and b not in (None, ""):
            a, b = float(a), float(b)
            if 0 < a <= 1 and 0 <= b < 1 and a > b:
                return b, a
    return None


def rows_before(info, when):
    cut = when.strftime("%Y-%m-%d")
    return {**info, "rows": [r for r in info["rows"] if r["date"][:10] < cut]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=21)
    ap.add_argument("--hours-before", type=float, default=1)
    ap.add_argument("--max-markets", type=int, default=1500)
    args = ap.parse_args()
    cfg = M.load_config()
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=args.days)
    rows = []

    for lg in [x.upper() for x in cfg["leagues"] if x.upper() in M.LEAGUES]:
        L = M.LEAGUES[lg]
        markets = []
        for s in M.DEFAULT_SERIES[lg]:
            ms = settled_markets(s, int(since.timestamp()))
            M.log(f"{lg} {s}: {len(ms)} settled markets")
            for m in ms:
                if m.get("result") in ("yes", "no"):
                    markets.append((s, m))
        games = games_between(L, since - timedelta(days=1), now)
        defense = M.defense_factors(L)

        items = []
        for s, m in markets:
            g = M.match_game(m.get("event_ticker"), games)
            p = M.parse_market(m)
            pd = M.prop_def(L, f"{m.get('yes_sub_title', '')} {m.get('title', '')}") or M.prop_def(L, s)
            if not (g and p and pd) or g["start"] > now:
                continue
            p.update(series=s, m=m, d=pd, g=g, team_code=M.resolve_team(p["code"], g))
            items.append(p)
        M.log(f"{lg}: {len(items)} settled props matched to games")

        logs = M.player_logs(L, [p["player"] for p in items])
        stars = {n for n, info in logs.items()
                 if M.is_star(info, cfg["star_thresholds"].get(lg, {}), cfg["games_sample"])}
        items = [p for p in items if M.norm(p["player"]) in stars]
        random.seed(7)
        if len(items) > args.max_markets:
            items = random.sample(items, args.max_markets)
        M.log(f"{lg}: {len(items)} star props to price")

        ts = [int((p["g"]["start"] - timedelta(hours=args.hours_before)).timestamp()) for p in items]
        # fetch candles with modest concurrency to respect rate limits
        from concurrent.futures import ThreadPoolExecutor
        t0 = time.time()
        jobs = [(p["series"], p["m"]["ticker"], t) for p, t in zip(items, ts)]
        prices = []
        with ThreadPoolExecutor(max_workers=8) as ex:
            for i in range(0, len(jobs), 200):
                prices += list(ex.map(lambda a: candle_price(*a), jobs[i:i + 200]))
                M.log(f"{lg}: priced {len(prices)}/{len(jobs)} ({sum(1 for x in prices if x)} with prices) in {time.time() - t0:.0f}s")

        for p, pr in zip(items, prices):
            if not pr:
                continue
            bid, ask = pr
            info = logs.get(M.norm(p["player"]))
            if not info:
                continue
            past = rows_before(info, p["g"]["start"].astimezone(M.ET))
            g = p["g"]
            opp = g["away"] if M.same_team(p["team_code"], g["home"]) else g["home"] if M.same_team(p["team_code"], g["away"]) else ""
            dF = defense.get(opp, 1.0)
            vals = M.stat_values(past, p["d"], cfg["games_sample"])
            if len(vals) < 3:
                continue
            res = M.true_prob(vals, p["line"], dF, p["d"]["poisson"])
            rows.append({
                "league": lg, "date": g["start"].astimezone(M.PT).strftime("%Y-%m-%d"), "game": g["name"],
                "player": p["player"], "prop": p["prop"], "kind": p["series"], "line": p["line"],
                "yes_bid": bid, "yes_ask": ask, "no_ask": round(1 - bid, 4), "model_yes": round(res["p"], 4),
                "hit_rate": round(res["hit"], 4), "games": len(vals), "def": round(dF, 3),
                "result": 1 if p["m"]["result"] == "yes" else 0,
            })
        M.log(f"{lg}: {sum(1 for r in rows if r['league'] == lg)} props scored")

    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "backtest.csv"), "w", newline="") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    report(rows, args, cfg)


# ------------------------------------------------------------------------------------------------

def picks(rows, cfg, edge_min=5, lo=0.05, hi=0.95, min_games=None):
    """The side the live monitor would flag, priced at the ask."""
    mg = cfg["min_games"] if min_games is None else min_games
    out = []
    for r in rows:
        ey = r["model_yes"] - r["yes_ask"]
        en = (1 - r["model_yes"]) - r["no_ask"]
        cands = []
        if lo <= r["yes_ask"] <= hi:
            cands.append(("YES", ey, r["yes_ask"], r["model_yes"], r["result"] == 1))
        if lo <= r["no_ask"] <= hi:
            cands.append(("NO", en, r["no_ask"], 1 - r["model_yes"], r["result"] == 0))
        if not cands or r["games"] < mg:
            continue
        side, edge, price, model, won = max(cands, key=lambda c: c[1])
        if edge * 100 >= edge_min:
            out.append({**r, "side": side, "edge": edge, "price": price, "model": model, "won": won})
    return out


def live_picks(rows, cfg):
    """Exactly the live monitor's current rules: blend with market, edge window, one per player/stat/game."""
    w, out = cfg["model_weight"], {}
    for r in rows:
        if r["games"] < cfg["min_games"]:
            continue
        p = w * r["model_yes"] + (1 - w) * r["mid"]
        lo, hi = cfg["min_price_cents"] / 100, cfg["max_price_cents"] / 100
        c = []
        if lo <= r["yes_ask"] <= hi:
            c.append(("YES", p - r["yes_ask"], r["yes_ask"], p, r["result"] == 1))
        if lo <= r["no_ask"] <= hi:
            c.append(("NO", (1 - p) - r["no_ask"], r["no_ask"], 1 - p, r["result"] == 0))
        if not c:
            continue
        side, edge, price, model, won = max(c, key=lambda x: x[1])
        if not (cfg["edge_threshold_pts"] <= edge * 100 <= cfg["edge_max_pts"]):
            continue
        k = (r["player"], r["game"], r["kind"])
        if k not in out or edge > out[k]["edge"]:
            out[k] = {**r, "side": side, "edge": edge, "price": price, "model": model, "won": won}
    return list(out.values())


def summarize(ps):
    n = len(ps)
    if not n:
        return {"n": 0}
    wins = sum(p["won"] for p in ps)
    cost = sum(p["price"] for p in ps)
    profit = sum((1 - p["price"]) if p["won"] else -p["price"] for p in ps)
    # crude fee estimate: Kalshi taker fee ~ 0.07 * p * (1-p) per contract, rounded up to the cent
    fees = sum(math.ceil(7 * p["price"] * (1 - p["price"])) / 100 for p in ps)
    return {"n": n, "hit": wins / n, "avg_price": cost / n, "avg_model": sum(p["model"] for p in ps) / n,
            "roi": profit / cost, "roi_fees": (profit - fees) / cost, "units": profit - fees}


def fmt(s):
    if not s["n"]:
        return "| 0 | | | | | |"
    return (f"| {s['n']} | {s['hit'] * 100:.1f}% | {s['avg_price'] * 100:.1f}¢ | {s['avg_model'] * 100:.1f}% | "
            f"{s['roi'] * 100:+.1f}% | {s['roi_fees'] * 100:+.1f}% |")


def brier(rows, key):
    return sum((r[key] - r["result"]) ** 2 for r in rows) / len(rows)


def report(rows, args, cfg):
    out = [f"# Backtest\n\nRun {datetime.now(M.PT):%Y-%m-%d %H:%M} PT. Settled star props from the last {args.days} days, "
           f"priced at the Kalshi ask about {args.hours_before:g}h before start.\n\n"]
    if not rows:
        out.append("_No props could be scored._\n")
        open(os.path.join(ROOT, "BACKTEST.md"), "w").writelines(out)
        return
    for r in rows:
        r["mid"] = (r["yes_bid"] + r["yes_ask"]) / 2
    H = "| Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |\n|---|---|---|---|---|---|\n"

    out.append(f"**{len(rows)} props scored** ({sum(r['league'] == 'NFL' for r in rows)} NFL, {sum(r['league'] == 'NBA' for r in rows)} NBA). "
               f"YES won {sum(r['result'] for r in rows) / len(rows) * 100:.1f}% of the time.\n\n")
    out.append("## Accuracy (Brier score, lower is better)\n\n"
               f"- Model: **{brier(rows, 'model_yes'):.4f}**\n- Kalshi price (mid): **{brier(rows, 'mid'):.4f}**\n"
               f"- Raw hit rate alone: {brier(rows, 'hit_rate'):.4f}\n\n")

    out.append("## Calibration: when the model says X%, how often does YES win?\n\n"
               "| Model YES % | Props | Actual YES % | Kalshi mid % |\n|---|---|---|---|\n")
    for lo in range(0, 100, 10):
        b = [r for r in rows if lo <= r["model_yes"] * 100 < lo + 10]
        if b:
            out.append(f"| {lo}-{lo + 10} | {len(b)} | {sum(r['result'] for r in b) / len(b) * 100:.1f}% | "
                       f"{sum(r['mid'] for r in b) / len(b) * 100:.1f}% |\n")

    lp = live_picks(rows, cfg)
    dates = sorted({r["date"] for r in rows})
    half = dates[len(dates) // 2] if dates else ""
    out.append("## Current live rules\n\n"
               f"Model weight {cfg['model_weight']}, edge {cfg['edge_threshold_pts']}-{cfg['edge_max_pts']} pts, "
               "one bet per player/stat/game. Split in two halves to show whether results hold up.\n\n"
               + H.replace("| Bets", "| Period | Bets").replace("|---|", "|---|---|", 1))
    out.append("| All " + fmt(summarize(lp)) + "\n")
    out.append(f"| Before {half} " + fmt(summarize([p for p in lp if p["date"] < half])) + "\n")
    out.append(f"| {half} on " + fmt(summarize([p for p in lp if p["date"] >= half])) + "\n")
    out.append("\n## Old rules (raw model, edge ≥ X, no cap)\n\n" + H.replace("| Bets", "| Edge ≥ | Bets").replace("|---|", "|---|---|", 1))
    for e in (5, 10, 15, 20):
        out.append(f"| {e} pts " + fmt(summarize(picks(rows, cfg, e))) + "\n")

    out.append("\n### By side (edge ≥ 5)\n\n" + H.replace("| Bets", "| Side | Bets").replace("|---|", "|---|---|", 1))
    p5 = picks(rows, cfg, 5)
    for side in ("YES", "NO"):
        out.append(f"| {side} " + fmt(summarize([p for p in p5 if p["side"] == side])) + "\n")

    out.append("\n### By prop (edge ≥ 5)\n\n" + H.replace("| Bets", "| Prop | Bets").replace("|---|", "|---|---|", 1))
    for k in sorted({p["kind"] for p in p5}):
        out.append(f"| {k} " + fmt(summarize([p for p in p5 if p["kind"] == k])) + "\n")

    out.append("\n### By price of the side bet (edge ≥ 5)\n\n" + H.replace("| Bets", "| Price | Bets").replace("|---|", "|---|---|", 1))
    for lo, hi in ((0.05, 0.3), (0.3, 0.5), (0.5, 0.7), (0.7, 0.85), (0.85, 0.95)):
        out.append(f"| {lo * 100:.0f}-{hi * 100:.0f}¢ " + fmt(summarize([p for p in p5 if lo <= p["price"] < hi])) + "\n")

    out.append("\n## Chasing a 90% hit rate\n\n" + H.replace("| Bets", "| Rule | Bets").replace("|---|", "|---|---|", 1))
    rules = [
        ("Any side priced 85-95¢ (no model)", lambda: picks(rows, cfg, -100, 0.85, 0.95)),
        ("Priced 85-95¢ and model edge ≥ 0", lambda: picks(rows, cfg, 0, 0.85, 0.95)),
        ("Priced 85-95¢ and model edge ≥ 3", lambda: picks(rows, cfg, 3, 0.85, 0.95)),
        ("Model ≥ 90% on the side, any price", lambda: [p for p in picks(rows, cfg, -100, 0.05, 0.99) if p["model"] >= 0.9]),
        ("Model ≥ 90% and edge ≥ 5", lambda: [p for p in picks(rows, cfg, 5, 0.05, 0.99) if p["model"] >= 0.9]),
    ]
    for name, fn in rules:
        out.append(f"| {name} " + fmt(summarize(fn())) + "\n")

    out.append("\n## Caveats\n\n- Defense factor uses today's standings (look-ahead). Star status uses current averages.\n"
               "- No historical injury or weather data, so those adjustments are off here.\n"
               "- Prices are the hourly candle close, not the exact order book. Real fills can be worse.\n"
               "- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.\n"
               "- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.\n")
    open(os.path.join(ROOT, "BACKTEST.md"), "w").writelines(out)
    M.log("backtest written")


if __name__ == "__main__":
    sys.exit(main())

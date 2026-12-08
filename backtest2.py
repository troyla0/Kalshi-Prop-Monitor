#!/usr/bin/env python3
"""
Backtest of the projection model (features.py) on the settled props already priced in data/backtest.csv.

Point-in-time: for a prop on date D, only box scores from games before D are used.
Teammates out: regulars who did not play in that game (from its box score). Injury reports usually make
this known before tip-off / kickoff, but it is hindsight, so treat that part as optimistic.

Writes BACKTEST2.md.
"""
import csv
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import features as F
import monitor as M

ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    now = datetime.now(timezone.utc)
    rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "backtest.csv"))))
    for r in rows:
        for k in ("yes_bid", "yes_ask", "no_ask", "model_yes", "line"):
            r[k] = float(r[k])
        r["result"] = int(r["result"])
        r["mid"] = (r["yes_bid"] + r["yes_ask"]) / 2
    caches = {}
    for lg in ("NFL", "NBA"):
        c = F.BoxCache(ROOT, M.LEAGUES[lg])
        c.update(now)
        caches[lg] = c
        M.log(f"{lg}: {len(c.games)} box scores cached")

    feats, scored = {}, []
    for r in rows:
        lg, c = r["league"], caches[r["league"]]
        before = f"{r['date']}T08:00Z"
        key = (lg, before)
        if key not in feats:
            feats[key] = F.Features(c, before)
        ft = feats[key]
        away, home = r["game"].split(" @ ")
        team, pos = ft.player_team_pos(r["player"])
        if not team:
            continue
        opp = home if M.same_team(team, away) else away if M.same_team(team, home) else ""
        # who was out: regulars from prior games who did not play in this game
        stat, opp_key, _ = F.SERIES_STAT[r["kind"]]
        vk = "min" if lg == "NBA" else opp_key
        regs = ft.team_regulars(team, vk, min_share=0.12 if lg == "NBA" else 0.15)
        game = next((g for g in c.games.values() if g["date"][:10] in (r["date"], (datetime.strptime(r["date"], "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d"))
                     and {g["home"], g["away"]} == {home, away}), None)
        played = {M.norm(p["n"]) for p in (game or {}).get("pl", []) if p["t"] == team and not p.get("dnp")}
        if game and M.norm(r["player"]) not in played:
            continue   # player didn't play: Kalshi voids/fair-settles these, skip
        out = [n for n in regs if M.norm(n) not in played and M.norm(n) != M.norm(r["player"])] if game else []
        vac = ft.vacated_share(team, out, vk)
        pr = F.project(ft, r["player"], r["kind"], r["line"], opp, vacated=vac)
        if not pr or pr["games"] < 8:
            continue
        scored.append({**r, "p2": pr["p"], "def2": pr["def"], "vac": vac, "pos": pr["pos"]})
    M.log(f"scored {len(scored)} of {len(rows)} props with the projection model")
    report(scored)


def fee(p):
    return math.ceil(7 * p * (1 - p)) / 100


def picks(R, key, w, emin, emax, lo=0.05, hi=0.95, one=True):
    best = {}
    out = []
    for r in R:
        p = w * r[key] + (1 - w) * r["mid"]
        c = []
        if lo <= r["yes_ask"] <= hi:
            c.append(("YES", p - r["yes_ask"], r["yes_ask"], p, r["result"] == 1))
        if lo <= r["no_ask"] <= hi:
            c.append(("NO", (1 - p) - r["no_ask"], r["no_ask"], 1 - p, r["result"] == 0))
        if not c:
            continue
        side, e, price, m, won = max(c, key=lambda x: x[1])
        if not (emin <= e * 100 <= emax):
            continue
        x = {**r, "side": side, "edge": e, "price": price, "model": m, "won": won}
        if one:
            k = (r["player"], r["game"], r["kind"])
            if k not in best or e > best[k]["edge"]:
                best[k] = x
        else:
            out.append(x)
    return list(best.values()) if one else out


def ev(ps):
    if not ps:
        return "| 0 | | | |"
    n = len(ps)
    cost = sum(p["price"] for p in ps)
    prof = sum((1 - p["price"]) if p["won"] else -p["price"] for p in ps) - sum(fee(p["price"]) for p in ps)
    return f"| {n} | {sum(p['won'] for p in ps) / n * 100:.1f}% | {sum(p['price'] for p in ps) / n * 100:.1f}¢ | {prof / cost * 100:+.1f}% |"


def brier(R, k):
    return sum((r[k] - r["result"]) ** 2 for r in R) / len(R)


def report(R):
    if not R:
        open(os.path.join(ROOT, "BACKTEST2.md"), "w").write("# Projection model backtest\n\n_No props scored._\n")
        return
    dates = sorted({r["date"] for r in R})
    half = dates[len(dates) // 2]
    A = [r for r in R if r["date"] < half]
    B = [r for r in R if r["date"] >= half]
    o = [f"# Projection model backtest\n\nRun {datetime.now(M.PT):%Y-%m-%d %H:%M} PT. {len(R)} settled star props "
         f"({dates[0]} to {dates[-1]}), priced at the Kalshi ask ~1h before start. Week 1 = before {half}, week 2 = {half} on.\n\n"
         "New model = minutes/opportunity projection x defense vs position x vacated teammate usage.\n"
         "Old model = recent hit rate x team points allowed.\n\n",
         "## Accuracy (Brier, lower is better)\n\n| | All | Week 1 | Week 2 |\n|---|---|---|---|\n"]
    for name, k in (("Kalshi price", "mid"), ("Old model", "model_yes"), ("New model", "p2")):
        o.append(f"| {name} | {brier(R, k):.4f} | {brier(A, k):.4f} | {brier(B, k):.4f} |\n")
    o.append("\n### Blends of new model and Kalshi price\n\n| Model weight | All | Week 1 | Week 2 |\n|---|---|---|---|\n")
    for w in (0.25, 0.33, 0.5, 0.75):
        for X in (R, A, B):
            for r in X:
                r["bl"] = w * r["p2"] + (1 - w) * r["mid"]
        o.append(f"| {w} | {brier(R, 'bl'):.4f} | {brier(A, 'bl'):.4f} | {brier(B, 'bl'):.4f} |\n")

    o.append("\n## Calibration of the new model\n\n| Model YES % | Props | Actual YES % | Kalshi mid % |\n|---|---|---|---|\n")
    for lo in range(0, 100, 10):
        b = [r for r in R if lo <= r["p2"] * 100 < lo + 10]
        if b:
            o.append(f"| {lo}-{lo + 10} | {len(b)} | {sum(r['result'] for r in b) / len(b) * 100:.1f}% | {sum(r['mid'] for r in b) / len(b) * 100:.1f}% |\n")

    H = "| Rule | Period | Bets | Hit rate | Avg price | ROI after fees |\n|---|---|---|---|---|---|\n"
    o.append("\n## Betting results (one bet per player/stat/game)\n\n" + H)
    for label, key, w, emin, emax in (("Old live rules (old model, w 0.33, edge 3-15)", "model_yes", 0.33, 3, 15),
                                      ("New model, w 0.33, edge 3-15", "p2", 0.33, 3, 15),
                                      ("New model, w 0.5, edge 3-15", "p2", 0.5, 3, 15),
                                      ("New model, w 0.5, edge 5-15", "p2", 0.5, 5, 15),
                                      ("New model alone, edge 5-15", "p2", 1.0, 5, 15),
                                      ("New model alone, edge 10-25", "p2", 1.0, 10, 25)):
        for per, X in (("Week 1", A), ("Week 2", B), ("All", R)):
            o.append(f"| {label} | {per} " + ev(picks(X, key, w, emin, emax)) + "\n")

    o.append("\n## Where the new model disagrees most with the old\n\nProps with a teammate out (vacated share > 10%):\n\n")
    V = [r for r in R if r["vac"] > 0.10]
    if V:
        o.append(f"- {len(V)} props. Brier: Kalshi {brier(V, 'mid'):.4f}, old {brier(V, 'model_yes'):.4f}, new {brier(V, 'p2'):.4f}\n")
        o.append("\n" + H + f"| New model, w 0.5, edge 3-15 | teammate out " + ev(picks(V, "p2", 0.5, 3, 15)) + "\n")
    o.append("\n## Caveats\n\n- Teammates out are read from the game's box score (hindsight). Injury reports usually reveal it before the game, "
             "but late scratches would not be known.\n- Prices are hourly candle closes about 1h before start. Real fills can be worse.\n"
             "- Two weeks is a small sample. Week 2 is the honest test: nothing was tuned on it.\n")
    open(os.path.join(ROOT, "BACKTEST2.md"), "w").writelines(o)
    M.log("BACKTEST2.md written")


if __name__ == "__main__":
    sys.exit(main())

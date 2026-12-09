"""
Paper trading: pretend bets, no real orders.

Strategy being tested (from the Dec 2026 backtests):
  NHL_YES  - buy YES on every NHL star prop at the 1-hour snapshot, $10 per prop, at the Kalshi ask.
Comparison strategies, logged the same way:
  NFL_YES, NBA_YES - the same rule in the other sports (backtests: NFL mixed, NBA negative).

Bets settle from Kalshi's own market result once the game is over. Fees use Kalshi's taker formula
(7% x contracts x price x (1 - price), rounded up to the cent). Voided markets refund the stake.

Ledger: data/paper.json.  Report: PAPER.md.
"""
import json
import math
import os
from collections import defaultdict
from datetime import datetime, timedelta

import monitor as M

TO_WIN = 10.0   # each bet is sized so a win nets about $10 after Kalshi's fee
STRATEGIES = {"NHL": "NHL_YES", "NFL": "NFL_YES", "NBA": "NBA_YES"}
PRIMARY = "NHL_YES"


def _path(root):
    return os.path.join(root, "data", "paper.json")


def load(root):
    p = _path(root)
    return json.load(open(p)) if os.path.exists(p) else []


def save(root, ledger):
    os.makedirs(os.path.join(root, "data"), exist_ok=True)
    json.dump(ledger, open(_path(root), "w"), indent=0, separators=(",", ":"))


def fee(contracts, price):
    return math.ceil(0.07 * contracts * price * (1 - price) * 100 - 1e-9) / 100


def size(price, to_win=TO_WIN):
    """Smallest whole number of contracts whose win, after the taker fee, is at least `to_win`."""
    c = max(1, math.ceil(to_win / ((1 - price) * (1 - 0.07 * price))))
    while c * (1 - price) - fee(c, price) < to_win:
        c += 1
    return c


def place(ledger, rows, now):
    """rows: snapshot rows from monitor. Bets every 1h-snapshot star prop with a YES ask between 3c and 97c."""
    have = {b["ticker"] for b in ledger}
    n = 0
    for r in rows:
        if r.get("snapshot") != "1h" or r["ticker"] in have:
            continue
        strat = STRATEGIES.get(r["league"])
        ask = r.get("yes_ask_c")
        if not strat or ask in ("", None) or not 3 <= float(ask) <= 97:
            continue
        if r.get("flag") == "PLAYER OUT":
            continue
        price = float(ask) / 100
        contracts = size(price)
        ledger.append({
            "strategy": strat, "placed": now.isoformat(), "start_pt": r["start_pt"], "league": r["league"],
            "game": r["game"], "player": r["player"], "prop": r["prop"], "series": r["ticker"].split("-")[0],
            "ticker": r["ticker"], "price": price, "contracts": contracts, "stake": round(contracts * price, 2),
            "fee": fee(contracts, price), "status": "open",
        })
        have.add(r["ticker"])
        n += 1
    if n:
        M.log(f"paper: placed {n} pretend bets")
    return n


def settle(ledger, now):
    """Settle open bets whose game started 3+ hours ago, using Kalshi's market result."""
    due = []
    for b in ledger:
        if b["status"] != "open":
            continue
        try:
            st = datetime.strptime(b["start_pt"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
        except ValueError:
            continue
        if now - st >= timedelta(hours=3):
            due.append(b)
    if not due:
        return 0
    res = M.get_many([f"{M.KALSHI}/markets/{b['ticker']}" for b in due], workers=6)
    n = 0
    for b, j in zip(due, res):
        m = (j or {}).get("market") or {}
        result = m.get("result")
        if result == "yes":
            b["status"], b["payout"] = "won", float(b["contracts"])
        elif result == "no":
            b["status"], b["payout"] = "lost", 0.0
        elif m.get("status") in ("settled", "finalized") or (now - datetime.fromisoformat(b["placed"]) > timedelta(days=4)):
            b["status"], b["payout"], b["fee"] = "void", b["stake"], 0.0   # refunded
        else:
            continue
        b["pnl"] = round(b["payout"] - b["stake"] - b["fee"], 2)
        b["settled"] = now.isoformat()
        n += 1
    if n:
        M.log(f"paper: settled {n} bets")
    return n


def _summ(bs):
    s = [b for b in bs if b["status"] in ("won", "lost")]
    staked = sum(b["stake"] for b in s)
    pnl = sum(b["pnl"] for b in s)
    wins = sum(b["status"] == "won" for b in s)
    return {"open": sum(b["status"] == "open" for b in bs), "settled": len(s), "wins": wins,
            "hit": wins / len(s) if s else 0, "staked": staked, "pnl": pnl, "roi": pnl / staked if staked else 0,
            "games": len({(b["game"], b["start_pt"][:10]) for b in s}),
            "avg_price": sum(b["price"] for b in s) / len(s) if s else 0}


def _row(label, s):
    if not s["settled"]:
        return f"| {label} | {s['open']} | 0 | | | | | |\n"
    return (f"| {label} | {s['open']} | {s['settled']} ({s['games']} games) | {s['hit'] * 100:.1f}% | {s['avg_price'] * 100:.0f}¢ | "
            f"${s['staked']:,.0f} | **{'+' if s['pnl'] >= 0 else '−'}${abs(s['pnl']):,.2f}** | {s['roi'] * 100:+.1f}% |\n")


def write_md(ledger, path, now):
    H = "| | Open | Settled | Hit rate | Avg price | Staked | Profit/loss | Return |\n|---|---|---|---|---|---|---|---|\n"
    out = [f"# Paper trading (pretend money, no real bets)\n\nUpdated {M.fmt_pt(now)} PT.\n\n"
           f"**Rule being tested:** buy YES on every NHL star prop at the 1-hour snapshot, at the Kalshi ask, sized so each win "
           f"nets about ${TO_WIN:.0f} after Kalshi's fee (whole contracts). Each loss costs the stake plus fee. NFL and NBA are logged with the same rule for comparison. Bets settle from Kalshi's result after the game.\n\n"
           "Judge it on **games**, not bets: props in the same game win or lose together. Give it at least 300 NHL games "
           "(about 4 weeks) before trusting it either way.\n\n## By strategy\n\n" + H]
    for strat in [PRIMARY] + [s for s in STRATEGIES.values() if s != PRIMARY]:
        out.append(_row(strat, _summ([b for b in ledger if b["strategy"] == strat])))

    nhl = [b for b in ledger if b["strategy"] == PRIMARY]
    out.append("\n## NHL by prop\n\n" + H)
    for s in sorted({b["series"] for b in nhl}):
        out.append(_row(s, _summ([b for b in nhl if b["series"] == s])))

    out.append("\n## NHL by week\n\n" + H)
    weeks = defaultdict(list)
    for b in nhl:
        d = datetime.strptime(b["start_pt"][:10], "%Y-%m-%d")
        weeks[(d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")].append(b)
    for w in sorted(weeks, reverse=True):
        out.append(_row(f"Week of {w}", _summ(weeks[w])))

    done = sorted([b for b in nhl if b["status"] in ("won", "lost", "void")], key=lambda b: b.get("settled", ""), reverse=True)[:25]
    if done:
        out.append("\n## Latest settled NHL bets\n\n| Game start (PT) | Game | Player | Prop | Price | Contracts | Stake | Result | P/L |\n|---|---|---|---|---|---|---|---|---|\n")
        for b in done:
            out.append(f"| {b['start_pt'][5:]} | {b['game']} | {b['player']} | {b['prop']} | {b['price'] * 100:.0f}¢ | "
                       f"{b['contracts']} | ${b['stake']:.2f} | "
                       f"{b['status']} | {b.get('pnl', 0):+.2f} |\n")
    open(path, "w").writelines(out)

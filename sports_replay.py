"""Replay settled Kalshi player props in other sports (Dec 26).

For each settled player-prop market (sampled per series) it reads the hourly candle about H hours before the
market's expected end, takes whichever side was priced in the Book-Backed window (87-91c), and records how it settled.
There are no historical sportsbook odds on our plan, so this is the Kalshi price filter alone, not Book-Backed.
NBA/NHL/NFL run the same way as a baseline. Writes SPORTS_REPLAY.md and data/sports_replay.csv.
Usage: python sports_replay.py --per-series 150 --hours-before 6
"""
import argparse
import csv
import os
import random
import time
import urllib.parse
from collections import defaultdict
from datetime import datetime, timezone

import backtest as B
import coverage as C
import monitor as M
import tracker as T

ROOT = os.path.dirname(os.path.abspath(__file__))
FEE = lambda p: 0.07 * p * (1 - p)


def settled(series):
    seen, out = set(), []
    for base in (f"{M.KALSHI}/markets", f"{M.KALSHI}/historical/markets"):
        cursor = ""
        for _ in range(20):
            q = {"series_ticker": series, "limit": 1000}
            if base.endswith("/markets") and "historical" not in base:
                q["status"] = "settled"
            if cursor:
                q["cursor"] = cursor
            d = M.get_json(f"{base}?{urllib.parse.urlencode(q)}", retries=4) or {}
            time.sleep(0.3)
            for m in d.get("markets", []):
                if m.get("ticker") not in seen and m.get("result") in ("yes", "no"):
                    seen.add(m["ticker"])
                    out.append(m)
            cursor = d.get("cursor") or ""
            if not cursor:
                break
    return out


def ts_of(s):
    try:
        return int(datetime.fromisoformat((s or "").replace("Z", "+00:00")).timestamp())
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-series", type=int, default=100)
    ap.add_argument("--baseline-per-series", type=int, default=25)
    ap.add_argument("--hours-before", type=float, default=6)
    args = ap.parse_args()
    rnd = random.Random(26)
    rows = []
    for sp, series, title in C.prop_series():
        ms = settled(series)
        rnd.shuffle(ms)
        n, cap = 0, args.baseline_per_series if sp in C.LIVE else args.per_series
        for m in ms:
            if n >= cap:
                break
            end = min(x for x in (ts_of(m.get("expected_expiration_time")), ts_of(m.get("close_time")), 10**12) if x)
            if end >= 10**12:
                continue
            q = B.candle_price(series, m["ticker"], int(end - args.hours_before * 3600))
            time.sleep(0.25)
            n += 1
            if not q:
                continue
            bid, ask = q
            for side, p in (("yes", ask), ("no", 1 - bid)):
                c = round(p * 100)
                if T.MIN_PRICE <= c <= T.MAX_PRICE:
                    rows.append({"sport": sp, "series": series, "ticker": m["ticker"], "event": m.get("event_ticker", ""),
                                 "date": datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%d"),
                                 "side": side, "price": c, "won": int(m["result"] == side)})
        M.log(f"{sp} {series}: {len(ms)} settled, priced {n}, in window so far {len(rows)}")
    with open(os.path.join(ROOT, "data", "sports_replay.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sport", "series", "ticker", "event", "date", "side", "price", "won"])
        w.writeheader()
        w.writerows(rows)
    report(rows, args)


def stats(rs):
    stake = profit = 0.0
    for r in rs:
        p = r["price"] / 100
        n = 10 / (p + FEE(p))
        stake += 10
        profit += n * (1 - p - FEE(p)) if r["won"] else -10
    wins = sum(r["won"] for r in rs)
    return len(rs), wins, (100 * profit / stake if stake else 0), len({r["event"] for r in rs})


def report(rows, args):
    by = defaultdict(list)
    for r in rows:
        by[r["sport"]].append(r)
    stamp = datetime.now(M.PT).strftime("%Y-%m-%d %H:%M")
    out = [f"# Other sports replay ({stamp} PT)", "",
           f"Settled Kalshi player props, up to {args.per_series} sampled per series, priced from the hourly candle "
           f"{args.hours_before:g}h before each market's expected end. A bet is whichever side cost {T.MIN_PRICE}-{T.MAX_PRICE}c. "
           "Flat $10 stakes after Kalshi's fee. No sportsbook check (no historical odds), so this is the price filter "
           "alone; NBA/NHL/NFL are the baseline.", "",
           "| Sport | Bets | Won | Hit rate | ROI | Games | Dates |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for sp, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        n, w, roi, g = stats(rs)
        ds = sorted(r["date"] for r in rs)
        out.append(f"| {sp}{' (baseline)' if sp in C.LIVE else ''} | {n} | {w} | {100*w/n:.1f}% | {roi:+.1f}% | {g} | {ds[0]} to {ds[-1]} |")
    out += ["", "## By series", "", "| Sport | Series | Bets | Hit rate | ROI |", "| --- | --- | --- | --- | --- |"]
    ser = defaultdict(list)
    for r in rows:
        ser[(r["sport"], r["series"])].append(r)
    for (sp, s), rs in sorted(ser.items(), key=lambda kv: (kv[0][0], -len(kv[1]))):
        n, w, roi, _ = stats(rs)
        out.append(f"| {sp} | {s} | {n} | {100*w/n:.1f}% | {roi:+.1f}% |")
    with open(os.path.join(ROOT, "SPORTS_REPLAY.md"), "w") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()

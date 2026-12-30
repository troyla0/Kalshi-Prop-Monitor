"""Research (Dec 30): would buying NO on NON-star player props have made money?

The live monitor only tracks star players. This replays settled Kalshi props for every other player: for each
market it reads the hourly candle about 6h before the market's expected end (about 3h before tip/kickoff), prices
the NO side (1 - YES bid), and records how it settled. No sportsbook check (there are no historical odds on our
plan), so this is Kalshi's own price alone. Flat $10 stakes after Kalshi's fee. Read-only; changes nothing live.
Writes research/NO_BETS.md.
"""
import csv
import os
import random
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest as B
import monitor as M
import sports_replay as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERIES = {"NBA": ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"],
          "NFL": ["KXNFLPASSYDS", "KXNFLRSHYDS", "KXNFLRECYDS", "KXNFLREC"],
          "NHL": ["KXNHLPTS", "KXNHLGOAL", "KXNHLAST"]}
PER_SERIES = int(os.environ.get("PER_SERIES", "230"))
HOURS_BEFORE = 6
BUCKETS = [(50, 79), (80, 86), (87, 91), (92, 95), (96, 99)]
FEE = lambda p: 0.07 * p * (1 - p)


def star_codes():
    """Player codes (3rd ticker part, e.g. DENJMURRAY27) the monitor has ever snapshotted = the stars."""
    out = set()
    with open(os.path.join(ROOT, "data", "snapshots.csv"), newline="") as f:
        for r in csv.DictReader(f):
            parts = (r.get("ticker") or "").split("-")
            if len(parts) >= 3:
                out.add(parts[2])
    return out


def bucket(c):
    for lo, hi in BUCKETS:
        if lo <= c <= hi:
            return f"{lo}-{hi}c"
    return None


def stats(rs):
    stake = profit = 0.0
    for r in rs:
        p = r["price"] / 100
        n = 10 / (p + FEE(p))
        stake += 10
        profit += n * (1 - p - FEE(p)) if r["won"] else -10
    w = sum(r["won"] for r in rs)
    imp = sum(r["price"] for r in rs) / len(rs) if rs else 0
    return len(rs), w, (100 * w / len(rs) if rs else 0), imp, (100 * profit / stake if stake else 0), profit


def line(label, rs):
    n, w, hit, imp, roi, pr = stats(rs)
    return f"| {label} | {n} | {n - w} | {hit:.1f}% | {imp:.1f}% | {hit - imp:+.1f} | {roi:+.1f}% | {pr:+,.0f} |"


HDR = ["| Group | Bets | Lost | Hit rate | Price implied | Edge (pts) | ROI | $ on $10 bets |",
       "| --- | --- | --- | --- | --- | --- | --- | --- |"]


def main():
    stars = star_codes()
    M.log(f"star codes: {len(stars)}")
    rnd = random.Random(30)
    rows = []
    for sp, series_list in SERIES.items():
        for series in series_list:
            ms = [m for m in R.settled(series) if len(m["ticker"].split("-")) >= 3 and m["ticker"].split("-")[2] not in stars]
            rnd.shuffle(ms)
            priced = 0
            for m in ms[:PER_SERIES]:
                end = min(x for x in (R.ts_of(m.get("expected_expiration_time")), R.ts_of(m.get("close_time")), 10**12) if x)
                if end >= 10**12:
                    continue
                q = B.candle_price(series, m["ticker"], int(end - HOURS_BEFORE * 3600))
                time.sleep(0.2)
                if not q:
                    continue
                bid, ask = q
                priced += 1
                for side, p in (("no", 1 - bid), ("yes", ask)):
                    c = round(p * 100)
                    if bucket(c):
                        rows.append({"sport": sp, "series": series, "event": m.get("event_ticker", ""), "side": side,
                                     "price": c, "bucket": bucket(c), "won": int(m["result"] == side),
                                     "date": datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%d")})
            M.log(f"{series}: {len(ms)} non-star settled, priced {priced}")
    report(rows, len(stars))


def report(rows, nstars):
    no = [r for r in rows if r["side"] == "no"]
    yes = [r for r in rows if r["side"] == "yes"]
    ds = sorted(r["date"] for r in rows) or ["?"]
    stamp = datetime.now(M.PT).strftime("%Y-%m-%d %H:%M")
    out = [f"# NO bets on non-star player props ({stamp} PT)", "",
           f"Settled Kalshi props for players the monitor does not track ({nstars} star player codes excluded), up to "
           f"{PER_SERIES} sampled per series, {ds[0]} to {ds[-1]}. Priced from the hourly candle {HOURS_BEFORE}h before each "
           "market's expected end. NO price = 1 - YES bid. Flat $10 stakes after Kalshi's fee. No sportsbook check "
           "(no historical odds), so this is Kalshi's price alone. Nothing live was changed.", "",
           "## NO bets by price", ""] + HDR
    for lo, hi in BUCKETS:
        out.append(line(f"NO {lo}-{hi}c", [r for r in no if r["bucket"] == f"{lo}-{hi}c"]))
    out += ["", "For comparison, YES bets on the same non-star markets:", ""] + HDR
    for lo, hi in BUCKETS:
        out.append(line(f"YES {lo}-{hi}c", [r for r in yes if r["bucket"] == f"{lo}-{hi}c"]))
    out += ["", "## NO bets by sport and price", ""] + HDR
    for sp in SERIES:
        for lo, hi in BUCKETS:
            rs = [r for r in no if r["sport"] == sp and r["bucket"] == f"{lo}-{hi}c"]
            if rs:
                out.append(line(f"{sp} NO {lo}-{hi}c", rs))
    out += ["", "## NO bets 80c and up, by stat", ""] + HDR
    by = defaultdict(list)
    for r in no:
        if r["price"] >= 80:
            by[r["series"]].append(r)
    for s, rs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        out.append(line(s, rs))
    with open(os.path.join(ROOT, "research", "NO_BETS.md"), "w") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()

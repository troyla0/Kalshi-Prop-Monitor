"""Weekly sport coverage check (Dec 26): which sports have Kalshi player props that Book-Backed could use?

Kalshi only (no sportsbook API quota). For every open player-prop series in Kalshi's Sports category it counts
open markets, how many have a side priced in the Book-Backed window (87-91c), how many games those cover in the
next 7 days, and traded volume. Output: COVERAGE.md (latest) and data/coverage.csv (one row per sport per run).
A sport only becomes a candidate if it also has sportsbook props and box-score history; this report is step one.
"""
import csv
import os
import re
import time
import urllib.parse
from datetime import datetime, timedelta, timezone

import monitor as M
import tracker as T

ROOT = os.path.dirname(os.path.abspath(__file__))
LIVE = {"NBA", "NHL", "NFL"}   # sports Book-Backed already covers

# Kalshi series ticker prefix -> sport label (longest prefix wins)
SPORTS = {
    "KXNBA": "NBA", "KXWNBA": "WNBA", "KXNHL": "NHL", "KXNFL": "NFL",
    "KXNCAAMB": "College basketball (men)", "KXNCAAB": "College basketball (men)",
    "KXNCAAWB": "College basketball (women)", "KXNCAAF": "College football", "KXCFB": "College football",
    "KXMLB": "MLB", "KXEPL": "Soccer: EPL", "KXUCL": "Soccer: Champions League", "KXUEFA": "Soccer: UEFA",
    "KXLALIGA": "Soccer: La Liga", "KXSERIEA": "Soccer: Serie A", "KXBUNDESLIGA": "Soccer: Bundesliga",
    "KXLIGUE1": "Soccer: Ligue 1", "KXMLS": "Soccer: MLS", "KXWC": "Soccer: World Cup",
    "KXATP": "Tennis: ATP", "KXWTA": "Tennis: WTA", "KXUFC": "UFC", "KXPGA": "Golf",
    "KXEUROLEAGUE": "EuroLeague basketball", "KXNBL": "NBL basketball",
}
PROP = re.compile(r"(PTS|REB|AST|3PT|BLK|STL|GOAL|SOG|SHOT|SAVE|ACE|HIT|HRR|HR$|KS$|STRIK|PASS|RUSH|REC|YDS|TD|TACKLE)")
NOT_GAME_PROP = re.compile(r"(FIRST|1ST|TOP|LEADER|RECORD|MVP|AWARD|SEASON|CAREER|DERBY|ALLSTAR|ASG|STREAK|TOTAL|"
                           r"LAST|WINNER|CHAMP|PLAYOFF|SERIES|RACE|TEAM|WORST|BEST|COUNT|GROUP|CLUB|EVERY)")


NOT_PROP_TITLE = re.compile(r"champion|seed|contest|winner|wins|tournament|qualif|declare|participate|margin|fastest|"
                            r"all star|spread|btts|advance|highest|group|golden boot|white house|next homerun|allowed", re.I)


def sport_of(ticker):
    best = ""
    for p in SPORTS:
        if ticker.startswith(p) and len(p) > len(best):
            best = p
    return SPORTS.get(best)


def prop_series():
    d = M.get_json(f"{M.KALSHI}/series?category=Sports") or {}
    out = []
    for s in d.get("series", []):
        t = s.get("ticker", "")
        sp = sport_of(t)
        if sp and PROP.search(t[2:]) and not NOT_GAME_PROP.search(t[2:]) and not NOT_PROP_TITLE.search(s.get("title", "")):
            out.append((sp, t, s.get("title", "")))
    return out


def open_markets(ticker):
    out, cursor = [], ""
    for _ in range(10):
        q = {"series_ticker": ticker, "status": "open", "limit": 1000}
        if cursor:
            q["cursor"] = cursor
        d = M.get_json(f"{M.KALSHI}/markets?{urllib.parse.urlencode(q)}", retries=4) or {}
        out += d.get("markets", [])
        cursor = d.get("cursor") or ""
        time.sleep(0.4)   # stay well under Kalshi's public rate limit
        if not cursor:
            break
    return out


def in_window(m):
    for side in ("yes_ask", "no_ask"):
        p = M.price(m, side)
        if p is not None and T.MIN_PRICE <= round(p * 100) <= T.MAX_PRICE:
            return True
    return False


def close_dt(m):
    try:
        return datetime.fromisoformat(m.get("close_time", "").replace("Z", "+00:00"))
    except ValueError:
        return None


def scan(now):
    week = now + timedelta(days=7)
    rows = {}
    for sp, t, title in prop_series():
        ms = open_markets(t)
        r = rows.setdefault(sp, {"series": [], "open": 0, "window": 0, "games": set(), "volume": 0.0})
        nwin = 0
        for m in ms:
            r["open"] += 1
            r["volume"] += float(m.get("volume_fp") or m.get("volume") or 0)
            c = close_dt(m)
            if in_window(m) and (c is None or c <= week):
                nwin += 1
                r["games"].add(m.get("event_ticker", "").split("-")[1] if "-" in m.get("event_ticker", "") else m.get("event_ticker"))
        r["window"] += nwin
        if ms:
            r["series"].append((t, title, len(ms), nwin))
    return rows


def write(rows, now):
    stamp = now.astimezone(M.PT).strftime("%Y-%m-%d %H:%M")
    order = sorted(rows.items(), key=lambda kv: (-kv[1]["window"], -kv[1]["open"], kv[0]))
    out = [f"# Sport coverage check ({stamp} PT)", "",
           f"Open Kalshi player props per sport, and how many have a side priced {T.MIN_PRICE}-{T.MAX_PRICE}c "
           "(the Book-Backed window) for games in the next 7 days. Kalshi only: a sport also needs sportsbook "
           "props and box-score history before Book-Backed can use it.", "",
           "| Sport | Live in Book-Backed | Series with open props | Open props | In 87-91c window | Games (next 7 days) | Volume |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for sp, r in order:
        out.append(f"| {sp} | {'yes' if sp in LIVE else 'no'} | {len(r['series'])} | {r['open']} | {r['window']} | "
                   f"{len(r['games'])} | {int(r['volume']):,} |")
    out += ["", "## Series detail", "", "| Sport | Series | Title | Open | In window |", "| --- | --- | --- | --- | --- |"]
    for sp, r in order:
        for t, title, n, w in sorted(r["series"], key=lambda x: -x[3]):
            out.append(f"| {sp} | {t} | {title} | {n} | {w} |")
    with open(os.path.join(ROOT, "COVERAGE.md"), "w") as f:
        f.write("\n".join(out) + "\n")
    path = os.path.join(ROOT, "data", "coverage.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["run_pt", "sport", "series_open", "open_props", "in_window", "games_7d", "volume"])
        for sp, r in order:
            w.writerow([stamp, sp, len(r["series"]), r["open"], r["window"], len(r["games"]), int(r["volume"])])


def main():
    now = datetime.now(timezone.utc)
    rows = scan(now)
    write(rows, now)
    for sp, r in sorted(rows.items(), key=lambda kv: -kv[1]["window"]):
        M.log(f"{sp}: {r['open']} open props, {r['window']} in window, {len(r['games'])} games")


if __name__ == "__main__":
    main()

"""One-off research (Dec 30): would a 'steady role' filter have helped Book-Backed's NBA picks?
Steady = 15+ games with minutes before the game, and average minutes in the last 5 within 15% of the earlier games'
average (the friend's dashboard rule). Reads settled picks from data/tracker_queue.json; writes research/STEADY.md.
"""
import json, os, re, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import monitor as M

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEE = lambda p: 0.07 * p * (1 - p)


def picks():
    q = json.load(open(os.path.join(ROOT, "data", "tracker_queue.json")))
    out = []
    for e in q:
        if e.get("kind") != "SAFEST" or e["result"] not in ("Win", "Loss") or not e.get("ticker") or e["row"][1] != "NBA":
            continue
        n = e["row"][19]
        m = re.search(r"(YES|NO) ask (\d+)", n)
        mb = re.search(r"agree: ([\d.]+)% no-vig", n)
        if not m or not mb:
            continue
        c, b = int(m.group(2)), float(mb.group(1))
        if not (87 <= c <= 91) or b < c:
            continue
        name = re.match(r"^(.*?) (Under )?\d", e["row"][4]).group(1)
        p = c / 100
        ret = (1 - p - FEE(p)) / (p + FEE(p)) if e["result"] == "Win" else -1.0
        out.append({"player": name, "start": e["start_pt"], "won": e["result"] == "Win", "ret": ret, "pick": e["row"][4]})
    return out


def minutes_before(info, start):
    names = info.get("names") or []
    k = names.index("minutes") if "minutes" in names else None
    if k is None:
        return None
    mins = []
    for r in info.get("rows") or []:   # newest first
        try:
            gd = datetime.fromisoformat(r["date"].replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if gd >= start - timedelta(hours=6):
            continue
        try:
            v = float(r["stats"][k])
        except (ValueError, IndexError):
            continue
        if v > 0:
            mins.append(v)
    return mins


def main():
    ps = picks()
    logs = M.player_logs(M.LEAGUES["NBA"], [p["player"] for p in ps])
    for p in ps:
        start = datetime.strptime(p["start"], "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
        mins = minutes_before(logs.get(M.norm(p["player"])) or {}, start)
        if not mins or len(mins) < 6:
            p["class"] = "short record"
            p["games"] = len(mins or [])
            continue
        last5, earlier = sum(mins[:5]) / 5, sum(mins[5:]) / len(mins[5:])
        ch = last5 / earlier - 1
        p["games"], p["change"] = len(mins), ch
        p["class"] = "short record" if len(mins) < 15 else ("minutes rising" if ch >= 0.15 else "minutes falling" if ch <= -0.15 else "steady")

    def line(label, rs):
        if not rs:
            return f"| {label} | 0 | | |"
        w = sum(r["won"] for r in rs)
        return f"| {label} | {w}-{len(rs) - w} | {100 * w / len(rs):.1f}% | {100 * sum(r['ret'] for r in rs) / len(rs):+.1f}% |"

    out = ["# Steady-role check on Book-Backed NBA picks", "",
           f"{len(ps)} settled NBA picks priced 87-91c with sportsbooks at or above the ask (flat stakes, after fee).", "",
           "| Group | Record | Hit rate | ROI |", "| --- | --- | --- | --- |", line("All", ps)]
    for c in ["steady", "short record", "minutes rising", "minutes falling"]:
        out.append(line(c, [p for p in ps if p["class"] == c]))
    out += ["", "## Losses", ""]
    for p in ps:
        if not p["won"]:
            out.append(f"- {p['start'][:10]} {p['pick']}: {p['class']}, {p['games']} games"
                       + (f", last-5 minutes {100 * p['change']:+.0f}% vs earlier" if "change" in p else ""))
    open(os.path.join(ROOT, "research", "STEADY.md"), "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()

"""Which sportsbooks SportsGameOdds returns for NBA/NHL player props in the next ~36h. Writes research/BOOKS.md."""
import json, os, sys, urllib.parse, urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import monitor as M
import odds as O

now = datetime.now(timezone.utc)
out = ["# Sportsbooks in the odds feed", "", f"Checked {now:%Y-%m-%d %H:%M} UTC, games in the next 36 hours.", ""]
for lg in ("NBA", "NHL", "NFL"):
    params = {"leagueID": lg, "oddsAvailable": "true", "includeAltLines": "true",
              "startsAfter": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "startsBefore": (now + timedelta(hours=36)).strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 15}
    try:
        req = urllib.request.Request(f"{O.SGO_BASE}/events?{urllib.parse.urlencode(params)}",
                                     headers=dict(M.UA, **{"x-api-key": O.sgo_key()}))
        with urllib.request.urlopen(req, timeout=30) as r:
            evs = json.loads(r.read().decode()).get("data") or []
    except Exception as e:
        out.append(f"{lg}: request failed {e}"); continue
    O._spend(len(evs))
    c = Counter()
    for ev in evs:
        for o in (ev.get("odds") or {}).values():
            if o.get("playerID") and o.get("periodID") == "game":
                for b, bm in (o.get("byBookmaker") or {}).items():
                    if isinstance(bm, dict) and bm.get("available", True) is not False:
                        c[b] += 1
    out.append(f"## {lg} ({len(evs)} games)")
    out += [f"- {b}: {n} player-prop prices" for b, n in c.most_common()] or ["- none"]
    out.append("")
print("\n".join(out))
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "BOOKS.md"), "w").write("\n".join(out))

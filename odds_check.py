"""Live check of the sportsbook odds key: pulls up to 3 upcoming NBA and NHL games and reports what matched.
Uses at most 6 SportsGameOdds objects. Never prints the key."""
import json, os, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
import monitor as M
import odds as O

print("SGO_API_KEY set:", bool(O.sgo_key()), "| ODDS_API_KEY set:", bool(O.key()))
if O.sgo_key():
    now = datetime.now(timezone.utc)
    for lg in ("NBA", "NHL"):
        params = {"leagueID": lg, "oddsAvailable": "true", "includeAltLines": "true",
                  "startsAfter": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "startsBefore": (now + timedelta(hours=36)).strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 3}
        try:
            req = urllib.request.Request(f"{O.SGO_BASE}/events?{urllib.parse.urlencode(params)}",
                                         headers=dict(M.UA, **{"x-api-key": O.sgo_key()}))
            with urllib.request.urlopen(req, timeout=30) as r:
                evs = json.loads(r.read().decode()).get("data") or []
        except Exception as e:
            print(lg, "request failed:", e); continue
        O._spend(len(evs))
        print(f"{lg}: {len(evs)} events")
        for ev in evs:
            t = ev.get("teams") or {}
            names = [((t.get(s) or {}).get("names") or {}).get("long") for s in ("away", "home")]
            props = [o for o in (ev.get("odds") or {}).values() if o.get("playerID") and o.get("periodID") == "game"]
            stats = sorted({o.get("statID") for o in props})
            alts = sum(len(b.get("altLines") or []) for o in props for b in (o.get("byBookmaker") or {}).values() if isinstance(b, dict))
            books = sorted({k for o in props for k in (o.get("byBookmaker") or {})})
            print(f"  {names[0]} @ {names[1]} starts {(ev.get('status') or {}).get('startsAt')}: {len(props)} player odds, "
                  f"{alts} alt lines, books {books}, stats {stats[:12]}")
            if props:
                o = props[0]
                pid = o.get("playerID")
                print("   sample:", o.get("statID"), O._sgo_player_name(ev, pid), json.dumps(next(iter((o.get("byBookmaker") or {}).values()), {}))[:300])

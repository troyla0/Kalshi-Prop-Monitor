"""Live check of the sportsbook odds key: pulls up to 3 upcoming NBA and NHL games and reports what matched.
Uses at most 6 SportsGameOdds objects. Never prints the key."""
import json, os, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
import monitor as M
import odds as O

k = O.sgo_key()
print("SGO key present:", bool(k), "length", len(k), "| ODDS_API_KEY present:", bool(O.key()))
for how in ("header", "query"):
    u = f"{O.SGO_BASE}/events?leagueID=NBA&limit=1" + (f"&apiKey={urllib.parse.quote(k)}" if how == "query" else "")
    h = dict(M.UA, **({"x-api-key": k} if how == "header" else {}))
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=30) as r:
            print(how, "auth: HTTP", r.status)
    except urllib.error.HTTPError as e:
        print(how, "auth: HTTP", e.code, e.read().decode()[:300].replace(k, "***") if k else "")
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
            series = "KXNHLPTS" if lg == "NHL" else "KXNBAPTS"
            stat = O.SGO_STAT[series]
            seen = 0
            for o in props:
                if o.get("statID") == stat and o.get("sideID") == "over" and seen < 3:
                    nm = O._sgo_player_name(ev, o.get("playerID"))
                    for b in (o.get("byBookmaker") or {}).values():
                        ln = b.get("overUnder") if isinstance(b, dict) else None
                        if ln:
                            p, n = O.sgo_over_pct(ev, series, nm, ln)
                            print(f"   {series} {nm} over {ln}: book {p and round(p, 1)}% from {n} books")
                            seen += 1
                            break
            if False:
                o = props[0]
                pid = o.get("playerID")
                print("   sample:", o.get("statID"), O._sgo_player_name(ev, pid), json.dumps(next(iter((o.get("byBookmaker") or {}).values()), {}))[:300])

import json, monitor as M
d = M.get_json(f"{M.KALSHI}/series?category=Sports") or {}
for s in d.get("series", []):
    if s["ticker"].startswith("KXNHL"):
        print("SERIES", s["ticker"], "|", s["title"])
for t in ("KXNHLPTS", "KXNHLGOAL", "KXNHLAST", "KXNHLSOG", "KXNHLSHOTS"):
    j = M.get_json(f"{M.KALSHI}/markets?series_ticker={t}&status=open&limit=3") or {}
    for m in j.get("markets", [])[:2]:
        print("MKT", t, m.get("event_ticker"), "|", m.get("title"), "|", m.get("yes_sub_title"), "| strike", m.get("floor_strike"), "| ask", m.get("yes_ask_dollars"))
    j = M.get_json(f"{M.KALSHI}/markets?series_ticker={t}&status=settled&limit=1") or {}
    print("SETTLED", t, len(j.get("markets", [])))
s = M.get_json("https://site.web.api.espn.com/apis/common/v3/search?type=player&limit=3&query=Connor%20McDavid")
pid = s["items"][0]["id"]
g = M.get_json(f"https://site.web.api.espn.com/apis/common/v3/sports/hockey/nhl/athletes/{pid}/gamelog")
print("NHL GAMELOG names", g.get("names"))
print("seasonTypes", [st.get("displayName") for st in g.get("seasonTypes", [])])
sb = M.get_json("https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=20261206")
ev = [e for e in sb.get("events", []) if e["status"]["type"]["completed"]]
sm = M.get_json("https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/summary?event=" + ev[0]["id"])
for blk in sm["boxscore"]["players"][0]["statistics"]:
    print("BOX", blk.get("name"), blk.get("keys"))
    if blk.get("athletes"):
        a = blk["athletes"][0]; print("  ath", a["athlete"].get("displayName"), a["athlete"].get("position"), a.get("stats"))
st = M.get_json("https://site.api.espn.com/apis/v2/sports/hockey/nhl/standings")
e = st["children"][0]["standings"]["entries"][0]
print("STANDINGS stats", [(x.get("name"), x.get("value")) for x in e["stats"]][:30])
print("comp venue", ev[0]["competitions"][0].get("venue", {}).get("indoor"))

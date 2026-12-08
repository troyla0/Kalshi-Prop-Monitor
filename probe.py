import json, monitor as M
def show(label, x, n=1500): print("=====", label); print(json.dumps(x)[:n])
g = M.get_json("https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/3112335/gamelog")
show("nba gamelog names", g.get("names"))
for lg in (("football","nfl"),("basketball","nba")):
    j = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/{lg[0]}/{lg[1]}/injuries")
    t = j["injuries"][0]
    show(lg[1]+" injury team keys", {k:v for k,v in t.items() if k!="injuries"})
    show(lg[1]+" injury entry", t["injuries"][0], 2500)
q = M.get_json("https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/3139477/gamelog")
show("nfl qb gamelog names", q.get("names"))
r = M.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/6/roster")
show("nfl roster keys", list(r.keys()))
a = r.get("athletes", [])
show("nfl roster group0", {k:v for k,v in a[0].items() if k!="items"} if a and isinstance(a[0],dict) and "items" in a[0] else (a[0] if a else None), 600)
it = a[0]["items"][0] if a and "items" in a[0] else a[0]
show("nfl roster item", {k: it.get(k) for k in ("id","displayName","position")}, 600)
s = M.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873108")
show("nfl box team", s["boxscore"]["players"][0]["team"], 400)
sb = M.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20260901-20261208&limit=1000")
print("nfl season events", len(sb.get("events", [])))
sb = M.get_json("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261020-20261208&limit=1000")
print("nba season events", len(sb.get("events", [])))

import json, monitor as M
def show(label, x, n=1500): print("=====", label); print(json.dumps(x)[:n])
s = M.get_json("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401937096")
bp = s["boxscore"]["players"][0]
show("nba box keys", list(s["boxscore"].keys()))
show("nba team block keys", list(bp.keys()))
st = bp["statistics"][0]
show("nba stat block", {k: v for k, v in st.items() if k != "athletes"})
show("nba athlete0", st["athletes"][0], 2500)
show("nba header comp", {k: v for k, v in s["header"]["competitions"][0].items() if k in ("date","id")})
sb = M.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261207")
ev = [e for e in sb["events"] if e["status"]["type"]["completed"]]
print("nfl final", [e["id"] for e in ev][:3])
if ev:
    n = M.get_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=" + ev[0]["id"])
    for blk in n["boxscore"]["players"][0]["statistics"]:
        show("nfl block " + blk.get("name",""), {k: v for k, v in blk.items() if k != "athletes"}, 600)
        show("nfl ath", blk["athletes"][0], 900)
g = M.get_json("https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/3112335/gamelog")
show("nba gamelog names", g.get("names"))
for lg in (("football","nfl"),("basketball","nba")):
    j = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/{lg[0]}/{lg[1]}/injuries")
    t = j["injuries"][0]
    show(lg[1]+" injury team keys", list(t.keys()))
    show(lg[1]+" injury entry", t["injuries"][0], 2000)
# NFL gamelog names for QB / RB
q = M.get_json("https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/3139477/gamelog")
show("nfl qb gamelog names", q.get("names"))

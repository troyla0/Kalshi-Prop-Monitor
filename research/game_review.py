"""Box score review for one pick: DAL @ HOU Jan 1 2027, Alperen Sengun. Writes research/GAME_REVIEW.md."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import monitor as M

PLAYER, DATE, TEAMS = "Alperen Sengun", "20270101", ("DAL", "HOU")
L = M.LEAGUES["NBA"]
out = ["# Game review: " + PLAYER + " " + DATE, ""]
sb = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={DATE}") or {}
ev = None
for e in sb.get("events", []):
    abbrs = {c["team"]["abbreviation"] for c in e["competitions"][0]["competitors"]}
    if set(TEAMS) <= abbrs:
        ev = e
if not ev:
    out.append("game not found"); print("\n".join(out)); sys.exit()
s = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={ev['id']}") or {}
comp = ev["competitions"][0]
out.append("Final: " + ", ".join(f"{c['team']['abbreviation']} {c.get('score')}" for c in comp["competitors"]))
for t in (s.get("boxscore") or {}).get("players", []):
    ab = t["team"]["abbreviation"]
    st = t["statistics"][0]; keys = st.get("keys") or st.get("labels")
    out.append(f"\n## {ab} box ({', '.join(keys)})")
    for a in st["athletes"]:
        out.append(f"- {a['athlete']['displayName']}{' (starter)' if a.get('starter') else ''}: " +
                   ", ".join(f"{k}={v}" for k, v in zip(keys, a.get("stats") or [])) +
                   (f" DNP {a.get('reason','')}" if a.get("didNotPlay") else ""))
for t in (s.get("boxscore") or {}).get("teams", []):
    out.append(f"\n## {t['team']['abbreviation']} team: " + ", ".join(f"{x.get('label')}={x.get('displayValue')}" for x in t.get("statistics", [])))
out.append("\n## Linescore")
for c in comp["competitors"]:
    out.append(f"- {c['team']['abbreviation']}: " + " ".join(str(x.get('value')) for x in c.get("linescores", [])))
# plays mentioning player assists/turnovers/fouls
plays = s.get("plays") or []
mine = [p for p in plays if "Sengun" in (p.get("text") or "")]
out.append(f"\n## Sengun plays ({len(mine)})")
for p in mine:
    out.append(f"- Q{p.get('period',{}).get('number')} {p.get('clock',{}).get('displayValue')}: {p.get('text')}")
lg = M.player_logs(L, [PLAYER]).get(M.norm(PLAYER), {})
out.append("\n## Recent game log (" + ", ".join(lg.get("names", [])) + ")")
for r in (lg.get("rows") or [])[:20]:
    out.append("- " + json.dumps(r, default=str))
txt = "\n".join(out)
print(txt)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "GAME_REVIEW.md"), "w").write(txt)

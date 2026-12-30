"""One-off research (Dec 30): box scores for every losing Book-Backed-quality pick.
For each loss: final score/margin, the player's line (minutes or ice time, the stat), his average minutes in the
games before, and notable absences (DNPs) on both teams. Writes research/LOSSES.md. Read-only."""
import json, os, re, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import monitor as M

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALIAS = {"UTA": ["UTAH", "UTA"], "UTAH": ["UTAH", "UTA"], "WSH": ["WSH", "WAS"], "NY": ["NY", "NYK"], "GS": ["GS", "GSW"],
         "NO": ["NO", "NOP"], "SA": ["SA", "SAS"], "NJ": ["NJ", "NJD"], "LA": ["LA", "LAK"], "TB": ["TB", "TBL"]}


def losses():
    q = json.load(open(os.path.join(ROOT, "data", "tracker_queue.json")))
    out = []
    for e in q:
        if e.get("kind") != "SAFEST" or e["result"] != "Loss":
            continue
        n = e["row"][19]
        if e.get("ticker"):
            m, mb = re.search(r"(YES|NO) ask (\d+)", n), re.search(r"agree: ([\d.]+)% no-vig", n)
            if not m or not mb or not (87 <= int(m.group(2)) <= 91) or float(mb.group(1)) < int(m.group(2)):
                continue
        elif not e["key"].startswith("sog"):
            continue
        name = re.match(r"^(.*?) (Under |Over )?\d", e["row"][4]).group(1)
        out.append({"lg": e["row"][1], "game": e["row"][2], "start": e["start_pt"], "player": name, "pick": e["row"][4], "note": n})
    return out


def find_event(L, game, start):
    away, home = [x.strip() for x in game.split("@")]
    st = datetime.strptime(start, "%Y-%m-%d %H:%M").replace(tzinfo=M.PT)
    d = st.astimezone(M.ET).strftime("%Y%m%d")
    j = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/{L['sport']}/{L['league']}/scoreboard?dates={d}") or {}
    for ev in j.get("events", []):
        abbs = [c["team"]["abbreviation"] for c in ev["competitions"][0]["competitors"]]
        if any(a in abbs for a in ALIAS.get(home, [home])) and any(a in abbs for a in ALIAS.get(away, [away])):
            return ev["id"]
    return None


def main():
    out = ["# Loss review: box scores", ""]
    for l in losses():
        L = M.LEAGUES[l["lg"] if l["lg"] != "SOG" else "NHL"]
        eid = find_event(L, l["game"], l["start"])
        out.append(f"## {l['start'][:10]} {l['lg']} {l['game']}: {l['pick']}")
        if not eid:
            out += ["(game not found)", ""]
            continue
        s = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/{L['sport']}/{L['league']}/summary?event={eid}") or {}
        comp = (s.get("header", {}).get("competitions") or [{}])[0]
        score = " / ".join(f"{c['team']['abbreviation']} {c.get('score', '?')}" for c in comp.get("competitors", []))
        out.append(f"- Final: {score}")
        for team in s.get("boxscore", {}).get("players", []):
            ab = team["team"]["abbreviation"]
            dnp = []
            for grp in team.get("statistics", []):
                keys = grp.get("keys") or grp.get("labels") or []
                for a in grp.get("athletes", []):
                    nm = a["athlete"]["displayName"]
                    if a.get("didNotPlay") or not a.get("stats"):
                        if a.get("reason") or a.get("didNotPlay"):
                            dnp.append(f"{nm} ({a.get('reason', 'DNP')})")
                        continue
                    if M.norm(nm) == M.norm(l["player"]):
                        out.append(f"- {nm} ({ab}, {grp.get('name', '')}): " + ", ".join(f"{k}={v}" for k, v in zip(keys, a["stats"])))
            if dnp:
                out.append(f"- {ab} did not play: " + "; ".join(dnp[:8]))
        news = [h.get("headline", "") for h in (s.get("news", {}).get("articles") or [])[:3]]
        recap = (s.get("article") or {}).get("headline")
        if recap:
            out.append(f"- Recap: {recap}")
        out += [f"- Pick note: {l['note'][:260]}", ""]
    open(os.path.join(ROOT, "research", "LOSSES.md"), "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()

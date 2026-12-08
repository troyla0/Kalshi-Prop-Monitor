"""
Injury news vs line moves.

Every monitor run (every 30 minutes), for games starting within the next 12 hours:
  1. Read ESPN's injury report (each entry has the time ESPN posted it).
  2. Spot status changes for players with Kalshi props and for their teams' regulars
     (NBA: 12%+ of team minutes; NFL: 15%+ of team targets or carries).
  3. Record the Kalshi price of every affected prop at the moment the change was first seen.
  4. On later runs, compare the price now with the price at the news:
       - "NOT PRICED YET": 30+ minutes after the news, the line has moved less than 3 points
       - "PRICED IN": the line moved 3+ points in the expected direction
     Expected direction: a regular teammate ruled out -> overs for the remaining stars go UP;
     the player himself downgraded (questionable/doubtful) -> his overs go DOWN.

The result is written to NEWS.md. This can't be backtested (no historical injury timestamps), so it is
logged live and should be judged on its own track record over the coming weeks.
"""
import re
from datetime import datetime, timedelta, timezone

import monitor as M

SEVERITY = {"active": 0, "probable": 1, "day-to-day": 2, "questionable": 3, "doubtful": 4, "out": 5}
USAGE_STATS = {"KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNFLRECYDS", "KXNFLREC", "KXNFLRSHYDS",
               "KXNFLPASSYDS", "KXNFLANYTD", "KXNFLPASSTDS"}


def sev(status):
    s = (status or "active").lower()
    if re.search(r"injured reserve|suspend", s):
        return 5
    for k, v in SEVERITY.items():
        if k in s:
            return v
    return 0


def injury_report(L):
    j = M.get_json(f"https://site.api.espn.com/apis/site/v2/sports/{L['sport']}/{L['league']}/injuries") or {}
    out = {}
    for t in j.get("injuries", []):
        for x in t.get("injuries", []):
            a = x.get("athlete") or {}
            if a.get("displayName"):
                out[M.norm(a["displayName"])] = {"name": a["displayName"], "status": x.get("status", ""),
                                                 "date": x.get("date", ""), "note": x.get("shortComment", "")}
    return out


def track(lg, L, by_game, feats, now, state, cfg):
    """Returns nothing; updates state['news'] and state['inj'][lg]."""
    seen = state.setdefault("inj", {}).setdefault(lg, {})
    first_run = not seen
    news = state.setdefault("news", [])
    report = injury_report(L)

    # live prices and prop players, for games in the next 12h
    prices, props_by_team, game_of = {}, {}, {}
    for G in by_game.values():
        hrs = (G["game"]["start"] - now).total_seconds() / 3600
        if not 0 < hrs <= 12:
            continue
        for it in G["items"]:
            m = it["m"]
            p = M.parse_market(m)
            ya = M.price(m, "yes_ask")
            if not p or ya is None:
                continue
            team = M.resolve_team(p["code"], G["game"])
            prices[m["ticker"]] = ya * 100
            props_by_team.setdefault(team, []).append((p["player"], p["prop"], m["ticker"]))
            game_of[team] = G["game"]

    # who matters on each team: prop players + regulars
    watch = {}
    for team, props in props_by_team.items():
        for name, _, _ in props:
            watch[M.norm(name)] = (name, team, "prop")
        if feats:
            key = "min" if lg == "NBA" else "touches"
            for name, share in feats.team_regulars(team, key, min_share=0.12 if lg == "NBA" else 0.15).items():
                watch.setdefault(M.norm(name), (name, team, f"regular {share * 100:.0f}%"))

    for k, (name, team, why) in watch.items():
        cur = report.get(k, {"status": "Active", "date": "", "note": ""})
        prev = seen.get(k)
        seen[k] = cur["status"]
        if first_run or prev is None or sev(prev) == sev(cur["status"]):
            continue
        up = sev(cur["status"]) > sev(prev)
        affected = []
        for pname, prop, tk in props_by_team.get(team, []):
            series = tk.split("-")[0]
            if M.norm(pname) == k:
                if 0 < sev(cur["status"]) < 5:   # own downgrade/upgrade (Out = market usually voided)
                    affected.append({"player": pname, "prop": prop, "tk": tk, "dir": -1 if up else 1, "p0": prices[tk]})
            elif series in USAGE_STATS and ((up and sev(cur["status"]) >= 4) or (not up and sev(prev) >= 4)):
                affected.append({"player": pname, "prop": prop, "tk": tk, "dir": 1 if up else -1, "p0": prices[tk]})
        if not affected:
            continue
        g = game_of.get(team)
        news.append({"seen": now.isoformat(), "espn": cur["date"], "lg": lg, "who": name, "team": team, "why": why,
                     "from": prev or "Active", "to": cur["status"], "note": cur["note"][:160],
                     "game": g["name"] if g else "", "start": g["start"].isoformat() if g else "", "aff": affected})
        M.log(f"{lg} NEWS: {name} {prev} -> {cur['status']} ({len(affected)} props affected)")

    # update moves for open news items
    for n in news:
        if n["lg"] != lg:
            continue
        for a in n["aff"]:
            if a["tk"] in prices:
                a["p1"] = prices[a["tk"]]
    cutoff = now - timedelta(days=2)
    state["news"] = [n for n in news if datetime.fromisoformat(n["seen"]) >= cutoff]


def write_md(state, path, now, cfg):
    news = sorted(state.get("news", []), key=lambda n: n["seen"], reverse=True)
    out = [f"# Injury news vs line moves\n\nUpdated {M.fmt_pt(now)} PT. Status changes in the last 48h for star prop players "
           "and their teams' regulars, with how far the Kalshi line has moved since the news was first seen.\n\n"
           "**NOT PRICED YET** = 30+ min after the news, the line moved less than 3 points the expected way. "
           "These have not been backtested (no historical injury timestamps). Judge them on their live record.\n\n"]
    if not news:
        out.append("_No status changes yet._\n")
    else:
        out.append("| Seen (PT) | Game | News | Prop affected | Expected | Kalshi at news | Now | Move | Read |\n|---|---|---|---|---|---|---|---|---|\n")
        for n in news:
            seen = datetime.fromisoformat(n["seen"])
            started = n["start"] and datetime.fromisoformat(n["start"]) <= now
            for a in n["aff"]:
                p1 = a.get("p1", a["p0"])
                mv = p1 - a["p0"]
                expected = "over ↑" if a["dir"] > 0 else "over ↓"
                if started:
                    read = "game started"
                elif mv * a["dir"] >= 3:
                    read = "priced in"
                elif now - seen >= timedelta(minutes=30):
                    read = "**NOT PRICED YET**"
                else:
                    read = "just seen"
                out.append(f"| {M.fmt_pt(seen)[5:]} | {n['game']} | {n['who']} ({n['team']}, {n['why']}): {n['from']} → {n['to']} | "
                           f"{a['player']} {a['prop']} | {expected} | {a['p0']:.0f}% | {p1:.0f}% | {mv:+.0f} | {read} |\n")
    open(path, "w").writelines(out)

"""One-off probe: Kalshi NHL/shots series and ESPN NHL game-log stat names."""
import monitor as M
d = M.get_json(f"{M.KALSHI}/series?category=Sports") or {}
for s in d.get("series", []):
    t = (s.get("ticker", "") + " " + s.get("title", "")).upper()
    if "NHL" in t or "SHOT" in t or "HOCKEY" in t:
        print("SERIES", s.get("ticker"), "|", s.get("title"))
logs = M.player_logs(M.LEAGUES["NHL"], ["Kirill Kaprizov", "Nathan MacKinnon"])
for k, v in logs.items():
    print("ESPN", k, v["names"])
    print("  rows", [r["stats"] for r in v["rows"][:2]])

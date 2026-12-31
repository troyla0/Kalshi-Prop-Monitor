"""Builds the public Book-Backed website (one static index.html) from data/tracker_queue.json.
Book-Backed picks only. Usage: python site.py OUT_DIR"""
import html
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime

import monitor as M

ROOT = os.path.dirname(os.path.abspath(__file__))
E = html.escape
NUM = r"(\d+(?:\.\d+)?)"


def snapshots():
    import csv
    out = {}
    try:
        with open(os.path.join(ROOT, "data", "snapshots.csv"), newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out[(r.get("ticker"), r.get("snapshot"))] = r
    except OSError:
        pass
    return out


def picks():
    snaps = snapshots()
    q = json.load(open(os.path.join(ROOT, "data", "tracker_queue.json"), encoding="utf-8"))
    out = []
    for e in q:
        r = e["row"]
        if r[8] != "Book-Backed" or not e.get("ticker"):
            continue
        n = r[19]
        g = lambda pat: re.search(pat, n)
        ct = g(rf"(\d+) contracts, \${NUM} \+ \${NUM} fee, wins \${NUM}")
        ask, bk, sn = g(r"(YES|NO) ask (\d+)¢"), g(rf"{NUM}% no-vig across (\d+) book"), g(r"(\d+)h before start")
        role = g(r"Role: ([a-z ]+?) \(tracked only\)")
        model, hits = g(rf"model {NUM}%"), g(r"hit in (\d+) of last (\d+) games")
        units, back = g(rf"Stake {NUM}u"), g(r"Note: (first game back[^.]*?) \(tracked only\)")
        snap_row = snaps.get((e["ticker"], f"{sn.group(1)}h" if sn else ""), {})
        stake = float(ct.group(2)) + float(ct.group(3)) if ct else 0.0
        win = float(ct.group(4)) if ct else 0.0
        res = e["result"]
        out.append({"date": r[0], "sport": r[1], "game": r[2], "stat": r[3], "pick": r[4], "start": e["start_pt"],
                    "ask": int(ask.group(2)) if ask else None, "side": ask.group(1) if ask else "",
                    "books": float(bk.group(1)) if bk else None, "nbooks": int(bk.group(2)) if bk else None,
                    "snap": f"{sn.group(1)}h" if sn else "", "role": role.group(1) if role else "",
                    "stake": stake, "result": res, "actual": r[17], "link": r[21],
                    "profit": win if res == "Win" else (-stake if res == "Loss" else 0.0),
                    "close": e.get("close_c"), "clv": e.get("clv"),
                    "model": float(model.group(1)) if model else None,
                    "hits": (int(hits.group(1)), int(hits.group(2))) if hits else None,
                    "units": float(units.group(1)) if units else None, "back": back.group(1) if back else "",
                    "snaprow": snap_row})
    return out


def why(r):
    """The 'Why this pick' dropdown for one pick."""
    s, items = r.get("snaprow") or {}, []
    side = "No" if r["side"] == "NO" else "Yes"
    if r["ask"]:
        items.append(f"<b>Price:</b> {side} at {r['ask']}¢ on Kalshi, found {E(r['snap'])} before the game "
                     f"(the market's implied chance is {r['ask']}%).")
    if r["books"] is not None:
        gap = r["books"] - (r["ask"] or 0)
        items.append(f"<b>Sportsbooks agree:</b> after removing their margin, {r['nbooks']} sportsbook"
                     f"{'s' if r['nbooks'] != 1 else ''} put it at {r['books']:.1f}%, {gap:+.1f} points above the Kalshi price. "
                     "This is the main reason it qualifies.")
    if r["hits"]:
        items.append(f"<b>Track record:</b> this side hit in {r['hits'][0]} of the player's last {r['hits'][1]} games.")
    try:
        avg, proj = float(s.get("avg") or ""), float(s.get("proj_avg") or "")
        items.append(f"<b>Form:</b> averaging {avg:g} recently; projected {proj:g} for this game after the adjustments below.")
    except ValueError:
        pass
    m = []
    if s.get("def_vs_pos"):
        m.append(E(s["def_vs_pos"]))
    try:
        df = float(s.get("defense_factor") or "")
        m.append(f"overall the opponent allows {df * 100:.0f}% of normal")
    except ValueError:
        pass
    if m:
        items.append("<b>Matchup:</b> " + "; ".join(m) + ".")
    inj = []
    if s.get("injury_status"):
        inj.append(f"player status: {E(s['injury_status'])}")
    if s.get("star_teammates_out"):
        inj.append(f"teammates out: {E(s['star_teammates_out'])}")
    if inj:
        items.append("<b>Lineup:</b> " + "; ".join(inj) + ".")
    if s.get("weather") and s.get("weather") != "Indoor":
        items.append(f"<b>Weather:</b> {E(s['weather'])}.")
    if r["model"] is not None and r["ask"]:
        items.append(f"<b>Our model:</b> {r['model']:.1f}% chance vs the {r['ask']}% price.")
    if r["units"]:
        items.append(f"<b>Stake:</b> {r['units']:g} unit{'s' if r['units'] != 1 else ''} ({money(r['stake'])} including fee), "
                     "sized by how far the sportsbooks sit above the price.")
    tags = [t for t in (f"minutes {r['role']}" if r["role"] else "", r["back"]) if t]
    if tags:
        items.append("<b>Tracked notes:</b> " + E("; ".join(tags)) + " (for review only, not used to pick).")
    if r["close"] is not None:
        items.append(f"<b>At tip-off:</b> {r['close']}¢ ({r['clv']:+d}¢ vs our price).".replace("(-", "(−"))
    if r["result"] in ("Win", "Loss"):
        items.append(f"<b>Result:</b> {r['result']}" + (f", actual {E(r['actual'])}" if r["actual"] else "") + ".")
    return ("<details class='why'><summary>Why this pick</summary><ul>" + "".join(f"<li>{i}</li>" for i in items)
            + "</ul></details>")


def money(v, sign=False):
    s = f"${abs(v):,.2f}"
    return ("+" if v > 0 else "−" if v < 0 else "") + s if sign else ("−" if v < 0 else "") + s


def pct(v, sign=False):
    return (f"{v:+.1f}%" if sign else f"{v:.1f}%").replace("-", "−")


def clv_cell(r):
    if r.get("close") is None:
        return f"<td class='n'>{r['ask']}¢</td>" if r.get("ask") else "<td class='n'>—</td>"
    c = "ok" if r["clv"] > 0 else "bad" if r["clv"] < 0 else "muted"
    return f"<td class='n'>{r['ask']}¢ → <span class='{c}'>{r['close']}¢</span></td>"


def summary(rs):
    w = sum(r["result"] == "Win" for r in rs)
    st = sum(r["stake"] for r in rs)
    pr = sum(r["profit"] for r in rs)
    imp = sum(r["ask"] or 0 for r in rs) / len(rs) if rs else 0
    cl = [r["clv"] for r in rs if r.get("clv") is not None]
    return {"clv": sum(cl) / len(cl) if cl else None, "clv_pos": 100 * sum(c > 0 for c in cl) / len(cl) if cl else None,
            "clv_n": len(cl), "clv_neg": 100 * sum(c < 0 for c in cl) / len(cl) if cl else None,
            "w": w, "l": len(rs) - w, "profit": pr, "staked": st, "roi": 100 * pr / st if st else 0,
            "hit": 100 * w / len(rs) if rs else 0, "imp": imp}


def chart(graded):
    by = defaultdict(float)
    for r in graded:
        by[r["start"][:10]] += r["profit"]
    days = sorted(by)
    if not days:
        return "<p class='muted'>No graded days yet.</p>"
    cum, pts = 0.0, []
    for d in days:
        cum += by[d]
        pts.append((d, cum))
    W, H, ml, mr, mt, mb = 420, 200, 56, 24, 12, 28
    lo, hi = min(0, min(v for _, v in pts)), max(0, max(v for _, v in pts))
    hi = hi if hi > lo else lo + 1
    X = lambda i: ml + (W - ml - mr) * (i / (len(pts) - 1) if len(pts) > 1 else 0.5)
    Y = lambda v: mt + (H - mt - mb) * (1 - (v - lo) / (hi - lo))
    step = max(1, len(pts) // 6)
    s = [f"<svg viewBox='0 0 {W} {H}' role='img' aria-label='Running profit by game day'>"]
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        s.append(f"<line x1='{ml}' x2='{W - mr}' y1='{Y(v):.1f}' y2='{Y(v):.1f}' class='grid'/>"
                 f"<text x='{ml - 6}' y='{Y(v) + 4:.1f}' text-anchor='end'>{money(v)}</text>")
    s.append(f"<line x1='{ml}' x2='{W - mr}' y1='{Y(0):.1f}' y2='{Y(0):.1f}' class='zero'/>")
    s.append("<polyline class='line' points='" + " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, (_, v) in enumerate(pts)) + "'/>")
    for i, (d, v) in enumerate(pts):
        lab = datetime.strptime(d, "%Y-%m-%d").strftime("%b %-d")
        s.append(f"<circle cx='{X(i):.1f}' cy='{Y(v):.1f}' r='4'><title>{lab}: {money(v, True)}</title></circle>")
        if i % step == 0 or i == len(pts) - 1:
            anchor = "end" if i == len(pts) - 1 and len(pts) > 1 else ("start" if i == 0 and len(pts) > 1 else "middle")
            s.append(f"<text x='{X(i):.1f}' y='{H - 8}' text-anchor='{anchor}'>{lab}</text>")
    s.append("</svg>")
    return "".join(s)


def table(head, rows, num_cols=()):
    h = "".join(f"<th{' class=n' if i in num_cols else ''}>{E(c)}</th>" for i, c in enumerate(head))
    b = "".join(row if isinstance(row, str) else "<tr>" + "".join(c if c.startswith("<td") else f"<td{' class=n' if i in num_cols else ''}>{c}</td>"
                                 for i, c in enumerate(row)) + "</tr>" for row in rows)
    return f"<div class='tw'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"


def breakdown(graded, key, label):
    g = defaultdict(list)
    for r in graded:
        k = key(r)
        if k:
            g[k].append(r)
    rows = []
    for k, rs in sorted(g.items(), key=lambda kv: -len(kv[1])):
        s = summary(rs)
        cls = "ok" if s["profit"] >= 0 else "bad"
        rows.append([E(k), str(s["w"]), str(s["l"]), f"<td class='n {cls}'>{money(s['profit'], True)}</td>",
                     f"<td class='n {cls}'>{pct(s['roi'], True)}</td>",
                     "—" if s["clv"] is None else f"{s['clv']:+.1f}¢".replace("-", "−")])
    return f"<details><summary>{E(label)}</summary>" + table([label.replace("By ", "").capitalize(), "Won", "Lost", "Profit", "ROI", "Avg move"], rows, (1, 2, 3, 4, 5)) + "</details>"


def build(out_dir, now=None):
    now = now or datetime.now(M.PT)
    ps = picks()
    graded = [r for r in ps if r["result"] in ("Win", "Loss")]
    open_ = sorted([r for r in ps if r["result"] == "Pending"], key=lambda r: r["start"])
    s = summary(graded)
    first = min((r["start"][:10] for r in graded), default="")
    first = datetime.strptime(first, "%Y-%m-%d").strftime("%b %-d") if first else ""
    cls = "ok" if s["profit"] >= 0 else "bad"
    cs = summary([r for r in ps if r.get("clv") is not None])
    clv_txt = "—" if cs["clv"] is None else f"{cs['clv']:+.1f}¢".replace("-", "−")
    clv_cls = "" if cs["clv"] is None else ("ok" if cs["clv"] > 0 else "bad" if cs["clv"] < 0 else "")
    clv_sub = ("not measured yet" if cs["clv"] is None else
               f"{cs['clv_pos']:.0f}% moved our way, {cs['clv_neg']:.0f}% against ({cs['clv_n']} picks)")

    def link(r):
        u = r["link"] if r["link"].startswith("https://") else ""
        return f"<a href='{E(u)}' target='_blank' rel='noopener'>{E(r['pick'])}</a>" if u else E(r["pick"])

    open_rows = []
    for r in open_:
        st = datetime.strptime(r["start"], "%Y-%m-%d %H:%M")
        price = f"{'No ' if r['side'] == 'NO' else ''}{r['ask']}¢" if r["ask"] else "—"
        books = f"{r['books']:.1f}%" if r["books"] is not None else "—"
        open_rows.append(f"<div class='pick'><div class='ph'>{link(r)}<span class='n'>Recommended stake {money(r['stake'])}</span></div>"
                         f"<div class='tag'>{st.strftime('%a %-I:%M %p')} · {E(r['game'])} · Ask {price} · Books {books}"
                         f"{' · Minutes: ' + E(r['role']) if r['role'] else ''}</div>{why(r)}</div>")
    recent = sorted(graded, key=lambda r: r["start"])[-20:][::-1]
    rec_rows = [[datetime.strptime(r["start"][:10], "%Y-%m-%d").strftime("%b %-d"), E(r["pick"]),
                 clv_cell(r), f"<td class='{'ok' if r['result'] == 'Win' else 'bad'}'>{r['result']}"
                 + (f"<div class='tag'>actual {E(r['actual'])}</div>" if r["actual"] else "") + "</td>"] for r in recent]
    body = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Book-Backed picks</title><style>
:root{{--bg:#f7f6f3;--panel:#fff;--fg:#1d1d1b;--muted:#6b6a66;--line:#e4e2dc;--ok:#1f7a4a;--bad:#b3261e;--accent:#3b5bdb}}
@media(prefers-color-scheme:dark){{:root{{--bg:#151514;--panel:#1f1f1d;--fg:#ecebe7;--muted:#a3a19b;--line:#33322f;--ok:#5cc28d;--bad:#f07a72;--accent:#8ea4ff}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
main{{max-width:960px;margin:0 auto;padding:20px 16px 48px;display:flex;flex-direction:column;gap:18px}}
h1{{font:400 30px/1.2 Georgia,serif;margin:0}}h2{{font-size:18px;margin:0 0 8px}}
.muted,.tag{{color:var(--muted);font-size:13px}}.lede{{margin:6px 0 0}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}}
.big{{display:block;font:400 30px/1.2 Georgia,serif;margin-top:4px;font-variant-numeric:tabular-nums}}
.ok{{color:var(--ok)}}.bad{{color:var(--bad)}}a{{color:var(--accent)}}
.tw{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:15px}}
th{{text-align:left;color:var(--muted);font-size:12px;font-weight:600;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}}
td:first-child{{white-space:nowrap}}td{{padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}}.n{{text-align:right;white-space:nowrap}}
svg{{width:100%;height:auto;display:block}}svg text{{fill:var(--muted);font-size:12px}}.grid{{stroke:var(--line)}}.zero{{stroke:var(--muted)}}
.line{{fill:none;stroke:var(--accent);stroke-width:2.5}}circle{{fill:var(--accent)}}
details{{margin-top:8px}}.pick{{border-top:1px solid var(--line);padding:10px 0}}.pick:first-of-type{{border-top:0}}.ph{{display:flex;justify-content:space-between;gap:10px;font-weight:500}}.why li{{overflow-wrap:anywhere}}.why{{font-size:14px}}.why summary{{font-weight:500;color:var(--accent);font-size:13px}}.why ul{{margin:6px 0 2px;padding-left:18px}}.why li{{margin:3px 0;color:var(--fg)}}summary{{cursor:pointer;font-weight:600;padding:4px 0}}li{{margin:4px 0}}
</style></head><body><main>
<header><h1>Book-Backed picks</h1>
<p class="lede">Book-Backed picks are <b>{s['w']}–{s['l']}</b>, {'up' if s['profit'] >= 0 else 'down'} <b>{money(abs(s['profit']))}</b> on {money(s['staked'])} staked. They hit {pct(s['hit'])} of the time against the {pct(s['imp'])} their prices implied.</p>
<p class="muted">Updated {now.strftime('%a %b %-d, %-I:%M %p')} PT. Refreshes after each hourly check. Kalshi player props priced 87–91¢ where sportsbooks agree. 1 unit = $10. Picks are not placed automatically.</p></header>
<section class="tiles">
<div class="card"><span class="muted">Record</span><span class="big">{s['w']}–{s['l']}</span></div>
<div class="card"><span class="muted">Profit</span><span class="big {cls}">{money(s['profit'], True)}</span></div>
<div class="card"><span class="muted">ROI</span><span class="big {cls}">{pct(s['roi'], True)}</span></div>
<div class="card"><span class="muted">Price move by tip-off</span><span class="big {clv_cls}">{clv_txt}</span><span class="muted">{clv_sub}</span></div>
<div class="card"><span class="muted">Hit rate</span><span class="big">{pct(s['hit'])}</span><span class="muted">prices implied {pct(s['imp'])}</span></div>
</section>
<section class="card"><h2>Picks waiting on a result</h2>
{''.join(open_rows) if open_rows else "<p class='muted'>Nothing open right now. New picks appear after the morning check.</p>"}
<p class="muted">Tap a pick to open its Kalshi market. "Books" is the sportsbooks' no-vig chance. "Recommended stake" is what the pick would cost, fee included (not placed).</p></section>
<section class="card"><h2>Is the market agreeing with us?</h2>
<p>We compare the Kalshi price of each pick at tip-off with the price when it was picked. If prices keep rising toward our side after we pick, the market is confirming the picks before results come in, which is the best early sign of a real edge. Prices falling on average would point to a lucky streak.</p>
<p class="muted">Average move: <b class="{clv_cls}">{clv_txt}</b> · {clv_sub}.</p></section>
<section class="card"><h2>Profit over time</h2>{chart(graded)}</section>
<section class="card"><h2>Recent results</h2><p class="muted">Last 20 graded picks, newest first. Green tip-off price = the market moved our way after we picked.</p>
{table(['Date', 'Pick', 'Price → tip-off', 'Result'], rec_rows, (2,))}</section>
<section class="card"><h2>Where the edge holds up</h2>
{breakdown(graded, lambda r: r['stat'], 'By stat')}
{breakdown(graded, lambda r: r['sport'], 'By sport')}
{breakdown(graded, lambda r: (r['snap'] + ' before game') if r['snap'] else '', 'By hours before game')}
{breakdown(graded, lambda r: f"{r['ask']}¢" if r['ask'] else '', 'By price')}
{breakdown([r for r in graded if r['sport'] == 'NBA'], lambda r: r['role'] or 'not tagged yet', 'By minutes trend (NBA)')}
</section>
<details class="card"><summary>How picks are chosen</summary><ol>
<li>Every hour a job reads Kalshi's star-player prop markets for NBA and NFL games and checks them 12, 6, 3 and 1 hours before each game.</li>
<li>A side qualifies when its price is 87–91¢ and the player cleared the line in nearly all recent games.</li>
<li>Sportsbooks must back it: their no-vig chance, averaged across books, has to be at or above the Kalshi price.</li>
<li>Stake is 1 unit ($10) when books sit 0–1 point above the price, 1.5 units at 1–2 points and 2 units at 2+ points. Kalshi's fee is included in profit.</li>
<li>Results come from Kalshi's settlement; the actual stat from the box score. Voided markets are left out.</li>
</ol></details>
</main></body></html>"""
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(body)
    open(os.path.join(out_dir, ".nojekyll"), "w").close()
    return s


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else "site_out"))

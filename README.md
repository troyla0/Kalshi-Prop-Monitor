# Kalshi star player prop monitor

Watches Kalshi's NFL and NBA player prop markets and flags props where a model of the player's
"true" chance beats the price Kalshi is charging. It runs by itself on GitHub's servers every
30 minutes. Nothing runs on your computer. **It only monitors and recommends. It never places bets.**

## Where to look

- **[EDGES.md](EDGES.md)**: current edges for games that haven't started, biggest first.
- **[MOVES.md](MOVES.md)**: line moves of 4+ points between snapshots in the last 48 hours.
- **[PAPER.md](PAPER.md)**: paper trading (pretend $10 bets) of the best pattern found so far: YES on NHL star props at the 1-hour snapshot, with NFL/NBA logged for comparison.
- **[NEWS.md](NEWS.md)**: injury status changes and whether the Kalshi line has caught up yet.
- **[BACKTEST2.md](BACKTEST2.md)**: test of the minutes / positional-defense / vacated-usage model.
- `data/snapshots.csv`: every snapshot row (open in Google Sheets or Excel).
- `data/moves.csv`: every logged move.

## How it works

For each game with props, it takes one snapshot when the game is **12h, 6h, 3h and 1h** from start.

**Implied probability** is the Kalshi price. A YES contract that costs 40¢ means the market says 40%.
The equivalent American odds are shown too (40% = +150, and 100 / (150 + 100) × 100 = 40%).

**True probability** starts from the player's recent hit rate on that exact line (last 15 games;
adds last season if this season is thin), then adjusts the player's average for:

| Factor | Source | Effect |
|---|---|---|
| Matchup | Opponent points allowed per game vs league average (ESPN standings) | ×0.85 to ×1.15 |
| Weather (outdoor NFL) | Open-Meteo forecast at kickoff | Wind 15+ mph ×0.94 and 20+ ×0.88 on passing/receiving; rain ×0.95; ≤20°F ×0.96; rushing gets a small bump |
| Player's injury status | ESPN injury report | Out = skipped, Doubtful ×0.5, Questionable ×0.9 |
| Star teammate ruled out | ESPN injury report | +4% (NFL) / +5% (NBA) usage bump per star out |

The final number is half the adjusted hit rate and half a statistical model around the adjusted
average (normal curve for yards/points, Poisson for touchdowns).

**Edge** = true % minus implied %, checked for both YES (over) and NO (under). True % is one third
model, two thirds Kalshi price. It's flagged when the edge is 3 to 15 points and the price is between
5¢ and 95¢, keeping only the best line per player, stat and game.

**Backtest**: runs every Monday on the latest 14 days of settled props and saves a copy under
`data/backtests/`. So far the rules have **not** shown a reliable profit. Treat flags as a watch list.

**Stars**: Kalshi lists props for role players too, so by default a player counts as a star when
their recent per-game average clears any of these bars:

- NBA: 20+ points, 10+ rebounds, or 7+ assists
- NFL: 220+ passing yards, 65+ rushing yards, 60+ receiving yards, or 0.6+ touchdowns

Change the bars with `star_thresholds`, or list exact names in `watchlist` to track only those players.
An edge also needs at least 8 games of history (`min_games`) to be flagged.

## Extra context (not used for flags)

Each snapshot row also shows a projection built from box scores in `data/box/`: per-minute (NBA) or
per-target/carry/attempt (NFL) rates × projected minutes or opportunities, the opponent's defense against
the player's position, and the share of team minutes/opportunities left by teammates who are out. In the
backtest these did **not** beat Kalshi's price (see BACKTEST2.md), so they are shown for context and don't
drive the edge flags.

## Settings (`config.json`)

| Setting | Default | Meaning |
|---|---|---|
| `leagues` | `["NFL","NBA"]` | Leagues to watch |
| `snapshot_hours` | `[12,6,3,1]` | Hours before start to snapshot |
| `model_weight` | `0.33` | How much the model counts vs the Kalshi price when computing true % (backtest: the market alone was more accurate) |
| `edge_threshold_pts` | `3` | Minimum edge to flag |
| `edge_max_pts` | `15` | Edges bigger than this are marked "likely model error" instead of flagged |
| `move_threshold_pts` | `4` | Minimum move to log |
| `min_price_cents` / `max_price_cents` | `5` / `95` | Ignore long shots and near-locks |
| `min_volume` | `0` | Ignore thinly traded markets |
| `games_sample` | `15` | Recent games used for the hit rate |
| `watchlist` | `[]` | Exact player names to track instead of the star bars |
| `star_thresholds` | see above | Per-game averages that make a player a star |
| `min_games` | `8` | Games of history needed before flagging an edge |
| `series_override` | `{}` | Pin exact Kalshi series tickers per league, e.g. `{"NBA": ["KXNBAPTS"]}` |

Edit the file on GitHub (pencil icon) and commit. The next run uses it.

## Preview any time

Actions tab → **Preview edges now** → **Run workflow** scores every game in the next 36 hours (or
the hours you enter) and writes **[PREVIEW.md](PREVIEW.md)**, without touching the snapshot history.

## Test run

Actions tab → **Prop monitor** → **Run workflow**, tick *force* to snapshot every game starting in
the next 12 hours right away.

## Limits to keep in mind

- The defense adjustment uses points allowed, not position-specific defense (e.g. yards allowed to WRs).
- Injury news can land after a snapshot. Check the 1h snapshot before acting.
- The model is a starting point, not a guarantee. Past hit rates don't guarantee future results.
- GitHub can start scheduled runs a few minutes late, and pauses schedules on repos with no activity
  for 60 days (this repo commits on its own, so that shouldn't happen during the season).
- Private repos get 2,000 free Actions minutes a month; a 30-minute schedule uses about 1,450.

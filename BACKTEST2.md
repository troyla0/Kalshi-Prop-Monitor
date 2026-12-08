# Projection model backtest

Run 2026-12-07 22:31 PT. 2550 settled star props (2026-11-24 to 2026-12-07), priced at the Kalshi ask ~1h before start. Week 1 = before 2026-12-01, week 2 = 2026-12-01 on.

New model = minutes/opportunity projection x defense vs position x vacated teammate usage.
Old model = recent hit rate x team points allowed.

## Accuracy (Brier, lower is better)

| | All | Week 1 | Week 2 |
|---|---|---|---|
| Kalshi price | 0.1535 | 0.1510 | 0.1564 |
| Old model | 0.1591 | 0.1518 | 0.1676 |
| New model | 0.1658 | 0.1565 | 0.1767 |

### Blends of new model and Kalshi price

| Model weight | All | Week 1 | Week 2 |
|---|---|---|---|
| 0.25 | 0.1545 | 0.1505 | 0.1591 |
| 0.33 | 0.1551 | 0.1507 | 0.1603 |
| 0.5 | 0.1568 | 0.1513 | 0.1633 |
| 0.75 | 0.1606 | 0.1533 | 0.1692 |

## Calibration of the new model

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 517 | 7.7% | 7.9% |
| 10-20 | 296 | 15.5% | 15.3% |
| 20-30 | 234 | 23.5% | 22.6% |
| 30-40 | 203 | 29.6% | 31.1% |
| 40-50 | 186 | 41.9% | 38.3% |
| 50-60 | 206 | 51.0% | 48.7% |
| 60-70 | 194 | 59.8% | 58.6% |
| 70-80 | 236 | 72.0% | 67.7% |
| 80-90 | 290 | 79.3% | 78.5% |
| 90-100 | 188 | 86.7% | 86.7% |

## Betting results (one bet per player/stat/game)

| Rule | Period | Bets | Hit rate | Avg price | ROI after fees |
|---|---|---|---|---|---|
| Old live rules (old model, w 0.33, edge 3-15) | Week 1 | 141 | 48.2% | 42.7¢ | +8.6% |
| Old live rules (old model, w 0.33, edge 3-15) | Week 2 | 149 | 43.6% | 44.3¢ | -5.8% |
| Old live rules (old model, w 0.33, edge 3-15) | All | 290 | 45.9% | 43.5¢ | +1.1% |
| New model, w 0.33, edge 3-15 | Week 1 | 163 | 48.5% | 48.0¢ | -3.0% |
| New model, w 0.33, edge 3-15 | Week 2 | 178 | 42.7% | 46.5¢ | -12.4% |
| New model, w 0.33, edge 3-15 | All | 341 | 45.5% | 47.2¢ | -7.8% |
| New model, w 0.5, edge 3-15 | Week 1 | 263 | 51.7% | 48.3¢ | +3.2% |
| New model, w 0.5, edge 3-15 | Week 2 | 257 | 46.7% | 47.7¢ | -6.0% |
| New model, w 0.5, edge 3-15 | All | 520 | 49.2% | 48.0¢ | -1.3% |
| New model, w 0.5, edge 5-15 | Week 1 | 160 | 49.4% | 47.7¢ | -0.5% |
| New model, w 0.5, edge 5-15 | Week 2 | 174 | 43.1% | 47.1¢ | -12.6% |
| New model, w 0.5, edge 5-15 | All | 334 | 46.1% | 47.4¢ | -6.7% |
| New model alone, edge 5-15 | Week 1 | 301 | 55.8% | 51.1¢ | +5.9% |
| New model alone, edge 5-15 | Week 2 | 259 | 51.4% | 52.6¢ | -5.7% |
| New model alone, edge 5-15 | All | 558 | 53.8% | 51.7¢ | +0.6% |
| New model alone, edge 10-25 | Week 1 | 168 | 50.6% | 46.8¢ | +4.2% |
| New model alone, edge 10-25 | Week 2 | 176 | 45.5% | 48.0¢ | -9.2% |
| New model alone, edge 10-25 | All | 344 | 48.0% | 47.4¢ | -2.7% |

## Where the new model disagrees most with the old

Props with a teammate out (vacated share > 10%):

- 333 props. Brier: Kalshi 0.1714, old 0.1758, new 0.1922

| Rule | Period | Bets | Hit rate | Avg price | ROI after fees |
|---|---|---|---|---|---|
| New model, w 0.5, edge 3-15 | teammate out | 60 | 48.3% | 51.9¢ | -10.4% |

## Caveats

- Teammates out are read from the game's box score (hindsight). Injury reports usually reveal it before the game, but late scratches would not be known.
- Prices are hourly candle closes about 1h before start. Real fills can be worse.
- Two weeks is a small sample. Week 2 is the honest test: nothing was tuned on it.

# Backtest

Run 2026-12-28 04:28 PT. Settled star props from the last 14 days, priced at the Kalshi ask about 1h before start.

**4181 props scored** (1363 NFL, 1371 NBA). YES won 33.4% of the time.

## Accuracy (Brier score, lower is better)

- Model: **0.1547**
- Kalshi price (mid): **0.1472**
- Raw hit rate alone: 0.1597

## Calibration: when the model says X%, how often does YES win?

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 936 | 7.2% | 6.2% |
| 10-20 | 657 | 11.4% | 12.9% |
| 20-30 | 490 | 23.9% | 22.5% |
| 30-40 | 485 | 26.2% | 30.5% |
| 40-50 | 352 | 40.6% | 39.9% |
| 50-60 | 303 | 52.1% | 49.1% |
| 60-70 | 291 | 59.5% | 62.1% |
| 70-80 | 268 | 70.9% | 70.8% |
| 80-90 | 275 | 82.9% | 82.5% |
| 90-100 | 124 | 94.4% | 89.3% |
## Current live rules

Model weight 0.33, edge 3-15 pts, one bet per player/stat/game. Split in two halves to show whether results hold up.

| Period | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| All | 581 | 36.8% | 39.1¢ | 43.8% | -5.8% | -10.6% |
| Before 2026-12-21 | 318 | 39.9% | 40.0¢ | 44.6% | -0.2% | -4.9% |
| 2026-12-21 on | 263 | 33.1% | 38.0¢ | 42.9% | -13.0% | -17.8% |

## Old rules (raw model, edge ≥ X, no cap)

| Edge ≥ | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5 pts | 1806 | 40.4% | 40.5¢ | 51.4% | -0.4% | -4.6% |
| 10 pts | 829 | 38.1% | 39.1¢ | 54.2% | -2.6% | -7.2% |
| 15 pts | 323 | 32.8% | 37.1¢ | 56.6% | -11.5% | -16.4% |
| 20 pts | 95 | 35.8% | 35.8¢ | 61.1% | +0.0% | -5.1% |

### By side (edge ≥ 5)

| Side | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| YES | 1228 | 32.5% | 34.5¢ | 45.7% | -5.8% | -10.7% |
| NO | 578 | 57.1% | 53.4¢ | 63.6% | +7.0% | +3.7% |

### By prop (edge ≥ 5)

| Prop | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| KXNBA3PT | 137 | 45.3% | 42.5¢ | 53.2% | +6.5% | +2.4% |
| KXNBAAST | 139 | 33.8% | 41.2¢ | 51.3% | -17.9% | -22.0% |
| KXNBAPTS | 172 | 45.9% | 48.8¢ | 59.6% | -6.0% | -9.5% |
| KXNBAREB | 160 | 51.2% | 46.7¢ | 56.6% | +9.8% | +6.1% |
| KXNFLPASSTDS | 27 | 29.6% | 37.3¢ | 46.3% | -20.6% | -25.5% |
| KXNFLPASSYDS | 65 | 33.8% | 39.4¢ | 52.4% | -14.1% | -18.4% |
| KXNFLREC | 150 | 48.0% | 40.2¢ | 51.5% | +19.4% | +15.2% |
| KXNFLRECYDS | 230 | 42.2% | 43.9¢ | 55.3% | -3.9% | -7.9% |
| KXNFLRSHYDS | 135 | 52.6% | 47.3¢ | 58.4% | +11.1% | +7.4% |
| KXNHLAST | 153 | 32.7% | 35.5¢ | 46.2% | -8.0% | -12.8% |
| KXNHLGOAL | 163 | 28.2% | 27.9¢ | 39.8% | +1.3% | -4.8% |
| KXNHLPTS | 275 | 33.8% | 35.3¢ | 45.9% | -4.3% | -9.1% |

### By price of the side bet (edge ≥ 5)

| Price | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5-30¢ | 736 | 14.8% | 16.3¢ | 27.3% | -9.2% | -18.1% |
| 30-50¢ | 405 | 41.0% | 39.6¢ | 51.3% | +3.6% | -1.5% |
| 50-70¢ | 374 | 58.3% | 59.1¢ | 70.5% | -1.3% | -4.7% |
| 70-85¢ | 228 | 78.9% | 76.9¢ | 86.3% | +2.7% | +0.3% |
| 85-95¢ | 63 | 88.9% | 87.8¢ | 94.9% | +1.2% | +0.1% |

## Chasing a 90% hit rate

| Rule | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| Any side priced 85-95¢ (no model) | 1167 | 89.6% | 90.4¢ | 86.7% | -0.9% | -2.0% |
| Priced 85-95¢ and model edge ≥ 0 | 375 | 89.1% | 90.1¢ | 93.1% | -1.2% | -2.3% |
| Priced 85-95¢ and model edge ≥ 3 | 147 | 85.7% | 88.7¢ | 94.0% | -3.4% | -4.5% |
| Model ≥ 90% on the side, any price | 725 | 92.3% | 93.1¢ | 94.5% | -0.9% | -2.1% |
| Model ≥ 90% and edge ≥ 5 | 127 | 85.0% | 84.0¢ | 93.7% | +1.2% | -0.3% |

## Parlays of favorites

Each leg = the favored side of a prop, bought at the ask, from different games on the same day. Parlay price = product of leg prices. 4,000 random parlays per row.

| Leg prices | Legs | Hit rate | Parlay price | Win per $1 staked | ROI before fees |
|---|---|---|---|---|---|
| 90-96.0¢ | 1 | 92.9% | 92.7¢ | $0.08 | +0.2% |
| 90-96.0¢ | 2 | 86.6% | 85.9¢ | $0.16 | +0.8% |
| 90-96.0¢ | 3 | 82.4% | 79.5¢ | $0.26 | +3.6% |
| 90-96.0¢ | 4 | 77.7% | 73.8¢ | $0.35 | +5.3% |
| 93-99.0¢ | 1 | 94.8% | 96.0¢ | $0.04 | -1.3% |
| 93-99.0¢ | 2 | 90.7% | 92.0¢ | $0.09 | -1.5% |
| 93-99.0¢ | 3 | 86.7% | 88.2¢ | $0.13 | -1.8% |
| 93-99.0¢ | 4 | 81.1% | 84.7¢ | $0.18 | -4.2% |
| 96-99.5¢ | 1 | 96.9% | 97.6¢ | $0.02 | -0.7% |
| 96-99.5¢ | 2 | 95.0% | 95.1¢ | $0.05 | -0.1% |
| 96-99.5¢ | 3 | 93.1% | 92.7¢ | $0.08 | +0.5% |
| 96-99.5¢ | 4 | 90.2% | 90.4¢ | $0.11 | -0.3% |

## Caveats

- Defense factor uses today's standings (look-ahead). Star status uses current averages.
- No historical injury or weather data, so those adjustments are off here.
- Prices are the hourly candle close, not the exact order book. Real fills can be worse.
- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.
- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.

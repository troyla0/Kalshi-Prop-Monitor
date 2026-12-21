# Backtest

Run 2026-12-21 04:26 PT. Settled star props from the last 14 days, priced at the Kalshi ask about 1h before start.

**4141 props scored** (1353 NFL, 1353 NBA). YES won 35.3% of the time.

## Accuracy (Brier score, lower is better)

- Model: **0.1536**
- Kalshi price (mid): **0.1481**
- Raw hit rate alone: 0.1580

## Calibration: when the model says X%, how often does YES win?

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 852 | 5.2% | 6.1% |
| 10-20 | 677 | 12.9% | 12.5% |
| 20-30 | 488 | 23.0% | 21.8% |
| 30-40 | 450 | 30.0% | 30.9% |
| 40-50 | 351 | 45.9% | 39.7% |
| 50-60 | 353 | 51.0% | 50.4% |
| 60-70 | 303 | 65.3% | 60.8% |
| 70-80 | 281 | 72.6% | 70.9% |
| 80-90 | 260 | 88.5% | 82.3% |
| 90-100 | 126 | 88.9% | 88.5% |
## Current live rules

Model weight 0.33, edge 3-15 pts, one bet per player/stat/game. Split in two halves to show whether results hold up.

| Period | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| All | 544 | 38.2% | 39.0¢ | 43.6% | -2.0% | -6.8% |
| Before 2026-12-14 | 251 | 36.7% | 39.3¢ | 44.1% | -6.8% | -11.4% |
| 2026-12-14 on | 293 | 39.6% | 38.8¢ | 43.2% | +2.1% | -2.7% |

## Old rules (raw model, edge ≥ X, no cap)

| Edge ≥ | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5 pts | 1836 | 41.7% | 40.3¢ | 50.7% | +3.6% | -0.7% |
| 10 pts | 798 | 39.0% | 38.9¢ | 53.6% | +0.1% | -4.6% |
| 15 pts | 288 | 37.2% | 36.3¢ | 55.4% | +2.4% | -2.7% |
| 20 pts | 84 | 36.9% | 37.5¢ | 62.1% | -1.5% | -6.5% |

### By side (edge ≥ 5)

| Side | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| YES | 1285 | 37.0% | 35.1¢ | 45.9% | +5.2% | +0.4% |
| NO | 551 | 52.8% | 52.3¢ | 62.1% | +1.1% | -2.3% |

### By prop (edge ≥ 5)

| Prop | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| KXNBA3PT | 140 | 42.1% | 41.8¢ | 51.6% | +0.9% | -3.3% |
| KXNBAAST | 136 | 39.7% | 42.5¢ | 53.1% | -6.6% | -10.7% |
| KXNBAPTS | 175 | 49.7% | 47.3¢ | 57.5% | +5.1% | +1.3% |
| KXNBAREB | 150 | 49.3% | 44.2¢ | 53.2% | +11.5% | +7.7% |
| KXNFLPASSTDS | 24 | 16.7% | 37.7¢ | 46.1% | -55.8% | -60.4% |
| KXNFLPASSYDS | 56 | 44.6% | 39.1¢ | 50.9% | +14.3% | +9.9% |
| KXNFLREC | 137 | 46.0% | 43.0¢ | 53.6% | +6.9% | +2.8% |
| KXNFLRECYDS | 264 | 45.1% | 42.1¢ | 52.7% | +7.1% | +3.0% |
| KXNFLRSHYDS | 139 | 42.4% | 45.8¢ | 58.1% | -7.3% | -11.0% |
| KXNHLAST | 185 | 38.4% | 38.6¢ | 48.9% | -0.6% | -5.1% |
| KXNHLGOAL | 152 | 32.2% | 24.2¢ | 35.8% | +33.4% | +26.6% |
| KXNHLPTS | 278 | 36.7% | 36.4¢ | 46.4% | +0.9% | -3.9% |

### By price of the side bet (edge ≥ 5)

| Price | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5-30¢ | 730 | 15.9% | 16.2¢ | 26.4% | -1.7% | -10.6% |
| 30-50¢ | 459 | 41.2% | 38.8¢ | 50.7% | +6.1% | +1.0% |
| 50-70¢ | 352 | 62.2% | 59.5¢ | 70.1% | +4.6% | +1.3% |
| 70-85¢ | 230 | 82.2% | 77.0¢ | 86.0% | +6.7% | +4.3% |
| 85-95¢ | 65 | 81.5% | 87.4¢ | 94.2% | -6.7% | -7.8% |

## Chasing a 90% hit rate

| Rule | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| Any side priced 85-95¢ (no model) | 1127 | 90.0% | 90.3¢ | 86.8% | -0.3% | -1.5% |
| Priced 85-95¢ and model edge ≥ 0 | 363 | 90.4% | 89.9¢ | 93.0% | +0.5% | -0.6% |
| Priced 85-95¢ and model edge ≥ 3 | 168 | 88.1% | 88.8¢ | 93.8% | -0.8% | -1.9% |
| Model ≥ 90% on the side, any price | 666 | 92.5% | 93.0¢ | 94.3% | -0.5% | -1.7% |
| Model ≥ 90% and edge ≥ 5 | 123 | 80.5% | 84.3¢ | 93.4% | -4.6% | -6.1% |

## Parlays of favorites

Each leg = the favored side of a prop, bought at the ask, from different games on the same day. Parlay price = product of leg prices. 4,000 random parlays per row.

| Leg prices | Legs | Hit rate | Parlay price | Win per $1 staked | ROI before fees |
|---|---|---|---|---|---|
| 90-96.0¢ | 1 | 93.4% | 92.6¢ | $0.08 | +0.9% |
| 90-96.0¢ | 2 | 87.5% | 85.8¢ | $0.17 | +2.0% |
| 90-96.0¢ | 3 | 82.3% | 79.5¢ | $0.26 | +3.5% |
| 90-96.0¢ | 4 | 80.0% | 73.7¢ | $0.36 | +8.6% |
| 93-99.0¢ | 1 | 95.6% | 96.0¢ | $0.04 | -0.4% |
| 93-99.0¢ | 2 | 92.1% | 92.0¢ | $0.09 | +0.1% |
| 93-99.0¢ | 3 | 87.6% | 88.2¢ | $0.13 | -0.8% |
| 93-99.0¢ | 4 | 82.5% | 84.6¢ | $0.18 | -2.5% |
| 96-99.5¢ | 1 | 96.6% | 97.6¢ | $0.02 | -0.9% |
| 96-99.5¢ | 2 | 95.1% | 95.1¢ | $0.05 | -0.0% |
| 96-99.5¢ | 3 | 91.9% | 92.8¢ | $0.08 | -1.0% |
| 96-99.5¢ | 4 | 88.2% | 90.4¢ | $0.11 | -2.4% |

## Caveats

- Defense factor uses today's standings (look-ahead). Star status uses current averages.
- No historical injury or weather data, so those adjustments are off here.
- Prices are the hourly candle close, not the exact order book. Real fills can be worse.
- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.
- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.

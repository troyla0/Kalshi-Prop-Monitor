# Backtest

Run 2026-12-14 05:28 PT. Settled star props from the last 14 days, priced at the Kalshi ask about 1h before start.

**4158 props scored** (1335 NFL, 1380 NBA). YES won 37.5% of the time.

## Accuracy (Brier score, lower is better)

- Model: **0.1638**
- Kalshi price (mid): **0.1545**
- Raw hit rate alone: 0.1688

## Calibration: when the model says X%, how often does YES win?

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 808 | 6.3% | 5.7% |
| 10-20 | 652 | 17.0% | 12.5% |
| 20-30 | 524 | 23.9% | 21.7% |
| 30-40 | 445 | 33.7% | 30.2% |
| 40-50 | 340 | 41.8% | 40.9% |
| 50-60 | 334 | 52.7% | 50.1% |
| 60-70 | 289 | 62.6% | 60.2% |
| 70-80 | 327 | 75.5% | 70.4% |
| 80-90 | 269 | 84.0% | 81.1% |
| 90-100 | 170 | 88.8% | 87.9% |
## Current live rules

Model weight 0.33, edge 3-15 pts, one bet per player/stat/game. Split in two halves to show whether results hold up.

| Period | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| All | 548 | 38.0% | 40.0¢ | 44.7% | -5.1% | -9.7% |
| Before 2026-12-07 | 270 | 35.6% | 39.2¢ | 44.0% | -9.3% | -14.0% |
| 2026-12-07 on | 278 | 40.3% | 40.8¢ | 45.4% | -1.2% | -5.7% |

## Old rules (raw model, edge ≥ X, no cap)

| Edge ≥ | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5 pts | 1830 | 40.9% | 40.9¢ | 51.8% | -0.1% | -4.3% |
| 10 pts | 858 | 37.9% | 40.0¢ | 54.9% | -5.3% | -9.8% |
| 15 pts | 315 | 33.0% | 38.1¢ | 57.7% | -13.4% | -18.1% |
| 20 pts | 116 | 29.3% | 34.8¢ | 58.8% | -15.7% | -21.0% |

### By side (edge ≥ 5)

| Side | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| YES | 1314 | 38.1% | 36.2¢ | 47.4% | +5.2% | +0.5% |
| NO | 516 | 47.9% | 52.8¢ | 62.9% | -9.3% | -12.7% |

### By prop (edge ≥ 5)

| Prop | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| KXNBA3PT | 135 | 48.1% | 41.9¢ | 51.4% | +14.9% | +10.6% |
| KXNBAAST | 109 | 45.9% | 43.6¢ | 54.0% | +5.2% | +1.0% |
| KXNBAPTS | 172 | 52.9% | 48.3¢ | 59.1% | +9.5% | +5.9% |
| KXNBAREB | 165 | 41.8% | 48.7¢ | 59.3% | -14.1% | -17.8% |
| KXNFLPASSTDS | 37 | 35.1% | 32.8¢ | 44.0% | +7.0% | +1.8% |
| KXNFLPASSYDS | 72 | 47.2% | 32.5¢ | 44.6% | +45.2% | +40.1% |
| KXNFLREC | 149 | 34.2% | 42.4¢ | 54.4% | -19.3% | -23.5% |
| KXNFLRECYDS | 221 | 46.6% | 43.9¢ | 55.0% | +6.2% | +2.2% |
| KXNFLRSHYDS | 169 | 40.8% | 46.0¢ | 57.3% | -11.2% | -14.9% |
| KXNHLAST | 180 | 35.6% | 34.9¢ | 45.6% | +1.8% | -3.0% |
| KXNHLGOAL | 160 | 30.0% | 30.1¢ | 41.4% | -0.2% | -5.8% |
| KXNHLPTS | 261 | 34.9% | 37.0¢ | 47.2% | -5.7% | -10.3% |

### By price of the side bet (edge ≥ 5)

| Price | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5-30¢ | 728 | 17.0% | 16.0¢ | 26.7% | +6.6% | -2.4% |
| 30-50¢ | 396 | 38.9% | 39.0¢ | 51.1% | -0.4% | -5.5% |
| 50-70¢ | 410 | 60.0% | 59.7¢ | 70.7% | +0.6% | -2.8% |
| 70-85¢ | 241 | 73.9% | 76.7¢ | 86.5% | -3.7% | -6.2% |
| 85-95¢ | 55 | 83.6% | 87.5¢ | 94.4% | -4.4% | -5.6% |

## Chasing a 90% hit rate

| Rule | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| Any side priced 85-95¢ (no model) | 1103 | 89.1% | 90.1¢ | 86.3% | -1.1% | -2.2% |
| Priced 85-95¢ and model edge ≥ 0 | 354 | 87.9% | 89.8¢ | 92.6% | -2.1% | -3.3% |
| Priced 85-95¢ and model edge ≥ 3 | 144 | 86.8% | 88.7¢ | 93.6% | -2.1% | -3.2% |
| Model ≥ 90% on the side, any price | 630 | 91.0% | 92.6¢ | 94.2% | -1.8% | -2.9% |
| Model ≥ 90% and edge ≥ 5 | 123 | 79.7% | 83.2¢ | 93.4% | -4.3% | -6.0% |

## Parlays of favorites

Each leg = the favored side of a prop, bought at the ask, from different games on the same day. Parlay price = product of leg prices. 4,000 random parlays per row.

| Leg prices | Legs | Hit rate | Parlay price | Win per $1 staked | ROI before fees |
|---|---|---|---|---|---|
| 90-96.0¢ | 1 | 91.0% | 92.5¢ | $0.08 | -1.6% |
| 90-96.0¢ | 2 | 78.6% | 85.7¢ | $0.17 | -8.3% |
| 90-96.0¢ | 3 | 70.4% | 79.3¢ | $0.26 | -11.3% |
| 90-96.0¢ | 4 | 69.3% | 73.1¢ | $0.37 | -5.2% |
| 93-99.0¢ | 1 | 94.3% | 96.0¢ | $0.04 | -1.8% |
| 93-99.0¢ | 2 | 89.7% | 91.9¢ | $0.09 | -2.4% |
| 93-99.0¢ | 3 | 85.5% | 88.1¢ | $0.13 | -3.0% |
| 93-99.0¢ | 4 | 85.7% | 84.7¢ | $0.18 | +1.2% |
| 96-99.5¢ | 1 | 95.0% | 97.4¢ | $0.03 | -2.5% |
| 96-99.5¢ | 2 | 93.5% | 94.9¢ | $0.05 | -1.5% |
| 96-99.5¢ | 3 | 89.7% | 92.5¢ | $0.08 | -3.0% |
| 96-99.5¢ | 4 | 87.0% | 90.0¢ | $0.11 | -3.3% |

## Caveats

- Defense factor uses today's standings (look-ahead). Star status uses current averages.
- No historical injury or weather data, so those adjustments are off here.
- Prices are the hourly candle close, not the exact order book. Real fills can be worse.
- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.
- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.

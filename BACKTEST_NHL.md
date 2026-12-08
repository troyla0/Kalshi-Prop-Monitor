# Backtest

Run 2026-12-07 22:55 PT. Settled star props from the last 21 days, priced at the Kalshi ask about 1h before start.

**1448 props scored** (0 NFL, 0 NBA). YES won 27.4% of the time.

## Accuracy (Brier score, lower is better)

- Model: **0.1677**
- Kalshi price (mid): **0.1607**
- Raw hit rate alone: 0.1725

## Calibration: when the model says X%, how often does YES win?

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 399 | 8.0% | 4.7% |
| 10-20 | 276 | 17.8% | 11.1% |
| 20-30 | 212 | 26.9% | 20.9% |
| 30-40 | 158 | 29.1% | 28.1% |
| 40-50 | 132 | 41.7% | 37.4% |
| 50-60 | 115 | 53.9% | 49.4% |
| 60-70 | 90 | 60.0% | 56.7% |
| 70-80 | 55 | 60.0% | 62.5% |
| 80-90 | 10 | 90.0% | 75.4% |
| 90-100 | 1 | 0.0% | 78.5% |
## Current live rules

Model weight 0.33, edge 3-15 pts, one bet per player/stat/game. Split in two halves to show whether results hold up.

| Period | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| All | 228 | 33.8% | 37.6¢ | 42.0% | -10.1% | -15.0% |
| Before 2026-11-28 | 101 | 32.7% | 39.2¢ | 43.6% | -16.6% | -21.4% |
| 2026-11-28 on | 127 | 34.6% | 36.3¢ | 40.8% | -4.6% | -9.5% |

## Old rules (raw model, edge ≥ X, no cap)

| Edge ≥ | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5 pts | 589 | 36.3% | 36.6¢ | 47.1% | -0.7% | -5.4% |
| 10 pts | 272 | 32.0% | 36.8¢ | 51.2% | -13.1% | -18.0% |
| 15 pts | 90 | 32.2% | 35.4¢ | 54.2% | -9.0% | -14.1% |
| 20 pts | 27 | 25.9% | 34.1¢ | 57.2% | -23.9% | -28.9% |

### By side (edge ≥ 5)

| Side | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| YES | 490 | 32.2% | 30.6¢ | 41.2% | +5.5% | -0.0% |
| NO | 99 | 56.6% | 66.4¢ | 76.2% | -14.9% | -17.7% |

### By prop (edge ≥ 5)

| Prop | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| KXNHLAST | 178 | 42.1% | 38.3¢ | 48.9% | +10.1% | +5.7% |
| KXNHLGOAL | 160 | 35.6% | 32.9¢ | 44.4% | +8.3% | +3.1% |
| KXNHLPTS | 251 | 32.7% | 37.8¢ | 47.6% | -13.5% | -18.1% |

### By price of the side bet (edge ≥ 5)

| Price | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5-30¢ | 265 | 19.6% | 15.8¢ | 25.9% | +24.2% | +15.3% |
| 30-50¢ | 132 | 37.9% | 38.3¢ | 49.9% | -1.1% | -6.3% |
| 50-70¢ | 137 | 55.5% | 59.2¢ | 69.9% | -6.3% | -9.6% |
| 70-85¢ | 50 | 64.0% | 75.3¢ | 84.5% | -15.1% | -17.6% |
| 85-95¢ | 5 | 80.0% | 88.4¢ | 95.3% | -9.5% | -10.6% |

## Chasing a 90% hit rate

| Rule | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| Any side priced 85-95¢ (no model) | 374 | 86.4% | 90.9¢ | 85.6% | -5.0% | -6.1% |
| Priced 85-95¢ and model edge ≥ 0 | 71 | 85.9% | 91.5¢ | 93.5% | -6.1% | -7.2% |
| Priced 85-95¢ and model edge ≥ 3 | 15 | 86.7% | 88.9¢ | 93.9% | -2.5% | -3.6% |
| Model ≥ 90% on the side, any price | 200 | 87.5% | 94.8¢ | 94.4% | -7.7% | -8.8% |
| Model ≥ 90% and edge ≥ 5 | 15 | 53.3% | 82.3¢ | 93.6% | -35.2% | -37.0% |

## Parlays of favorites

Each leg = the favored side of a prop, bought at the ask, from different games on the same day. Parlay price = product of leg prices. 4,000 random parlays per row.

| Leg prices | Legs | Hit rate | Parlay price | Win per $1 staked | ROI before fees |
|---|---|---|---|---|---|
| 90-96.0¢ | 1 | 86.9% | 92.6¢ | $0.08 | -6.2% |
| 90-96.0¢ | 2 | 78.3% | 86.0¢ | $0.16 | -9.0% |
| 90-96.0¢ | 3 | 69.2% | 79.5¢ | $0.26 | -13.0% |
| 90-96.0¢ | 4 | 63.1% | 73.5¢ | $0.36 | -14.2% |
| 93-99.0¢ | 1 | 91.2% | 96.0¢ | $0.04 | -5.0% |
| 93-99.0¢ | 2 | 83.7% | 92.1¢ | $0.09 | -9.1% |
| 93-99.0¢ | 3 | 71.5% | 88.6¢ | $0.13 | -19.3% |
| 93-99.0¢ | 4 | 65.4% | 85.0¢ | $0.18 | -23.1% |
| 96-99.5¢ | 1 | 92.5% | 97.5¢ | $0.03 | -5.1% |
| 96-99.5¢ | 2 | 85.3% | 95.1¢ | $0.05 | -10.3% |
| 96-99.5¢ | 3 | 77.0% | 92.8¢ | $0.08 | -17.1% |
| 96-99.5¢ | 4 | 69.0% | 90.4¢ | $0.11 | -23.7% |

## Caveats

- Defense factor uses today's standings (look-ahead). Star status uses current averages.
- No historical injury or weather data, so those adjustments are off here.
- Prices are the hourly candle close, not the exact order book. Real fills can be worse.
- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.
- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.

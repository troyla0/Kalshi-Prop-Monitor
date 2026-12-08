# Backtest

Run 2026-12-07 23:19 PT. Settled star props from the last 21 days, priced at the Kalshi ask about 1h before start.

**4346 props scored** (0 NFL, 0 NBA). YES won 27.6% of the time.

## Accuracy (Brier score, lower is better)

- Model: **0.1615**
- Kalshi price (mid): **0.1582**
- Raw hit rate alone: 0.1646

## Calibration: when the model says X%, how often does YES win?

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 1185 | 6.1% | 4.5% |
| 10-20 | 829 | 15.6% | 11.4% |
| 20-30 | 628 | 25.8% | 21.1% |
| 30-40 | 526 | 37.5% | 29.1% |
| 40-50 | 422 | 43.6% | 38.0% |
| 50-60 | 319 | 53.3% | 48.8% |
| 60-70 | 261 | 64.4% | 55.8% |
| 70-80 | 151 | 68.9% | 63.7% |
| 80-90 | 23 | 65.2% | 74.4% |
| 90-100 | 2 | 0.0% | 79.2% |
## Current live rules

Model weight 0.33, edge 3-15 pts, one bet per player/stat/game. Split in two halves to show whether results hold up.

| Period | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| All | 581 | 40.3% | 37.9¢ | 42.5% | +6.2% | +1.3% |
| Before 2026-11-28 | 270 | 40.7% | 38.2¢ | 42.7% | +6.7% | +1.8% |
| 2026-11-28 on | 311 | 39.9% | 37.7¢ | 42.4% | +5.8% | +0.9% |

## Old rules (raw model, edge ≥ X, no cap)

| Edge ≥ | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5 pts | 1771 | 37.8% | 35.5¢ | 46.1% | +6.3% | +1.5% |
| 10 pts | 802 | 38.4% | 35.4¢ | 50.0% | +8.4% | +3.4% |
| 15 pts | 296 | 39.2% | 34.6¢ | 53.4% | +13.2% | +8.0% |
| 20 pts | 86 | 32.6% | 33.7¢ | 56.7% | -3.3% | -8.7% |

### By side (edge ≥ 5)

| Side | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| YES | 1461 | 34.1% | 29.3¢ | 40.2% | +16.5% | +10.8% |
| NO | 310 | 55.2% | 65.2¢ | 74.3% | -15.4% | -18.3% |

### By prop (edge ≥ 5)

| Prop | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| KXNHLAST | 548 | 41.2% | 37.8¢ | 48.9% | +9.1% | +4.5% |
| KXNHLGOAL | 520 | 34.0% | 30.2¢ | 41.0% | +12.6% | +7.1% |
| KXNHLPTS | 703 | 37.8% | 37.7¢ | 47.7% | +0.3% | -4.3% |

### By price of the side bet (edge ≥ 5)

| Price | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5-30¢ | 821 | 20.0% | 15.7¢ | 26.2% | +26.9% | +17.9% |
| 30-50¢ | 442 | 42.5% | 38.8¢ | 50.2% | +9.7% | +4.6% |
| 50-70¢ | 358 | 60.1% | 59.8¢ | 70.6% | +0.5% | -2.9% |
| 70-85¢ | 137 | 66.4% | 75.5¢ | 84.0% | -12.1% | -14.6% |
| 85-95¢ | 13 | 84.6% | 87.6¢ | 94.9% | -3.4% | -4.6% |

## Chasing a 90% hit rate

| Rule | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| Any side priced 85-95¢ (no model) | 1082 | 87.5% | 90.9¢ | 85.6% | -3.8% | -4.9% |
| Priced 85-95¢ and model edge ≥ 0 | 221 | 89.1% | 90.8¢ | 93.0% | -1.9% | -3.0% |
| Priced 85-95¢ and model edge ≥ 3 | 59 | 89.8% | 89.2¢ | 93.7% | +0.8% | -0.4% |
| Model ≥ 90% on the side, any price | 566 | 91.3% | 95.2¢ | 94.2% | -4.0% | -5.1% |
| Model ≥ 90% and edge ≥ 5 | 28 | 60.7% | 82.8¢ | 93.3% | -26.6% | -28.3% |

## Parlays of favorites

Each leg = the favored side of a prop, bought at the ask, from different games on the same day. Parlay price = product of leg prices. 4,000 random parlays per row.

| Leg prices | Legs | Hit rate | Parlay price | Win per $1 staked | ROI before fees |
|---|---|---|---|---|---|
| 90-96.0¢ | 1 | 90.7% | 92.9¢ | $0.08 | -2.4% |
| 90-96.0¢ | 2 | 82.9% | 86.3¢ | $0.16 | -3.9% |
| 90-96.0¢ | 3 | 74.8% | 80.2¢ | $0.25 | -6.7% |
| 90-96.0¢ | 4 | 67.9% | 74.3¢ | $0.35 | -8.7% |
| 93-99.0¢ | 1 | 93.4% | 96.0¢ | $0.04 | -2.7% |
| 93-99.0¢ | 2 | 90.3% | 92.1¢ | $0.09 | -1.9% |
| 93-99.0¢ | 3 | 83.9% | 88.4¢ | $0.13 | -5.1% |
| 93-99.0¢ | 4 | 79.6% | 84.8¢ | $0.18 | -6.2% |
| 96-99.5¢ | 1 | 94.4% | 97.5¢ | $0.03 | -3.2% |
| 96-99.5¢ | 2 | 90.5% | 95.0¢ | $0.05 | -4.7% |
| 96-99.5¢ | 3 | 86.1% | 92.8¢ | $0.08 | -7.2% |
| 96-99.5¢ | 4 | 82.0% | 90.3¢ | $0.11 | -9.1% |

## Caveats

- Defense factor uses today's standings (look-ahead). Star status uses current averages.
- No historical injury or weather data, so those adjustments are off here.
- Prices are the hourly candle close, not the exact order book. Real fills can be worse.
- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.
- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.

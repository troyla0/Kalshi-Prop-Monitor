# Backtest

Run 2026-12-07 23:13 PT. Settled star props from the last 14 days, priced at the Kalshi ask about 1h before start.

**2519 props scored** (2519 NFL, 0 NBA). YES won 38.3% of the time.

## Accuracy (Brier score, lower is better)

- Model: **0.1767**
- Kalshi price (mid): **0.1657**
- Raw hit rate alone: 0.1858

## Calibration: when the model says X%, how often does YES win?

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 571 | 11.9% | 7.1% |
| 10-20 | 420 | 16.2% | 13.2% |
| 20-30 | 260 | 26.9% | 21.5% |
| 30-40 | 246 | 34.1% | 30.3% |
| 40-50 | 219 | 48.4% | 42.1% |
| 50-60 | 194 | 60.3% | 50.8% |
| 60-70 | 194 | 67.5% | 60.8% |
| 70-80 | 187 | 74.9% | 71.1% |
| 80-90 | 169 | 79.9% | 79.1% |
| 90-100 | 59 | 76.3% | 84.3% |
## Current live rules

Model weight 0.33, edge 3-15 pts, one bet per player/stat/game. Split in two halves to show whether results hold up.

| Period | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| All | 165 | 38.8% | 39.8¢ | 45.3% | -2.5% | -7.1% |
| Before 2026-11-30 | 83 | 44.6% | 40.8¢ | 46.4% | +9.2% | +4.8% |
| 2026-11-30 on | 82 | 32.9% | 38.7¢ | 44.2% | -15.0% | -19.7% |

## Old rules (raw model, edge ≥ X, no cap)

| Edge ≥ | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5 pts | 1170 | 42.4% | 42.1¢ | 54.0% | +0.6% | -3.5% |
| 10 pts | 604 | 40.4% | 40.0¢ | 56.1% | +1.0% | -3.4% |
| 15 pts | 301 | 34.6% | 37.0¢ | 56.9% | -6.7% | -11.5% |
| 20 pts | 120 | 23.3% | 35.0¢ | 58.5% | -33.3% | -38.5% |

### By side (edge ≥ 5)

| Side | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| YES | 759 | 39.8% | 35.5¢ | 47.8% | +12.2% | +7.5% |
| NO | 411 | 47.2% | 54.5¢ | 65.4% | -13.4% | -16.6% |

### By prop (edge ≥ 5)

| Prop | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| KXNFLPASSTDS | 62 | 24.2% | 33.3¢ | 45.3% | -27.3% | -32.1% |
| KXNFLPASSYDS | 146 | 45.9% | 37.5¢ | 50.8% | +22.5% | +18.0% |
| KXNFLREC | 273 | 39.2% | 44.1¢ | 56.0% | -11.1% | -15.0% |
| KXNFLRECYDS | 411 | 47.7% | 41.0¢ | 52.3% | +16.3% | +12.1% |
| KXNFLRSHYDS | 278 | 39.9% | 46.4¢ | 58.0% | -13.9% | -17.6% |

### By price of the side bet (edge ≥ 5)

| Price | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5-30¢ | 455 | 18.9% | 16.1¢ | 28.0% | +17.6% | +8.8% |
| 30-50¢ | 258 | 42.2% | 39.3¢ | 52.7% | +7.6% | +2.5% |
| 50-70¢ | 224 | 58.9% | 59.4¢ | 71.6% | -0.8% | -4.1% |
| 70-85¢ | 172 | 68.6% | 77.0¢ | 87.2% | -10.9% | -13.3% |
| 85-95¢ | 61 | 83.6% | 87.2¢ | 94.7% | -4.2% | -5.3% |

## Chasing a 90% hit rate

| Rule | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| Any side priced 85-95¢ (no model) | 664 | 86.7% | 90.3¢ | 86.8% | -3.9% | -5.0% |
| Priced 85-95¢ and model edge ≥ 0 | 267 | 83.5% | 90.0¢ | 93.4% | -7.2% | -8.3% |
| Priced 85-95¢ and model edge ≥ 3 | 122 | 84.4% | 88.4¢ | 94.0% | -4.4% | -5.6% |
| Model ≥ 90% on the side, any price | 421 | 84.6% | 91.4¢ | 94.5% | -7.5% | -8.7% |
| Model ≥ 90% and edge ≥ 5 | 115 | 78.3% | 83.2¢ | 93.9% | -5.9% | -7.6% |

## Parlays of favorites

Each leg = the favored side of a prop, bought at the ask, from different games on the same day. Parlay price = product of leg prices. 4,000 random parlays per row.

| Leg prices | Legs | Hit rate | Parlay price | Win per $1 staked | ROI before fees |
|---|---|---|---|---|---|
| 90-96.0¢ | 1 | 88.5% | 92.7¢ | $0.08 | -4.6% |
| 90-96.0¢ | 2 | 79.5% | 85.9¢ | $0.16 | -7.6% |
| 90-96.0¢ | 3 | 71.7% | 79.8¢ | $0.25 | -10.2% |
| 90-96.0¢ | 4 | 62.1% | 74.0¢ | $0.35 | -16.1% |
| 93-99.0¢ | 1 | 92.2% | 96.0¢ | $0.04 | -3.9% |
| 93-99.0¢ | 2 | 84.8% | 92.2¢ | $0.08 | -8.0% |
| 93-99.0¢ | 3 | 79.8% | 88.7¢ | $0.13 | -10.0% |
| 93-99.0¢ | 4 | 77.3% | 85.3¢ | $0.17 | -9.4% |
| 96-99.5¢ | 1 | 93.3% | 97.5¢ | $0.03 | -4.3% |
| 96-99.5¢ | 2 | 88.7% | 95.3¢ | $0.05 | -6.9% |
| 96-99.5¢ | 3 | 83.4% | 93.0¢ | $0.08 | -10.3% |
| 96-99.5¢ | 4 | 85.2% | 90.7¢ | $0.10 | -6.0% |

## Caveats

- Defense factor uses today's standings (look-ahead). Star status uses current averages.
- No historical injury or weather data, so those adjustments are off here.
- Prices are the hourly candle close, not the exact order book. Real fills can be worse.
- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.
- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.

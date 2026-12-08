# Backtest

Run 2026-12-07 22:23 PT. Settled star props from the last 14 days, priced at the Kalshi ask about 1h before start.

**2713 props scored** (1316 NFL, 1397 NBA). YES won 41.7% of the time.

## Accuracy (Brier score, lower is better)

- Model: **0.1603**
- Kalshi price (mid): **0.1538**
- Raw hit rate alone: 0.1680

## Calibration: when the model says X%, how often does YES win?

| Model YES % | Props | Actual YES % | Kalshi mid % |
|---|---|---|---|
| 0-10 | 461 | 8.7% | 7.4% |
| 10-20 | 407 | 12.3% | 14.2% |
| 20-30 | 261 | 23.8% | 22.6% |
| 30-40 | 271 | 29.2% | 31.1% |
| 40-50 | 222 | 45.0% | 42.1% |
| 50-60 | 216 | 55.1% | 52.0% |
| 60-70 | 214 | 63.6% | 61.6% |
| 70-80 | 254 | 76.0% | 71.4% |
| 80-90 | 241 | 83.4% | 81.5% |
| 90-100 | 166 | 90.4% | 87.3% |
## Current live rules

Model weight 0.33, edge 3-15 pts, one bet per player/stat/game. Split in two halves to show whether results hold up.

| Period | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| All | 302 | 45.7% | 43.3¢ | 48.3% | +5.5% | +1.3% |
| Before 2026-12-01 | 145 | 49.0% | 42.2¢ | 47.3% | +16.0% | +11.7% |
| 2026-12-01 on | 157 | 42.7% | 44.3¢ | 49.2% | -3.7% | -7.9% |

## Old rules (raw model, edge ≥ X, no cap)

| Edge ≥ | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5 pts | 1164 | 47.1% | 45.4¢ | 56.6% | +3.6% | -0.2% |
| 10 pts | 535 | 44.3% | 43.9¢ | 59.7% | +1.0% | -3.1% |
| 15 pts | 243 | 37.0% | 37.9¢ | 58.0% | -2.2% | -6.9% |
| 20 pts | 100 | 27.0% | 35.3¢ | 59.5% | -23.5% | -28.6% |

### By side (edge ≥ 5)

| Side | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| YES | 757 | 44.3% | 42.2¢ | 53.9% | +4.9% | +0.8% |
| NO | 407 | 52.3% | 51.5¢ | 61.5% | +1.6% | -1.8% |

### By prop (edge ≥ 5)

| Prop | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| KXNBA3PT | 114 | 44.7% | 46.2¢ | 56.2% | -3.2% | -7.0% |
| KXNBAAST | 108 | 42.6% | 44.6¢ | 54.6% | -4.5% | -8.5% |
| KXNBAPTS | 166 | 53.6% | 47.2¢ | 58.9% | +13.6% | +9.9% |
| KXNBAREB | 159 | 56.0% | 51.5¢ | 61.2% | +8.7% | +5.3% |
| KXNFLPASSTDS | 30 | 33.3% | 38.5¢ | 52.1% | -13.3% | -17.7% |
| KXNFLPASSYDS | 72 | 44.4% | 38.6¢ | 51.0% | +15.3% | +10.8% |
| KXNFLREC | 149 | 42.3% | 45.4¢ | 57.1% | -6.8% | -10.6% |
| KXNFLRECYDS | 220 | 47.7% | 41.8¢ | 53.0% | +14.3% | +10.1% |
| KXNFLRSHYDS | 146 | 43.2% | 47.3¢ | 59.2% | -8.8% | -12.5% |

### By price of the side bet (edge ≥ 5)

| Price | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| 5-30¢ | 390 | 17.9% | 17.1¢ | 28.6% | +4.7% | -3.8% |
| 30-50¢ | 253 | 43.1% | 39.2¢ | 51.6% | +10.0% | +4.9% |
| 50-70¢ | 253 | 60.9% | 59.0¢ | 70.5% | +3.1% | -0.3% |
| 70-85¢ | 201 | 77.1% | 77.2¢ | 87.1% | -0.1% | -2.5% |
| 85-95¢ | 67 | 89.6% | 87.3¢ | 94.3% | +2.6% | +1.5% |

## Chasing a 90% hit rate

| Rule | Bets | Hit rate | Avg price | Model said | ROI | ROI after fees |
|---|---|---|---|---|---|---|
| Any side priced 85-95¢ (no model) | 754 | 89.4% | 89.8¢ | 87.1% | -0.5% | -1.6% |
| Priced 85-95¢ and model edge ≥ 0 | 308 | 89.9% | 89.6¢ | 92.8% | +0.4% | -0.7% |
| Priced 85-95¢ and model edge ≥ 3 | 142 | 89.4% | 88.3¢ | 93.7% | +1.3% | +0.2% |
| Model ≥ 90% on the side, any price | 460 | 90.2% | 90.8¢ | 94.2% | -0.7% | -1.9% |
| Model ≥ 90% and edge ≥ 5 | 139 | 85.6% | 83.6¢ | 93.5% | +2.5% | +0.8% |

## Caveats

- Defense factor uses today's standings (look-ahead). Star status uses current averages.
- No historical injury or weather data, so those adjustments are off here.
- Prices are the hourly candle close, not the exact order book. Real fills can be worse.
- Fee estimate uses Kalshi's taker formula (7% × price × (1 − price)), rounded up per contract.
- Bets on the same player and game are correlated, so the effective sample is smaller than the bet count.

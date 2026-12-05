# 1h slower Spot hypotheses, predeclared
- Eight common Binance USDT coins; keep 1h candles August 2025 through Dec 3, 2026. Warm-up August 2025. Development Sep 2025–Mar 2026; check Apr–Jun 2026; frozen tests Jul–Sep and Oct–Dec 3 2026. These dates are excluded from selection in this experiment, not necessarily unseen in prior unrelated work.
- Balance 1,000, 50 USDT per entry, max three simultaneously for 48h systems; all use paper execution only. Base 10bp fee and 5bp slippage per side, 10bp round-trip spread proxy; stress 10/10 per side and 20 spread. Fill no sooner than following hourly open; stop first for ambiguous candles, adverse price gaps use observed open. 48h methods use the same max(2 ATR, 1% price) exit spacing and 1.8× reward distance; hold <=48 hours.
- 1h reference ports existing 95-point entry function, not the live 5m engine. A: new 24h close breakout in BTC and pair uptrend; B: same regime, close recrosses 20h EMA after below-average price and RSI below 48. C: weekly top-two 7d relative returns positive, above pair mean and BTC trend, with a 7-day holding window and 4 ATR emergency stop; isolate as different system. Cash is zero-reference.
- Only advance to isolated forward simulation if both frozen test halves have positive net P&L, >=60 total / >=15 per half (weekly >=24 total / >=8 per half), each has max drawdown <=5%, combination passes stressed costs in each half, total 5th-percentile seven-day block resampling estimate >0, and largest pair contributes <=50% of gross pair gains. No tuning on either frozen test half. No real/live paper account mutations.

## Reproduce
Run from the repository root with NumPy and pandas installed in a research environment. The helper uses the [Binance public API](https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints#klinecandlestick-data) and no credentials:
```sh
python research/paper_hourly/fetch.py
python research/paper_hourly/benchmark.py
python -m unittest discover -s research/paper_hourly -v
```
An existing set of normalized CSV files can instead be provided with `--market DIR`, and the destination with `--output FILE`. The CSV header is `t,o,h,l,c,v` with epoch milliseconds and UTC open times. The backtest rejects missing or duplicate hours. Daily-block uncertainty is descriptive, not an assertion about future return.

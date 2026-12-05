# Paper entry comparison (rules frozen before results)
- Binance public 5m spot OHLCV. BTCUSDT ETHUSDT SOLUSDT BNBUSDT XRPUSDT DOGEUSDT ADAUSDT LINKUSDT.
- 2026-09-01 through 2026-10-31 development; Nov 1–30 not used for tuning or selection; Dec 1–4 descriptive recent check only. Data before Sep 1 only warms indicators.
- Current engine 5m score 95 actual evaluator versus two predeclared long-only alternatives: trend EMA pullback recovery; breakout with one-hour excess return versus BTC. All use next-open execution, same capital, exit geometry, time limit and cost model. Portfolio runs are flat and refunded at each split by barring entries too near the end, not by leaking a later price.
- Costs: 10 basis points per side fee, 5 per side slippage, 10 full bid–ask spread. Stress: 10 fee, 10 slippage per side, and 20 full spread. No depth, ticks, real-time scan lag, partial fills or orders.
- Promotion gate (to forward shadow only): net positive development and holdout, >=75 holdout trades, positive holdout at stressed costs, indicative two-day block bootstrap 5th percentile >0; drawdown <=5% and no single pair contributes >50% of gross positive pair-level P&L. No production rule changes here. Eight-symbol findings do not validate the entire universe.

## Reproduce from the server branch checkout
Install NumPy and pandas in an isolated research environment. These dependencies are not used by the running bot.

```sh
python research/paper_entry/fetch.py
python research/paper_entry/backtest.py
python -m unittest discover -s research/paper_entry
```

The fetcher makes bounded public kline requests, caches each window, and stops requests on a rate limit. A complete working dataset is required before any comparison. It rejects gaps, conflicting duplicates, invalid candles and inconsistent dates. Output is aggregate and stored under `.paper-entry-data` by default (set `PAPER_ENTRY_DATA` to override).

The existing entry score is recomputed with the deployed indicator function. The replay is not the running scanner: it sees every symbol at the same interval, uses a bar open as a proxy for the next decision-time quote, and uses stop-first inside ambiguous bars. It does not reproduce order-book depth or actual quote timing, and does not estimate future performance. A candidate only qualifies for isolated forward evaluation, never automatic promotion.

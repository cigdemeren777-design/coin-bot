# Four-hour market-regime test (frozen before outcomes)

Eight familiar and eight separate Binance Spot pairs. UTC 4h candles constructed from four validated 1h candles (08/2025 warm-up to 12/03/2026). Signals from completed four-hour bars only; fills never before the following hour opens. Benchmark: no exposure, the existing 5m model from PR #73 on matching original pairs and calendar months, and a 4h control without BTC's market filter. This is retrospective and previously evaluated months are not a fresh forward holdout for the overall project.

Test rule: on a new closing 20-bar high, require pair close > 42-period EMA > 126-period EMA and BTC close > 42 EMA > 126 EMA with its 42 EMA above the value 6 bars ago. If there is no suitable trend, no entries. Exit if the pair closes below the fast EMA or the BTC regime no longer holds, triggered at the next open. Existing positions have an emergency stop with 3 ATR or 1.5% initial spacing, ratcheted upward using only previous completed closes. Ten-day max duration. Matched control omits BTC entry/exit only. Three max positions (same as prior hourly prototype), 50 USDT per entry, 1,000 initial cash, no leverage, fees/spread/slippage identical to preceding tests. Price-gap simulation uses the current opening bid if the stop was skipped; forced exits at the final opening price prevent taking a future bar from the next period.

Development September 2025 through March 2026 (descriptive only); validation April–June 2026; frozen history checks July–September, October through December 3, 2026 on both baskets. Sep–Oct and November head-to-head on the familiar set covers precisely the same range as the 5m comparison. Historical promotion gate to a separate prospective virtual run: each basket positive after stressed costs in each frozen window, >=50 total and 10 per window in each basket, <=5% mark-to-market drawdown per window. No promotion based on a historical result, no real orders.

## Run
With the data downloaded by `fetch.py` for both baskets (see COST_GATE_PLAN.md):
```sh
python research/paper_hourly/four_hour.py --original .paper-hourly-data/original --external .paper-hourly-data/external --output .paper-hourly-data/four-hour.json
python -m unittest discover -s research/paper_hourly -v
```
Chronological signal availability, regime exit and gap behavior are covered by tests. The additional same-cap comparison uses ten positions for both the prior 5m benchmark and the 4h variant on the original basket. It does not establish equal market exposure or reproduce live bid/ask, depth or scanner delays.

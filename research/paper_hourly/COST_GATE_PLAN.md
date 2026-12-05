# Cost gating research, frozen before evaluation
- Compare the hourly channel strategy in PR #74 to two entry gates: (A) ATR/price at least 0.60%, or 1.5× assumed 40bp base round-trip cost; (B) train a simple ridge regression on four entry-known features (ATR/price, breakout depth / ATR, BTC 24h return, trailing hourly relative volume). Require predicted same-path gross >0.70%, against 60bp stressed costs and a 10bp buffer.
- Ridge alpha 16, use development observations 2025-09-01 through 2026-03-31; drop labels whose 48h trade window crosses the boundary. Scale/clip using only training values. No retraining during later checks. Stop/target, 48h max, book, cost and capacity identical to the parent hourly benchmark. Trading only in a sandboxed historical simulation.
- Original eight-pair checks use July–September and October–Dec 3, 2026; their unfiltered results were already inspected, so not fresh final validation. External historical check on non-overlapping fit-excluded pairs LTC, DOT, BCH, AVAX, TRX, UNI, XLM, NEAR; BTC is a common market filter but never a traded pair in the new basket.
- To qualify for prospective paper validation: positive net and positive stress net in all four basket × period checks, each basket >=60 trades across two periods and >=15 per half. Also demand max DD <=5% in all four. This is a screen, not a claim of real prospective performance. No production action. Costs are modeled and not an estimate of current per-pair spread.

## Reproduce
```sh
python research/paper_hourly/fetch.py --market .paper-hourly-data/original
python research/paper_hourly/fetch.py --external-basket --market .paper-hourly-data/external
python research/paper_hourly/cost_gate.py --original .paper-hourly-data/original --external .paper-hourly-data/external --output .paper-hourly-data/cost-gates.json
python -m unittest discover -s research/paper_hourly -v
```
BTC is used as a market filter in both baskets; no added symbol was used in fitting. The public-candle export has no order-book quotes. Neither ATR nor prediction is evidence of a real fill. The old basket is a retrospective check only.

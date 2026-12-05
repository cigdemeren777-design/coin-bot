# Four-hour trend: less trading, no qualified return
Sixteen distinct USDT pairs in two baskets, 188,160 validated hourly candles (47,040 complete four-hour bars; BTC is a shared market reference and only tradable in the original basket).

| Basket / four-hour rule | July–September trades / net | Oct–Dec 3 trades / net | July–September stressed net | Oct–Dec 3 stressed net |
|---|---:|---:|---:|---:|
| Original / BTC regime | 27 / -0.09 | 3 / -4.94 | -2.73 | -5.16 |
| Original / no market filter | 39 / +13.91 | 4 / -5.45 | +10.39 | -5.76 |
| Separate / BTC regime | 24 / +34.81 | 4 / -5.76 | +32.25 | -6.14 |
| Separate / no market filter | 32 / +43.79 | 7 / -17.20 | +39.26 | -17.82 |

All profit/loss values are simulated net USDT, starting from 1,000 each period. The filtered four-hour method had late-period losses on both baskets and insufficient trades for review.

## Same dates and ten-position limits (original eight pairs)
| Date window | Existing 5m replay (PR #73) | 4h BTC-filtered replay | Cash |
|---|---:|---:|---:|
| Sep–Oct 2026 | 302 trades / -64.45 | 25 / -16.39 | 0.00 |
| November 2026 | 108 trades / -24.43 | 0 / 0.00 | 0.00 |

The four-hour rule reduced losses in this comparison by largely staying out; this does not prove it adds return. Holdout periods had been viewed for unrelated strategies before this experiment and are not a new forward trial. Gate failed on returns and execution count; no account, trading, or deployment changes. Fourteen research tests passed, including five targeted four-hour regressions.

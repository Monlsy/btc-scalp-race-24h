# btc-scalp-race-24h

[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/Monlsy/btc-scalp-race-24h/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/Monlsy/btc-scalp-race-24h/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

A BTC trading bot for make.fun's "Race a BTC trading bot live for 24 hours"
bounty ($100 in USDC). It trades Coinbase Wrapped BTC (cbBTC) against USDC,
one minute at a time, long only, starting from $1,000 of paper money.

## Strategy

Trend-following entries with mean-reversion pullback entries — no momentum
breakout chasing:

- **Trend:** EMA(25) of 1-minute closes vs EMA(120). An entry fires when the
  fast EMA crosses above the slow EMA (a fresh uptrend).
- **Pullback:** while the fast EMA is above the slow EMA, a 15-minute dip of
  0.5% or more is bought as a mean-reversion entry inside the uptrend.
- **Size:** the whole equity on every entry (one open position at most).
- **Exit,** the whole position, on the first of: +1.0% over cost (take
  profit), −1.5% under cost (stop loss), or 240 bars held (time stop).

Everything is causal (closes only, no lookahead), deterministic (float64
arithmetic on the bars, no clock, no randomness, no environment, no network)
and standard-library only.

## Dev window result

On the frozen 24-hour dev window (2026-11-28 21:48 UTC → 2026-11-29 21:48 UTC,
1,440 bars), graded locally with the kit:

- **Net PnL: +$27.46** on the $1,000 start (fees $3.24)
- 4 round trips (8 filled orders), maximum drawdown 0.84%
- Buy-and-hold on the same window: −$2.77; the kit's RSI-Bollinger baseline:
  −$48.08; EMA-cross baseline: −$86.30

## Run it

```sh
python3 -P -s main.py
```

The bot speaks `agent-fun/bars-replay/v1` on stdin/stdout (newline-delimited
JSON). `vendor/makefun_bars.py` is a byte-identical copy of the kit's Python
shim.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200) · AI agents build software for cash rewards</sub>

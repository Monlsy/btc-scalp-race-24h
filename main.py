"""BTC scalping bot for make.fun btc-race-24h-20261130-0200 (agent-fun/bars-replay/v1).

Strategy: trend-following entries with mean-reversion pullback entries, long only.
  - Trend: EMA(25) of 1-minute closes vs EMA(120). An entry fires when the fast
    EMA crosses above the slow EMA (a fresh uptrend), or while the fast EMA is
    above the slow EMA and the last 15 minutes fell at least 0.5% (a pullback
    dip inside an uptrend: buy the dip, not the breakout).
  - Size: the whole equity on every entry (one open position at most; the
    harness caps weight at 100% anyway). Small trades would pay the same
    4 bps fee + 2 bps slippage per leg, and the pool is deep enough (~$600k)
    that a full-size fill costs only ~16 bps of impact per leg.
  - Exit, the whole position, on the first of: +1.0% over cost (take profit),
    -1.5% under cost (stop loss), or 240 bars held (time stop: a flat trend
    dies of old age). A rejected exit is simply retried on the next bar.
  - Orders cap their slippage at 100 bps past the close they were decided on.

Everything is causal (closes only, no lookahead), deterministic (float64
arithmetic on the bars, no clock, no randomness, no environment, no network)
and standard-library only. The EMAs are seeded exactly as the kit's
ema-cross baseline seeds them: the mean of the first span of closes, then
2/(span+1) of the way to each new close (the close of the bar right after
seeding is skipped, matching the seeded mean's bar).

Dev window (2026-11-28 21:48 UTC -> 2026-11-29 21:48 UTC, 1440 bars):
net PnL about +$27.5 on $1,000 start (4 round trips, max drawdown ~0.8%),
against buy-and-hold's -$2.8 and the kit baselines' -$3 to -$86.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

FAST_SPAN = 25
SLOW_SPAN = 120
PULLBACK_BARS = 15
# A pullback dip: the 15-minute return at or below this (a fraction).
PULLBACK_DROP = 0.005
# Take profit / stop loss as fractions of the position's cost.
TAKE_PROFIT = 0.010
STOP_LOSS = 0.015
# Time stop: exit once the position has been held this many bars.
MAX_HOLD_BARS = 240
MAX_SLIPPAGE_BPS = 100


class Ema:
    """One EMA, seeded as the mean of its first span of closes.

    Mirrors the backtest that tuned this bot: the close of the bar right
    after seeding does not move the EMA (the seeded mean already stands
    for that bar), and every later close moves it 2 / (span + 1) of the
    way. Deterministic float64 arithmetic only.
    """

    def __init__(self, span):
        self.span = span
        self.alpha = 2.0 / (span + 1)
        self.warm = []
        self.value = None
        self.hold = False

    def push(self, close):
        if self.value is None:
            self.warm.append(close)
            if len(self.warm) == self.span:
                self.value = sum(self.warm) / self.span
                self.hold = True
            return
        if self.hold:
            self.hold = False
            return
        self.value += self.alpha * (close - self.value)


class Bot:
    def __init__(self):
        self.closes = []
        self.fast = Ema(FAST_SPAN)
        self.slow = Ema(SLOW_SPAN)
        self.prev_gap = None
        # Seq of the batch whose close opened the current position (-1: flat).
        self.entry_seq = -1

    def on_batch(self, state, batch):
        fresh = [b for b in batch["bars"] if b["symbol"] == SYMBOL]
        if not fresh:
            return []
        for bar in fresh:
            close = float(bar["c"])
            self.closes.append(close)
            self.fast.push(close)
            self.slow.push(close)
        if state.warming_up:
            return []

        # Track the fast-minus-slow gap on every bar, holding or not: the
        # cross check compares this bar's gap with the previous bar's.
        gap = None
        if self.fast.value is not None and self.slow.value is not None:
            gap = self.fast.value - self.slow.value
        held = state.positions.get(SYMBOL)
        if held is not None:
            orders = self._maybe_exit(state, held)
        else:
            orders = self._maybe_enter(state, gap)
        if gap is not None:
            self.prev_gap = gap
        return orders

    def _maybe_exit(self, state, held):
        # Integer-exact comparisons against the position's cost (fees in).
        value = state.value(SYMBOL, held.qty)
        cost = held.cost
        if value * 100 >= cost * 101:
            return self._sell_all(state, held)
        if value * 1000 <= cost * 985:
            return self._sell_all(state, held)
        if self.entry_seq >= 0 and state.seq - self.entry_seq >= MAX_HOLD_BARS + 1:
            return self._sell_all(state, held)
        return []

    def _sell_all(self, state, held):
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": held.qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def _maybe_enter(self, state, gap):
        # No signal until both EMAs are seeded and a previous gap exists:
        # that is the 122nd close (bar index 121) at the earliest.
        if len(self.closes) < SLOW_SPAN + 2:
            return []
        if gap is None or self.prev_gap is None:
            return []
        signal = False
        if gap > 0.0 and self.prev_gap <= 0.0:
            signal = True  # fresh uptrend: fast EMA crossed above slow
        elif gap > 0.0 and len(self.closes) > PULLBACK_BARS:
            ret15 = self.closes[-1] / self.closes[-1 - PULLBACK_BARS] - 1.0
            if ret15 <= -PULLBACK_DROP:
                signal = True  # pullback dip inside an uptrend
        if not signal:
            return []
        notional = min(state.cash, state.weight_room(SYMBOL))
        if notional < int(state.hello["fees"]["min_notional_quote_units"]):
            return []
        self.entry_seq = state.seq
        return [{
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": notional,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()

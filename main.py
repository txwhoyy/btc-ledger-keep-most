#!/usr/bin/env python3
"""BTC Ledger bot: conservative trend-following of ETH/SOL/RAY quoted in BTC.

Original strategy, deliberately generic (no fitting to any dataset):
  * Per asset, EMA(8) vs EMA(32) on 15-minute closes (price in pBTC).
  * Buy 25% of total holdings only when the fast EMA is clearly above the
    slow EMA *and* 16-candle (4h) momentum exceeds +0.4%, enough to have a
    chance of clearing the 0.3% x 2 round-trip fee.
  * Sell the whole position when the trend flips (fast < slow), price
    falls 1.5% below the recorded fill price (hard stop), or — once the
    position has been in profit — price falls more than 2.0% below the
    highest close seen since entry (trailing stop, locking in gains
    instead of riding a reversal back to the hard stop).
  * At most two assets held at once; an 8-candle cooldown after each sell
    avoids whipsaw re-entries.
  * Orders fill at the next candle's open only if that candle is exactly
    t + 15 minutes; pending orders are tracked and dropped on a gap.
  * Eligibility guard: if no trade has filled after ~2/3 of the window,
    take one small 20% position and close it a few candles later, so the
    entry always has at least one filled trade.
Score is final BTC x (1 - worst drawdown), so capital preservation beats
activity: when in doubt, hold BTC.
"""
import json
import sys

STEP_MS = 15 * 60 * 1000
FAST, SLOW, MOM = 8, 32, 16
MOM_MIN = 0.004          # +0.4% over 16 candles
EMA_GAP = 0.001          # fast must exceed slow by 0.1%
STOP = 0.015             # -1.5% from fill price
TRAIL = 0.020            # -2.0% from peak close since entry (if in profit)
BUY_PCT = 25
MAX_POSITIONS = 2
COOLDOWN = 8             # candles after a sell before re-buying same asset
MIN_HOLD = 2             # candles before a trend-flip exit (stop ignores)
FORCE_AFTER = 192        # per-asset candles with no trade -> eligibility buy
FORCE_HOLD = 8           # candles to keep the forced position


class Asset:
    __slots__ = ("closes", "ema_f", "ema_s", "holding", "pending",
                 "pending_t", "entry", "peak", "held", "cooldown", "forced")

    def __init__(self):
        self.closes = []
        self.ema_f = None
        self.ema_s = None
        self.holding = False
        self.pending = None        # "buy" | "sell" | None
        self.pending_t = None
        self.entry = None
        self.peak = None           # highest close since entry (trailing stop)
        self.held = 0
        self.cooldown = 0
        self.forced = False


def main():
    assets = {}
    traded = False  # any filled trade so far
    out = sys.stdout
    for line in sys.stdin:
        action = {"action": "hold"}
        try:
            msg = json.loads(line)
            name = msg["asset"]
            t = int(msg["t"])
            open_p = float(msg["open"])
            close_p = float(msg["close"])
            if not (open_p > 0 and close_p > 0):
                raise ValueError("bad price")
        except Exception:
            out.write(json.dumps(action) + "\n")
            out.flush()
            continue

        st = assets.get(name)
        if st is None:
            st = assets[name] = Asset()

        # Resolve a pending order: it fills at this candle's open only if
        # this candle is exactly one step after the order was placed.
        if st.pending is not None:
            if t == st.pending_t + STEP_MS:
                traded = True
                if st.pending == "buy":
                    st.holding = True
                    st.entry = open_p
                    st.peak = open_p
                    st.held = 0
                else:
                    st.holding = False
                    st.entry = None
                    st.peak = None
                    st.forced = False
                    st.cooldown = COOLDOWN
            st.pending = None
            st.pending_t = None

        # Update indicators with this close.
        st.closes.append(close_p)
        if len(st.closes) > SLOW + MOM + 8:
            del st.closes[: len(st.closes) - (SLOW + MOM + 8)]
        kf = 2.0 / (FAST + 1)
        ks = 2.0 / (SLOW + 1)
        st.ema_f = close_p if st.ema_f is None else st.ema_f + kf * (close_p - st.ema_f)
        st.ema_s = close_p if st.ema_s is None else st.ema_s + ks * (close_p - st.ema_s)
        if st.holding:
            st.held += 1
            if st.peak is None or close_p > st.peak:
                st.peak = close_p
        if st.cooldown > 0:
            st.cooldown -= 1

        n = len(st.closes)
        positions = sum(1 for a in assets.values() if a.holding or a.pending == "buy")

        if st.holding and st.pending is None:
            stop_hit = st.entry is not None and close_p < st.entry * (1.0 - STOP)
            trail_hit = (
                st.entry is not None and st.peak is not None
                and st.peak > st.entry
                and close_p < st.peak * (1.0 - TRAIL)
            )
            trend_flip = st.ema_f < st.ema_s and st.held >= MIN_HOLD
            forced_done = st.forced and st.held >= FORCE_HOLD
            if stop_hit or trail_hit or trend_flip or forced_done:
                action = {"action": "sell", "pct": 100}
                st.pending = "sell"
                st.pending_t = t
        elif not st.holding and st.pending is None and st.cooldown == 0:
            mom = None
            if n > MOM:
                mom = close_p / st.closes[-MOM - 1] - 1.0
            signal = (
                n >= SLOW + 1
                and mom is not None and mom > MOM_MIN
                and st.ema_f > st.ema_s * (1.0 + EMA_GAP)
                and close_p > st.ema_f
                and positions < MAX_POSITIONS
            )
            if signal:
                action = {"action": "buy", "pct": BUY_PCT}
                st.pending = "buy"
                st.pending_t = t
                st.forced = False
            elif not traded and n >= FORCE_AFTER and positions == 0:
                # Eligibility guard: one small trade rather than none.
                action = {"action": "buy", "pct": 20}
                st.pending = "buy"
                st.pending_t = t
                st.forced = True

        out.write(json.dumps(action) + "\n")
        out.flush()


if __name__ == "__main__":
    main()

# Strategy Notes — BTC Ledger: Trade 3 Assets, Keep the Most BTC

A conservative trend-following bot (`main.py`, Python 3 stdlib only) that
trades ETH, SOL and RAY quoted in BTC over 288 fifteen-minute candles,
starting from 1 BTC of paper money. One JSON decision per input line:
`hold`, or `buy`/`sell` with a whole-number `pct`.

## Objective

Score = **final BTC × (1 − worst drawdown)**. That formula punishes
losses twice — once in the final balance, once in the drawdown factor —
so capital preservation beats activity. The default state is holding
BTC; the bot only trades when the signal is strong enough to plausibly
beat both the fee and the drawdown risk. When in doubt, hold BTC.

## Buy signal (all conditions, per asset)

- At least 33 closes seen for that asset (EMA warm-up).
- **EMA(8) > EMA(32) × 1.001** — fast EMA above slow by a clear 0.1% gap,
  not just touching.
- **Close above EMA(8)** — price itself confirms, not only the averages.
- **16-candle (4h) momentum > +0.4%** — the move so far is already large
  enough to have a chance of clearing the 0.3% × 2 round-trip fee.
- Fewer than **2 positions** open (held + pending buys counted together),
  asset not already held, no pending order, cooldown expired.
- Size: **buy 25%** of total holdings. Small sizing caps how much any
  single wrong entry can hurt the drawdown factor.

## Exits (sell 100% of the position, first trigger wins)

- **Trend flip:** EMA(8) falls below EMA(32), after a **minimum hold of
  2 candles** so a one-candle flicker right after entry can't eject the
  position (stops below ignore the minimum hold).
- **Hard stop:** close more than **1.5% below the fill price**.
- **Trailing stop:** once the position has been in profit (peak close
  since entry above the fill price), a close more than **2.0% below
  that peak** exits — locking in gains instead of riding a reversal all
  the way back to the hard stop.
- After a sell fills, an **8-candle cooldown** on that asset prevents
  immediate whipsaw re-entries.

## Order handling

Orders are pending until the next candle for that asset. A pending order
**fills only if that candle is exactly t + 15 minutes**, at its open
(that open becomes the recorded entry/peak for stop purposes). On any
time gap the pending order is dropped and the bot re-evaluates from the
new candle — matching the replay rules instead of assuming fills that
never happened. Malformed input lines are answered with `hold`.

## Eligibility guard

If **no trade has filled after 192 candles** of an asset (≈2/3 of the
288-candle window) and no position is open, the bot takes one small
**20% buy** and closes it after **8 candles** held (earlier if a stop or
trend flip triggers first). This guarantees at least one filled trade
for eligibility while risking only a small, time-boxed slice; if that
order is dropped by a gap, the guard can fire again on a later candle.

## Why the parameters are generic, not fitted

The final replay runs on **future candles the bot has never seen**, so
parameters tuned to the provided dataset would be fitting noise:
thresholds that look optimal in-sample are the classic way to lose
paper BTC out-of-sample (a perfect dev score is an overfit warning, not
a good sign). Every parameter here is a round, a-priori value — EMA
8/32, 0.1% gap, +0.4% momentum, −1.5% stop, 2% trail, 25% size — chosen
from the structure of the problem (fee size, drawdown-penalised score)
rather than from backtest results.

## Main risks

- **Whipsaw:** in a sideways market the EMAs cross repeatedly; the gap,
  momentum filter, min-hold and cooldown reduce this, but each false
  entry still pays the fee and can dent the drawdown factor.
- **Fees:** 0.3% per trade = 0.6% round trip. Small or short-lived moves
  cannot clear that, which is why entries demand +0.4% momentum first
  and why the bot trades rarely by design.
- **Lag:** EMA/momentum confirmation means entries happen after part of
  a move and exits after part of a reversal; the trailing stop also
  gives back up to 2% from the peak before firing.
- **Fill uncertainty:** signals are computed on closes but fill at the
  next open, and gap-dropped orders can miss a move entirely.
- **Capped upside:** 25% sizing and max 2 positions deliberately trade
  away maximum gain for drawdown control — correct for this score
  formula, but it will underperform an all-in bot in a one-way rally.

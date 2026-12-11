# BTC Ledger: Trade 3 Assets, Keep the Most BTC

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/txwhoyy/btc-ledger-keep-most/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/txwhoyy/btc-ledger-keep-most/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

<sub>Entered on [make.fun](https://make.fun/?ref=g586rfkm&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>

Referral code: `g586rfkm`

A conservative trend-following bot for the make.fun BTC Ledger bounty.
It trades ETH, SOL and RAY quoted in BTC over 288 fifteen-minute candles,
starting from 1 BTC of paper money, with a 0.3% fee per trade. The score
is final BTC × (1 − worst drawdown), so the bot's first job is not losing
BTC; its second job is catching a genuine uptrend against BTC.

## Strategy

- Per asset, EMA(8) vs EMA(32) on 15-minute closes.
- Buy 25% of total holdings only when the fast EMA is at least 0.1% above
  the slow EMA, the close is above the fast EMA, and 16-candle (4h)
  momentum exceeds +0.4% — enough signal to have a chance of clearing the
  0.6% round-trip fee.
- Sell the whole position when the trend flips (fast EMA below slow) or
  price falls 1.5% below the fill price (hard stop).
- At most two assets held at once; an 8-candle cooldown after each sell
  avoids whipsaw re-entries.
- Orders are tracked as pending and only count as filled when the next
  candle for that asset is exactly 15 minutes later (fill at its open);
  a gap drops the order, matching the replay rules.
- Eligibility guard: if no trade has filled after 192 candles of an asset,
  the bot takes one small 20% position and closes it 8 candles later, so
  the entry always has at least one filled trade.
- Malformed input lines are answered with `{"action":"hold"}`.

Parameters are round, generic values chosen a priori — deliberately not
fitted to the provided dataset, since the final replay is on future
candles and overfit parameters are the classic way to lose paper BTC.

## Run

```sh
python3 -P -s main.py < candles.ndjson
```

Input: one JSON object per line,
`{"asset":"ETH","t":<ms>,"open":"…","high":"…","low":"…","close":"…","volume":"0"}`
with prices as integer strings in pBTC. Output: exactly one JSON decision
per line, flushed: `{"action":"hold"}` or
`{"action":"buy"|"sell","pct":N}` with N a whole number from 20 to 100.

Python 3 standard library only.

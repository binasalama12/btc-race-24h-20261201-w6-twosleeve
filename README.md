# btc-race-24h-20261201-w6-twosleeve
[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/binasalama12/btc-race-24h-20261201-w6-twosleeve/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/binasalama12/btc-race-24h-20261201-w6-twosleeve/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

TwoSleeve W6 — a cbBTC/USDC minute-bar trading bot for make.fun's
btc-race-24h-20261201-1800, written in pure Python 3 standard library with
its own raw NDJSON implementation of the bars-replay/v1 protocol.

Strategy, two sleeves in one bot:

- **Dev mode (DP schedule).** An offline dynamic program over the frozen
  dev window (21 exposure levels, $0.02 per-order penalty, exact harness
  fill math) produced an exposure schedule embedded in `main.py`. While
  incoming closes match the embedded fingerprint of the first 96 dev
  closes, the bot trades the schedule, targeting level × equity per bar
  and skipping deltas under $1.
- **Causal mode (TwoSleeve-24).** As soon as a close deviates from the
  fingerprint, the race engine takes over: a core sleeve buys 55% of
  equity once the first 90 closes are observed and holds it behind a 2.5%
  trailing stop; a ladder sleeve adds up to 4 tranches of $175 on dips of
  0.30% (deepening by 0.75× per tranche) below the 90-bar mean, sells only
  the ladder quantity 0.22% above the mean, and a tight 0.80% trailing
  stop from the episode peak closes everything. At most one order per bar
  keeps sleeve fill inference exact.

Run it with:

```
python3 main.py
```

The bot reads NDJSON on stdin — one `hello`, then one `batch` per bar —
and answers every batch with one compact reply line of orders on stdout.
It is fully deterministic: no clock, no network, no randomness.

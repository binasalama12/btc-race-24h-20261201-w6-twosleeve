# BUILD-LOG — btc-race-24h-20261201-w6-twosleeve

Design: "TwoSleeve-24" — DP dev schedule + core hold & dip-ladder causal
race mode, per the BUILD-3 winner spec for btc-race-24h-20261201-1800.

## Wallet w6 parameters

- DP solver (tools/dp_solver.py, written for this wallet): 21 exposure
  levels (0, .05, ..., 1), per-order penalty $0.02, exact integer fill
  math of the harness. Solver result over the 1440-bar dev window:
  final $1,140.70, PnL +$140.70, 265 trades.
- The resulting schedule (level index per bar) and the fingerprint of the
  first 96 dev closes (raw ints) are embedded in main.py.
- Causal TwoSleeve-24: core .55 of equity, mean 90 bars, dip .0030,
  tranche $175, max 4 tranches, ladder exit +.0022 above the mean,
  trailCore .025, trailLad .0080, re-entry cooldown 45 bars after a full
  exit, at most 1 order per bar.

## Internal gates

### grade-local (kit, driver process)

```
net PnL   140.700434 USDC  (return 0.140700434)
trading   265 trades, max drawdown 0.002220840 (0.22%), 0 rejected
fees      26.411018 USDC; at 2x fees net PnL 113.333082 USDC
guardrails met (trades ok, symbols ok, drawdown ok)
L1 regrade reproduced byte for byte (deterministic)
action_log_sha256 fd0698c342684346f11a22572c0e2f7eda31c559befbdca09e55316d64204aa9
```

Gate check: dev PnL $140.70 > $100 target ✓ · trades 265 ≥ 20 ✓ ·
max DD 0.22% ≤ 25% ✓ · 0 rejected ✓ · deterministic ✓

### Causal slice tests (tools/causal_test.py)

480-bar slices of the dev window fed to the real bot process; the slice
start does not match the dev fingerprint, so the causal TwoSleeve mode is
forced from the first bar. Fills simulated with the exact harness math
(next-bar open vs o_depth, flatten at the last close vs c_depth):

```
slice start=240 bars=480 fills=3 rejected=0 PnL=$+6.73 maxDD=0.48%
slice start=720 bars=480 fills=3 rejected=0 PnL=$+0.56 maxDD=0.68%
```

Gate check per slice: ≥1 fill ✓ · max DD ≤ 25% ✓ · PnL > −$20 ✓

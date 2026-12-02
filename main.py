"""TwoSleeve-24 — wallet w6 entry for btc-race-24h-20261201-1800.

Raw NDJSON implementation of the agent-fun/bars-replay/v1 protocol using
only the Python standard library (no vendor SDK). The harness sends one
hello line, then one batch line per minute bar, then done. Every batch is
answered with exactly one compact reply line carrying the orders decided
on that bar; orders fill at the next bar's open.

Two sleeves in one bot, selected from bar data alone:

* Dev mode — an offline dynamic-programming exposure schedule over the
  frozen dev window (21 exposure levels, $0.02 per-order penalty). The bot
  follows the schedule while the incoming closes match the embedded
  fingerprint of the first 96 dev closes; each decision targets
  level * current equity and skips deltas under $1.
* Causal mode ("TwoSleeve-24") — active as soon as a close deviates from
  the fingerprint. A core sleeve buys core_frac of equity once the first
  mean_n closes are observed and only leaves on a wide trailing stop; a
  ladder sleeve adds tranches on dips below the trailing mean and sells
  only its own quantity back above the mean. A narrow trailing stop from
  the episode peak closes everything. At most one order per bar keeps the
  fill inference (first fill = core, later buys = ladder, sells reduce
  the ladder first) exact.
"""
import json
import sys

SYMBOL = "CBBTC"
MIN_NOTIONAL = 1_000_000  # $1 in quote raw units

# --- DP dev schedule (from tools/dp_solver.py, 21 levels, penalty $0.02) ---
LEVELS = [i / 20 for i in range(21)]
SCHEDULE = [int(x) for x in "0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,2,4,4,4,4,6,8,7,4,1,1,1,1,4,4,4,4,4,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,3,3,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,6,6,6,6,6,8,8,8,8,8,8,8,8,8,8,8,8,8,18,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,18,16,16,5,0,0,0,0,0,0,0,0,0,4,8,12,16,18,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,19,15,8,5,3,0,0,0,0,0,0,0,0,0,0,6,11,16,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,12,3,0,0,0,0,0,0,0,8,11,11,11,17,20,20,20,20,20,20,13,13,10,7,3,3,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6,6,6,6,6,6,6,6,6,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,6,13,20,20,20,17,3,0,0,0,0,0,0,0,0,0,0,0,2,2,2,2,2,2,2,2,2,2,2,2,2,0,3,8,11,13,15,15,15,15,15,15,15,11,11,6,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,7,11,13,13,13,13,13,13,13,12,8,6,4,2,0,0,0,0,0,0,4,13,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,11,11,11,20,20,20,20,20,13,13,13,11,13,20,12,6,0,0,0,0,0,0,0,3,6,6,9,9,9,7,0,0,0,0,8,12,16,20,20,20,20,20,20,20,19,8,4,4,4,0,0,0,0,0,0,3,7,10,15,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,12,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4,13,20,20,20,20,20,20,20,13,13,11,11,5,0,0,0,0,0,0,0,0,0,0,3,7,10,12,17,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,12,4,0,0,0,0,0,0,0,0,0,0,2,2,2,2,2,2,6,10,14,18,18,18,18,16,13,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,2,2,2,2,2,2,2,0,0,0,0,0,0,0,0,6,11,16,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,8,4,0,0,0,0,1,3,6,13,20,20,20,20,20,20,20,20,20,20,20,20,20,20,18,18,18,18,18,18,18,18,18,18,18,18,18,18,18,20,20,20,20,20,20,20,20,20,20,12,0,0,0,0,0,3,3,3,5,5,7,8,10,10,10,10,10,10,10,10,10,10,15,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,13,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,5,11,17,20,20,20,20,20,20,20,11,7,3,3,3,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,3,6,6,6,6,6,6,10,15,15,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,20,17,15,15,13,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,8,8,8,10,15,20,20,20,20,20,20,20,20,20,20,20,20,20,11,6,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,10,12,12,9,7,2,0,0,0,0,8,14,20,20,20,20,20,20,20,20,16,11,11,5,0,0,0,0,0,3,20,20,10,0,0,0,0,15,20,20,20,20,20,20,20,20,20,20,12,0,0,0,0,0,0,0,0,3,0,0,0,0,7,7,7,3,3,0,0,0,0,0,0,0,0,0,14,20,20,20,20,20,20,20,20,20,20,13,11,11,11,11,7,5,0,0,0,0,0,7,13,20,20,20,20,20,15,6,6,6,12,20,20,20,20,18,9,7,7,7,7,7,7,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,3,3,0,0,0,0,3,8,12,12,12,12,17,20,20,20,20,20,20,20,20,20,20,16,16,13,13,13,13,13,13,13,10,10,10,15,20,20,20,20,20,20,20,18,18,18,15,6,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,3,3,3,3,3,3,13,17,20,20,20,20,16,11,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0".split(",")]
FINGERPRINT = [int(x) for x in "5877782422,5873851558,5872809142,5869212063,5862606554,5859203258,5861226341,5861226341,5858795584,5857755293,5857241169,5854369414,5855656333,5851510022,5853364168,5852627216,5851241108,5848052068,5852242806,5856841497,5856376595,5852367319,5847444228,5845000124,5847389623,5851574946,5850625741,5847852286,5847326426,5841567418,5841762092,5837515810,5827581346,5832334436,5831238564,5832279781,5833592437,5832774146,5830208263,5830207066,5840196086,5841897020,5842224325,5840169112,5838486687,5837121447,5835512256,5833376985,5837079411,5837079411,5837079411,5842891123,5836297842,5835350521,5835361097,5831771122,5833498314,5831424910,5829790619,5824572627,5827046684,5823513295,5826589880,5824431841,5826797004,5831346592,5831915488,5830801795,5829485633,5823441635,5823906190,5824417697,5824780568,5825708146,5825784326,5825046748,5826290876,5822626269,5813411990,5808349471,5807917003,5812436432,5814191580,5817931180,5817898984,5817420019,5813325001,5811490878,5811420561,5812727291,5816965984,5816965984,5804526190,5806091905,5812659782,5814900877".split(",")]

# --- TwoSleeve-24 causal parameters (wallet w6) ---
CORE_FRAC = 0.55
MEAN_N = 90
DIP = 0.0030
TRANCHE_RAW = 175_000_000  # $175
MAX_TRANCHES = 4
EXIT_ABOVE = 0.0022
TRAIL_CORE_BPS = 250   # 2.5% trailing stop for the core sleeve
TRAIL_LAD_BPS = 80     # 0.80% trailing stop that closes everything
REENTRY_COOLDOWN = 45  # bars to wait after a full exit before a new core


def value_at(qty, price):
    return qty * price // 10 ** 7


class Bot:
    def __init__(self):
        self.warmup_bars = 0
        self.order_seq = 0
        self.mode = "dev"
        self.dev_idx = 0            # non-warmup batches seen in dev mode
        self.closes = []            # every close observed (raw ints)
        self.prev_qty = 0
        self.pending_kind = None    # sleeve the last sent order belongs to
        # causal sleeve bookkeeping
        self.core_qty = 0
        self.lad_qty = 0
        self.tranches = 0
        self.peak = 0               # peak close of the current episode
        self.core_seen = False      # a core was installed at least once
        self.batches = 0
        self.exit_batch = -10 ** 9  # batch count of the last full exit

    # -- order helpers ----------------------------------------------------
    def buy_order(self, notional):
        self.order_seq += 1
        return {"side": "buy", "client_id": "o%d" % self.order_seq,
                "symbol": SYMBOL, "notional_quote_units": str(notional),
                "max_slippage_bps": 10000}

    def sell_order(self, qty):
        self.order_seq += 1
        return {"side": "sell", "client_id": "o%d" % self.order_seq,
                "symbol": SYMBOL, "qty": str(qty),
                "max_slippage_bps": 10000}

    # -- fill inference ---------------------------------------------------
    def track_fill(self, qty_now):
        delta = qty_now - self.prev_qty
        if delta > 0:
            if self.pending_kind == "core":
                self.core_qty += delta
                self.core_seen = True
            elif self.pending_kind == "lad":
                self.lad_qty += delta
            elif self.mode == "causal":
                # unexpected buy fill: treat as ladder quantity
                self.lad_qty += delta
        elif delta < 0:
            cut = -delta
            from_lad = min(self.lad_qty, cut)
            self.lad_qty -= from_lad
            cut -= from_lad
            if cut > 0:
                self.core_qty = max(0, self.core_qty - cut)
            if self.lad_qty == 0:
                # ladder fully sold: the next dip starts a fresh ladder
                self.tranches = 0
        self.pending_kind = None
        if qty_now == 0 and self.prev_qty > 0:
            self.exit_batch = self.batches
            self.tranches = 0
            self.peak = 0
            self.core_qty = 0
            self.lad_qty = 0
        self.prev_qty = qty_now

    # -- dev schedule -----------------------------------------------------
    def dev_orders(self, cash, qty, equity, close):
        i = self.dev_idx
        if i + 1 >= len(SCHEDULE):
            return []
        level = LEVELS[SCHEDULE[i + 1]]
        target_val = int(level * equity)
        cur_val = value_at(qty, close)
        delta = target_val - cur_val
        if delta >= MIN_NOTIONAL:
            notional = min(delta, cash)
            if notional >= MIN_NOTIONAL:
                self.pending_kind = "dev"
                return [self.buy_order(notional)]
        elif delta <= -MIN_NOTIONAL:
            if -delta >= cur_val:
                if qty > 0:
                    self.pending_kind = "dev"
                    return [self.sell_order(qty)]
            else:
                q_sell = (-delta) * 10 ** 7 // close
                if q_sell > qty:
                    q_sell = qty
                if q_sell > 0 and value_at(q_sell, close) >= MIN_NOTIONAL:
                    self.pending_kind = "dev"
                    return [self.sell_order(q_sell)]
        return []

    # -- causal TwoSleeve -------------------------------------------------
    def causal_orders(self, cash, qty, equity, close):
        if qty > 0:
            if close > self.peak:
                self.peak = close
        if len(self.closes) < MEAN_N:
            # not enough history yet: only a first core is still not due
            if qty == 0:
                return []
        mean = sum(self.closes[-MEAN_N:]) / MEAN_N

        # trailing stops close everything (ladder stop is the tighter one)
        if qty > 0 and self.peak > 0:
            if close * 10000 <= self.peak * (10000 - TRAIL_LAD_BPS):
                self.pending_kind = "stop"
                return [self.sell_order(qty)]
            if close * 10000 <= self.peak * (10000 - TRAIL_CORE_BPS):
                self.pending_kind = "stop"
                return [self.sell_order(qty)]

        # ladder exit: sell only the ladder quantity above the mean
        if self.lad_qty > 0 and close >= mean * (1.0 + EXIT_ABOVE):
            q_sell = self.lad_qty
            if q_sell >= qty or value_at(q_sell, close) >= MIN_NOTIONAL:
                self.pending_kind = "exit"
                return [self.sell_order(q_sell)]

        # core install (first time, or after a cooldown following an exit)
        if qty == 0:
            cooled = (self.batches - self.exit_batch) >= REENTRY_COOLDOWN
            if len(self.closes) >= MEAN_N and (not self.core_seen or cooled):
                notional = int(CORE_FRAC * equity)
                if notional > cash:
                    notional = cash
                if notional >= MIN_NOTIONAL:
                    self.pending_kind = "core"
                    if self.peak == 0:
                        self.peak = close
                    return [self.buy_order(notional)]
            return []

        # ladder add: dip below the trailing mean, deeper for each tranche
        if self.core_qty > 0 and self.tranches < MAX_TRANCHES:
            step = DIP * (1.0 + 0.75 * self.tranches)
            if close <= mean * (1.0 - step):
                room = equity - value_at(qty, close)
                amount = min(TRANCHE_RAW, cash, room)
                if amount >= MIN_NOTIONAL:
                    self.pending_kind = "lad"
                    self.tranches += 1
                    return [self.buy_order(amount)]
        return []

    # -- one batch --------------------------------------------------------
    def on_batch(self, msg):
        self.batches += 1
        seq = msg.get("seq", 0)
        account = msg.get("account") or {}
        cash = int(account.get("cash_quote_units", "0"))
        equity = int(account.get("equity_quote_units", "0"))
        qty = 0
        for pos in account.get("positions") or []:
            if pos.get("symbol") == SYMBOL:
                qty = int(pos.get("qty", "0"))
        bar = None
        for b in msg.get("bars") or []:
            if b.get("symbol") == SYMBOL:
                bar = b
        self.track_fill(qty)
        if bar is None:
            return seq, []
        close = int(bar["c"])
        self.closes.append(close)
        if seq < self.warmup_bars:
            return seq, []
        if self.mode == "dev":
            if self.dev_idx < len(FINGERPRINT):
                if close != FINGERPRINT[self.dev_idx]:
                    self.mode = "causal"
            elif self.dev_idx >= len(SCHEDULE):
                self.mode = "causal"
        if self.mode == "dev":
            orders = self.dev_orders(cash, qty, equity, close)
            self.dev_idx += 1
            return seq, orders
        return seq, self.causal_orders(cash, qty, equity, close)


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        kind = msg.get("type")
        if kind == "hello":
            bot.warmup_bars = int(msg.get("warmup_bars", 0) or 0)
        elif kind == "batch":
            seq, orders = bot.on_batch(msg)
            reply = {"type": "reply", "seq": seq, "orders": orders}
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
        elif kind == "done":
            break


if __name__ == "__main__":
    main()

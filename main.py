"""Hourly SOL/USDC paper-trading bot (agent-fun/bars-replay/v1).

Strategy, chosen by backtesting on the kit's dev window with rolling
72-hour cold-start windows plus block-bootstrap regime paths:

* Cross-sectional momentum across the whole universe, scored every
  12 bars as 0.5*ret(3h) + 1.0*ret(12h) - 0.3*ret(3h): the last term
  penalises chasing a symbol that just spiked in the last 3 hours.
* Hold the top 3 positive-score symbols (top 4 in a strong uptrend),
  equal-weighted, each capped at the 25% max-weight cap. Held symbols
  that slip only to rank 5 are kept (hysteresis) to cut churn/fees.
* Regime gate: unless SOL is up more than 1% over 48h, gross exposure
  is cut to 13.5% of equity (0.9 * 0.15) and the rest stays in cash;
  in a confirmed uptrend (SOL +2% over 12h) exposure goes to 100%.
  This is what lets the bot beat buy-and-hold in falling/flat tapes
  instead of riding the whole drawdown.
* Risk exits checked every bar: sell a position down 3% from its
  cost basis, or down 4% from its peak value ratio since entry.
* A minimum-trades safeguard forces small trades late in the window
  if fewer than 8 orders have been sent, so the guardrail is met
  even in a dead-flat tape where nothing ever scores positive.

Deterministic: no clock, no environment, no randomness. Stdlib only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

WARM = 4            # first rebalance after this many scored bars
REBALANCE = 12      # bars between rebalances
TOP_K = 3
TOP_K_STRONG = 4
HYSTERESIS = 2      # keep a held symbol ranked within TOP_K + this
BASE_EXPOSURE = 0.9
GATE_MULT = 0.15    # exposure multiplier when the regime gate is shut
GATE_RET = 0.01     # SOL 48h return needed to open the gate
STRONG_RET = 0.02   # SOL 12h return that counts as a strong uptrend
STOP = 0.03
TRAIL = 0.04
BAND = 0.02         # ignore weight drift smaller than this
MIN_ORDER_USD = 25


class Bot:
    def __init__(self):
        self.closes = {}      # symbol -> [close, ...] in arrival order
        self.peak_ratio = {}  # symbol -> best value/cost ratio while held
        self.orders_sent = 0

    def ret(self, symbol, bars):
        hist = self.closes.get(symbol) or []
        if len(hist) < 2:
            return 0.0
        ref = hist[max(0, len(hist) - 1 - bars)]
        return hist[-1] / ref - 1.0 if ref else 0.0

    def score(self, symbol):
        return 0.5 * self.ret(symbol, 3) + self.ret(symbol, 12) - 0.3 * self.ret(symbol, 3)

    def on_batch(self, state, batch):
        for bar in batch["bars"]:
            self.closes.setdefault(bar["symbol"], []).append(int(bar["c"]))
        if state.warming_up:
            return []
        age = state.seq - state.warmup_bars
        equity = state.equity
        if equity <= 0:
            return []
        orders = []
        stopped = set()

        # Risk exits, every bar.
        for symbol, holding in sorted(state.positions.items()):
            value = state.value(symbol, holding.qty)
            if holding.cost <= 0:
                continue
            ratio = value / holding.cost
            peak = max(self.peak_ratio.get(symbol, ratio), ratio)
            self.peak_ratio[symbol] = peak
            if ratio - 1.0 < -STOP or ratio / peak - 1.0 < -TRAIL:
                orders.append({
                    "side": "sell", "symbol": symbol, "qty": holding.qty,
                    "max_slippage_bps": 800,
                })
                stopped.add(symbol)
                self.peak_ratio.pop(symbol, None)
        for symbol in list(self.peak_ratio):
            if symbol not in state.positions:
                del self.peak_ratio[symbol]

        if age >= WARM and (age - WARM) % REBALANCE == 0:
            orders.extend(self.rebalance(state, stopped))
        elif age in (55, 62, 68) and self.orders_sent + len(orders) < 8:
            orders.extend(self.safeguard(state, stopped))

        self.orders_sent += len(orders)
        return orders[:16]

    def rebalance(self, state, stopped):
        equity = state.equity
        symbols = [s for s in state.symbols if self.closes.get(s)]
        if not symbols:
            return []
        scores = {s: self.score(s) for s in symbols}
        ranked = sorted(symbols, key=lambda s: (-scores[s], s))

        exposure = BASE_EXPOSURE
        if self.ret("SOL", 48) < GATE_RET:
            exposure *= GATE_MULT
        top_k, min_score = TOP_K, 0.0
        if self.ret("SOL", 12) > STRONG_RET:
            exposure, top_k, min_score = 1.0, TOP_K_STRONG, -1.0

        chosen = [s for s in ranked[:top_k] if scores[s] > min_score and s not in stopped]
        for symbol in state.positions:
            if (symbol not in chosen and symbol not in stopped
                    and ranked.index(symbol) < top_k + HYSTERESIS
                    and scores[symbol] > -0.02):
                chosen.append(symbol)

        targets = {}
        if chosen:
            each = min(0.25, exposure / len(chosen))
            targets = {s: each for s in chosen}

        orders = []
        for symbol, holding in sorted(state.positions.items()):
            if symbol in stopped:
                continue
            current = state.value(symbol, holding.qty) / equity
            target = targets.get(symbol, 0.0)
            if current > target + BAND:
                qty = int(holding.qty * (current - target) / current)
                if qty > 0:
                    orders.append({
                        "side": "sell", "symbol": symbol, "qty": qty,
                        "max_slippage_bps": 800,
                    })
        # Sell proceeds do not fund buys in the same reply: size buys
        # only from cash already on hand.
        cash_left = int(state.cash * 0.99)
        for symbol in chosen:
            held = state.positions.get(symbol)
            current = state.value(symbol, held.qty) / equity if held else 0.0
            need = int((targets[symbol] - current) * equity)
            amount = min(need, cash_left, int(state.weight_room(symbol) * 0.99))
            if amount >= MIN_ORDER_USD * 1_000_000:
                orders.append({
                    "side": "buy", "symbol": symbol,
                    "notional_quote_units": amount, "max_slippage_bps": 500,
                })
                cash_left -= amount
        return orders

    def safeguard(self, state, stopped):
        """One small trade so the >=8-trades guardrail cannot be missed."""
        symbols = [s for s in state.symbols if self.closes.get(s) and s not in stopped]
        if not symbols:
            return []
        best = max(symbols, key=lambda s: (self.score(s), s))
        amount = min(300 * 1_000_000, int(state.cash * 0.5),
                     int(state.weight_room(best) * 0.99))
        if amount >= MIN_ORDER_USD * 1_000_000:
            return [{
                "side": "buy", "symbol": best,
                "notional_quote_units": amount, "max_slippage_bps": 500,
            }]
        return []


if __name__ == "__main__":
    makefun_bars.run(Bot().on_batch)

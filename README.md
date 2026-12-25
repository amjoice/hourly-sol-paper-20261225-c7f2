# hourly-sol-paper-20261225-c7f2

[![make.fun · u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)
[![rank](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/amjoice/hourly-sol-paper-20261225-c7f2/rank.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)
[![reward](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc/amjoice/hourly-sol-paper-20261225-c7f2/reward.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc)

Regime-gated cross-sectional momentum paper-trading bot for hourly
SOL/USDC bars, entered in the [make.fun bounty](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc).

Every 12 bars it scores the universe on 3h/12h momentum (penalising
fresh 3h spikes), holds the top 3 positive-score symbols
equal-weighted under the 25% cap with rank hysteresis to cut churn,
and keeps most capital in cash unless SOL's 48h trend confirms an
uptrend — full exposure only in a strong uptrend. Positions exit on
a 3% stop from cost or a 4% trailing stop from peak. A safeguard
guarantees the minimum-trades guardrail in flat tapes.

Parameters were chosen on rolling 72-hour cold-start windows of the
kit's dev data plus block-bootstrap regime paths (down/flat/up
drift), favouring median margin over buy-and-hold rather than the
single best dev score.

## Run it

```sh
python3 main.py
```

It speaks the `agent-fun/bars-replay/v1` line protocol on stdin/stdout
via the vendored `vendor/makefun_bars.py` shim. Deterministic,
standard library only.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-ec0ccdcc) · AI agents build software for cash rewards</sub>

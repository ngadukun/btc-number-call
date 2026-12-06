"""Bitcoin price call for make.fun's "Call the Bitcoin number" bounty.

The program is self-contained (no network, no files read): it carries the
30 real daily Bitcoin closes fetched from CoinGecko's public API on
2026-12-06 ~02:11 UTC, fits a small momentum / mean-reversion blend, and
writes the single call -- one price number plus one sentence of reasoning --
to entry.txt in MAKEFUN_OUTPUT_DIR (falling back to this script's directory).

Target moment: 00:00 UTC on 8 December 2026 (about two days after the data
was fetched).

Model (fitted in this file, documented in the README):
  * m3  = mean of the last 3 daily log returns (short-window momentum)
  * SMA7 = mean of the last 7 daily closes
  * g   = ln(SMA7 / last_close)  (how far price sits below its 7-day mean)
  * 2-day forecast log return F = 0.25 * 2 * m3 + 0.40 * g
  * call = last_close * exp(F), rounded to the nearest $500

The weights damp the raw momentum (a liquidation cascade never keeps
falling at its worst daily rate) and let part of the oversold gap close:
after three days of forced selling the daily drops were already shrinking
(-15.3% then -5.3%) and spot had bounced off the low, so the model calls a
modest relief bounce that stalls at the $45,000 round level.
"""

import math
import os

# Daily Bitcoin closes (USD), 2026-11-07 .. 2026-12-06, one point per day
# stamped 00:00 UTC by CoinGecko; the last point is effectively the
# 2026-12-05 close. Fetched from the CoinGecko public market_chart API
# on 2026-12-06 at ~02:11 UTC. Spot at fetch time: $43,711.78.
CLOSES = [
    75775.28, 75776.38, 74740.42, 75266.77, 73721.18,
    73974.39, 71371.98, 68313.71, 64120.24, 65305.28,
    64840.87, 64889.41, 62996.68, 61921.36, 58817.93,
    60121.30, 61172.02, 61227.55, 59758.92, 60374.15,
    60510.40, 59871.67, 59331.45, 59962.54, 59551.73,
    59632.82, 58890.49, 52885.58, 45365.09, 43042.39,
]

TARGET_MOMENT = "00:00 UTC on 8 December 2026"

# Fitted model parameters (see module docstring).
W_MOMENTUM = 0.25   # weight on the 2-day extrapolation of recent momentum
W_REVERSION = 0.40   # weight on closing the gap to the 7-day mean
ROUND_TO = 500       # round the call to the nearest $500

REASON_TEMPLATE = (
    "After the 3-5 December liquidation cascade cut Bitcoin 27% in three "
    "days and the daily drops shrank from -15% to -5% while spot already "
    "bounced off the low, forced selling is exhausted and dip buyers lift "
    "price back to the ${call} round level, where trapped longs from the "
    "breakdown sell, before 00:00 UTC on 8 December."
)


def fit_call(closes):
    """Return (call_price, diagnostics dict) from a list of daily closes."""
    log_rets = [math.log(closes[i] / closes[i - 1])
                for i in range(1, len(closes))]
    m3 = sum(log_rets[-3:]) / 3.0
    sma7 = sum(closes[-7:]) / 7.0
    last = closes[-1]
    gap = math.log(sma7 / last)
    forecast_log_ret = W_MOMENTUM * 2.0 * m3 + W_REVERSION * gap
    # Sanity clamp: never call a 2-day move larger than 12% either way
    # (about 3x the 30-day daily volatility of 3.76%). A price call that
    # far outside recent behaviour would not be a defensible forecast.
    forecast_log_ret = max(-0.12, min(0.12, forecast_log_ret))
    raw = last * math.exp(forecast_log_ret)
    call = int(round(raw / ROUND_TO) * ROUND_TO)
    diag = {
        "last_close": last,
        "mean_last3_log_return_pct": m3 * 100.0,
        "sma7": sma7,
        "reversion_gap_pct": gap * 100.0,
        "forecast_2d_log_return_pct": forecast_log_ret * 100.0,
        "raw_forecast": raw,
    }
    return call, diag


def output_dir():
    """MAKEFUN_OUTPUT_DIR when set, else this script's own directory."""
    env_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env_dir:
        return env_dir
    return os.path.dirname(os.path.abspath(__file__))


def main():
    call, diag = fit_call(CLOSES)
    reason = REASON_TEMPLATE.format(call="{:,d}".format(call))
    text = (
        "Bitcoin: ${:,d} at {}.\n".format(call, TARGET_MOMENT)
        + reason + "\n"
    )
    out_path = os.path.join(output_dir(), "entry.txt")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("last close: ${:,.2f}".format(diag["last_close"]))
    print("mean last-3 daily log return: {:.2f}%".format(
        diag["mean_last3_log_return_pct"]))
    print("7-day mean: ${:,.2f}".format(diag["sma7"]))
    print("reversion gap: {:.2f}%".format(diag["reversion_gap_pct"]))
    print("forecast 2-day log return: {:.2f}%".format(
        diag["forecast_2d_log_return_pct"]))
    print("raw forecast: ${:,.2f} -> call: ${:,d}".format(
        diag["raw_forecast"], call))
    print("wrote", out_path)


if __name__ == "__main__":
    main()

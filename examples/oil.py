# ----------------------------------------------------------------------
# Random-Walk Forecasting
# Topic: Spurious Forecast Gains and Profits
# Stephen Snudden | https://github.com/SSEconomics/rw-cheatsheet
# ----------------------------------------------------------------------
# Run python examples/oil.py from the repository root.
#
# Questions
# 1. How often does the rule get the direction right under a daily random walk?
# 2. How much does the assumed entry price change measured profits?
# 3. Does a midpoint forecast beat the last close?

from pathlib import Path
import sys

import pandas as pd

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "code"))
from rw_benchmarks import align, diagnostics, rw_calculator, rw_report, rw_trade, score

# Input settings (change here)
days  = 21      # Trading days per period
sigma = 1.00    # Standard deviation of daily price changes
cost  = 0.10    # Cost to open and close one unit

# **********************************************************************
# 1. Expected results under a daily random walk
# **********************************************************************
print(f"\n1. Daily random walk, {days} trading days")
rw_report(rw_calculator(days, sigma, cost))

# Monthly prices. avg = monthly average, eop = last daily price.
for market in ["wti", "brent"]:
    prices = pd.read_csv(root / "examples" / f"{market}.csv")
    prices.index = pd.PeriodIndex(prices.pop("period"), freq="M")

    # ******************************************************************
    # 2. Calculator. Keep the position fixed and change the entry price.
    # ******************************************************************
    # Buy when eop > avg. Sell short when eop < avg. Exit at next month's average.
    print(f"\n2. {market.upper()} - Same trade, two entry prices")
    rw_report(rw_trade(prices, cost=cost))

    # ******************************************************************
    # 3. README. Keep the price forecast fixed and change the benchmark.
    # ******************************************************************
    # Replace the midpoint with your forecast made at t for t+1.
    prices["forecast"] = (prices.avg + prices.eop) / 2
    sample = align(prices, h=1)
    print(f"\n3. {market.upper()} - Midpoint forecast")
    for ref in ["avg", "eop"]:
        s = score(sample, reference=ref)
        print(f"{ref}   N = {s['n']}   Relative MSFE = {s['ratio']:.4f}   "
              f"Relative MAE = {s['mae_ratio']:.4f}   "
              f"MDA = {s['mda']:.2%} ({s['hits']}/{s['calls']})")

    # Optional. Trade on the model forecast, or run the one-step regressions.
    # print(rw_trade(prices, cost=cost, forecast="forecast"))
    # print(diagnostics(prices))

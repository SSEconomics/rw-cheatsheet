# Reproduce the calculator and score a forecast

Run **one** example from the repository root. Set `days`, `sigma` and `cost` at the top of the file. The defaults match the calculator. [See the expected output](results.txt).

| Software | Run | Example | Functions |
|---|---|---|---|
| Stata 16+ | `do examples/oil.do` | [oil.do](oil.do) | [rw_benchmarks.do](../code/rw_benchmarks.do) |
| Base R | `source("examples/oil.R")` | [oil.R](oil.R) | [rw_benchmarks.R](../code/rw_benchmarks.R) |
| Python 3.10+ | `python examples/oil.py` | [oil.py](oil.py) | [rw_benchmarks.py](../code/rw_benchmarks.py) |

For Python, first run `python -m pip install -r requirements.txt`.

## Three questions, three comparisons

1. **What should a daily random walk produce?** The calculator assumes 21 trading days, a daily standard deviation of $1 and a round-trip cost of $0.10 per unit. Change any of them. Trading costs affect only net profit.
2. **What changes if the entry price is wrong?** Keep the position fixed. Entering at the past average instead of the close adds $1.86 per barrel to the measured mean gross profit in the WTI sample.
3. **Does the midpoint forecast beat the benchmark?** Keep the forecast fixed. Changing the reference price reverses the predicted direction. This explains why the WTI hit rate from the close is **53.3%** for the trading rule and **46.7%** for the midpoint forecast.

The calculator and trading tables compare `avg` (past average) with `eop` (last close). MSFE and MAE score each price as a forecast of the next average. `Direction_pct` measures the share of correct calls before costs, in percent. Gross and net profits are means per trade. Prices, profits and costs use the same units. MSFE uses squared units. The direction difference is in percentage points (pp).

## Use your own forecasts

Supply one row per period, in order. The forecast on row **t** is made at **t** for the average in **t + h**. Keep the last h rows for their outcomes. Leave missing forecasts blank and retain every price observation. For the monthly example, save the following as `my.csv`.

```csv
period,avg,eop,forecast
2026-01,95,100,97.5
2026-02,99,101,100
2026-03,102,104,
```

The first command after preparing the dates scores your forecast against the last close. The second trades on the sign of your forecast minus that close. The trading example is always one period ahead. In Stata, `rwcalc` and `rwtrade` return the displayed table in `r(results)`.

### Stata

```stata
do code/rw_benchmarks.do
preserve
import delimited using "my.csv", clear varnames(1) stringcols(1) asdouble
gen int time = monthly(period, "YM")
drop period
rename time period
format period %tm

rwscore forecast, h(1) reference(eop)
rwtrade, forecast(forecast) cost(.10)
restore
```

### R

```r
source("code/rw_benchmarks.R")
prices <- read.csv("my.csv")

rw_score(align_rw(prices, h = 1), reference = "eop")
rw_trade(prices, forecast = "forecast", cost = 0.10)
```

### Python

```python
import sys
import pandas as pd

sys.path.insert(0, "code")
from rw_benchmarks import align, rw_trade, score

prices = pd.read_csv("my.csv")
prices.index = pd.PeriodIndex(prices.pop("period"), freq="M")

print(score(align(prices, h=1), reference="eop"))
print(rw_trade(prices, forecast="forecast", cost=0.10))
```

**Interpreting the results.** A relative MSFE or MAE below one favors the model. Use `avg` in place of `eop` to change the benchmark. The scoring functions return `mda` as a fraction. A zero benchmark error makes the corresponding ratio undefined.

**Timing and ties.** Missing forecasts are removed after matching dates. A zero position incurs no cost. A trade ending flat still incurs costs. Neither counts toward directional accuracy. The trading table’s MSFE and MAE use all matched dates, including zero positions. To reproduce the calculator’s position instead of using your forecast, omit the `forecast` option in the trading command.


## Starting with daily prices

Check for missing trading days and incomplete first or last periods against the market calendar. The last supplied observation in each period must be its actual final quote. Sort the dates and supply one observation per trading day. Then match your forecasts by origin to the resulting averages and closes.

- **Stata** — `rwtable price, date(date) freq(M)` uses a numeric daily date and replaces the current data with one row per period. Save your data first.
- **R** — `x <- period_table(prices, dates, freq="M")`.
- **Python** — `x = period_table(daily, freq="M")` uses a pandas Series with a DatetimeIndex.

Use M, Q or Y for months, quarters or years. Inspect `n` and `last_date`. For a log-price random walk, use the `log` option in Stata, `log=TRUE` in R or `log=True` in Python. This averages logs of positive prices. Supply forecasts of the **mean log price** in this case. Use the original price levels for trading profits.

## One-step diagnostics

On the complete period table, use `rwtest`, `rw_diagnostics(x)` or `diagnostics(x)` (import it from `rw_benchmarks`). Pass the same log option when using logged inputs. The regressions use the full sample and are separate from out-of-sample scoring.

- The slope on lagged growth alone is descriptive. Averaging can induce a positive slope.
- Include the closing-price gap and test the joint restrictions on the constant, gap and lagged growth (0, 1, 0).
- For growth relative to the prior close, test the constant and lag coefficient jointly (0, 0).

These are asymptotic Wald tests with HC1 covariance under the one-step daily martingale null, subject to standard moment and regularity conditions. Avoid growth rates with zero or near-zero denominators. Overlapping horizons need different inference.

## Data

[Monthly crude oil prices v2026.12](https://github.com/SSEconomics/backcasted-crude-oil-prices/releases/tag/v2026.12), SSEconomics, CC BY 4.0. The extracts keep the nominal monthly average and last close in USD per barrel. Dates are reformatted and backcasts excluded. WTI starts in January 1986 and Brent in June 1987. Both end in November 2026. These are fixed historical illustrations with no claim of vintage-by-vintage availability.

For h = 1, the midpoint’s relative MSFE against the last close is 1.1976 for WTI and 1.1627 for Brent. WTI has 229 hits in 490 calls. Brent has 200 in 469 after excluding ties.

## Check the calculations

Run `python code/verify.py` for 31 simulation checks or `python code/verify.py --wti` for an independent check of the WTI table. Add `--days 63` to the simulation for a quarterly illustration.

The position is long one unit when the close exceeds the current average and short one when it falls below. Exit in equal amounts over the next period at a mean price equal to the next average. The same position applies to both entry prices.

For the theoretical results, let X be the close minus the current average and Z the next average minus the close. Under the calculator’s assumptions these are independent, centered normal variables. In units of daily variance their variances are `a = (n−1)(2n−1)/(6n)` and `b = (n+1)(2n+1)/(6n)`, respectively.

To forecast the next average, using the past average gives an error of `X + Z`. Using the last close gives an error of `Z`. Their mean squared forecast errors (MSFE) are `σ²(a+b)` and `σ²b`, respectively, where σ is the standard deviation of daily price changes. Both errors are centered Gaussian, so the mean absolute error (MAE) is `sqrt(2 × MSFE / π)`.

- A position of `sign(X)` earns `sign(X) × Z` from the close. Expected gross profit is zero and its chance of a gain is 50%.
- Entering at the earlier average adds `|X|` to every payoff. Expected gross profit is `σ × sqrt(2a/π)`. The chance of a gain is `1/2 + asin(sqrt(a/(a+b)))/π`.
- Subtract the same round-trip cost from both profits. Gross direction counts are unaffected.

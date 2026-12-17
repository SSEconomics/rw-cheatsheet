"""Random-walk benchmarks for period-average prices.

Stephen Snudden | https://github.com/SSEconomics/rw-cheatsheet
Run python examples/oil.py from the repository root.

avg is the period average. eop is the last price observed at the forecast origin.
The forecast on row t is for the average in t+h. Keep prices in levels for trading.
"""

import math

import numpy as np
import pandas as pd


# ----------------------------------------------------------------------
# 1. Calculator. What should we expect if daily prices follow a random walk?
# ----------------------------------------------------------------------
def rw_calculator(days=21, sigma=1.0, cost=0.10):
    """Expected results for independent Gaussian daily changes with zero mean.

    sigma is the daily standard deviation in price units. Cost covers both
    entry and exit of one unit. Each period has the same number of days.
    """
    if not isinstance(days, (int, np.integer)) or days < 2:
        raise ValueError("Use at least two whole trading days")
    if not math.isfinite(sigma) or sigma <= 0:
        raise ValueError("Daily volatility must be positive")
    if not math.isfinite(cost) or cost < 0:
        raise ValueError("Trading cost must be nonnegative")

    # The gap is known at t. The change from the close to the next average is news.
    n = int(days)
    var_gap = sigma**2 * (n - 1) * (2 * n - 1) / (6 * n)
    var_news = sigma**2 * (n + 1) * (2 * n + 1) / (6 * n)

    # Forecast error from the average = gap + news. From the close = news.
    msfe = pd.Series({"avg": var_gap + var_news, "eop": var_news})
    mae = np.sqrt(2 * msfe / math.pi)

    # Entering at the past average adds the absolute gap to paper profit.
    share = var_gap / msfe["avg"]
    hit_rate = 0.5 + math.asin(math.sqrt(share)) / math.pi
    gross = pd.Series({"avg": math.sqrt(2 * var_gap / math.pi), "eop": 0.0})

    return pd.DataFrame(
        {
            "MSFE": msfe,
            "MAE": mae,
            "Direction_pct": {"avg": 100 * hit_rate, "eop": 50.0},
            "Gross": gross,
            "Net": gross - cost,
        }
    ).T


# ----------------------------------------------------------------------
# 2. Data. Preserve the timing of the forecast and of the outcome.
# ----------------------------------------------------------------------
def period_table(daily, freq="M", log=False):
    """Collapse a daily price Series to monthly, quarterly or annual observations.

    Check n and last_date against the trading calendar. For log=True,
    take logs before averaging, so both avg and eop are in log units.
    """
    if freq not in ("M", "Q", "Y"):
        raise ValueError("Choose M, Q or Y")
    if not isinstance(daily.index, pd.DatetimeIndex) or daily.empty:
        raise ValueError("Supply daily prices with a DatetimeIndex")
    dates = daily.index.normalize()
    if dates.hasnans or dates.has_duplicates or not dates.is_monotonic_increasing:
        raise ValueError("Use unique daily dates in increasing order")

    prices = daily.astype(float)
    if not np.isfinite(prices).all() or (log and (prices <= 0).any()):
        raise ValueError("Supply finite prices and positive prices for logs")
    if log:
        prices = np.log(prices)

    period = dates.to_period(freq).rename("period")
    data = pd.DataFrame({"price": prices, "date": dates})
    return data.groupby(period).agg(
        avg=("price", "mean"),
        eop=("price", "last"),
        n=("price", "size"),
        last_date=("date", "last"),
    )


def align(table, h=1):
    """Match a forecast made at t to the average at t+h, before dropping missing forecasts."""
    periods = table.index
    if not isinstance(h, (int, np.integer)) or not 1 <= h < len(table):
        raise ValueError("Use a positive integer horizon shorter than the sample")
    if not isinstance(periods, pd.PeriodIndex) or periods.hasnans or periods.freq.n != 1:
        raise ValueError("Supply a PeriodIndex with a single period per step")
    if not np.all(np.diff(periods.asi8) == 1):
        raise ValueError("Use consecutive periods in increasing order")
    if not np.isfinite(table[["avg", "eop"]].to_numpy(dtype=float)).all():
        raise ValueError("Resolve missing averages or closes")

    origins = table.iloc[:-h].copy()
    origins["target_period"] = periods[h:]
    origins["target"] = table["avg"].to_numpy()[h:]
    return origins


# ----------------------------------------------------------------------
# 3. Trading. Keep one position and change only the assumed entry price.
# ----------------------------------------------------------------------
def rw_trade(table, cost=0.10, forecast=None):
    """One period ahead, using the original price table before alignment.

    By default go long when eop exceeds avg and short when it falls below.
    To trade on your model, supply its forecast column name. In that case
    the signal is sign(forecast - eop) for both entries. Exit at the next
    average by unwinding equal amounts each day.
    """
    if not math.isfinite(cost) or cost < 0:
        raise ValueError("Trading cost must be nonnegative")
    data = align(table, h=1)
    signal = data.eop - data.avg
    if forecast is not None:
        data = data.dropna(subset=[forecast])
        if data.empty or not np.isfinite(data[forecast]).all():
            raise ValueError("Supply at least one usable forecast and no infinities")
        signal = data[forecast] - data.eop

    position = np.sign(signal)
    traded = position != 0
    results = {}
    for entry in ("avg", "eop"):
        error = data.target - data[entry]
        profit = (position * error)[traded]
        # A flat outcome pays costs but gives no directional score.
        calls = profit[profit != 0]
        hits = (calls > 0).sum()
        gross = profit.mean()
        results[entry] = {
            "MSFE": (error**2).mean(),
            "MAE": error.abs().mean(),
            "Direction_pct": 100 * hits / len(calls) if len(calls) else math.nan,
            "Gross": gross,
            "Net": gross - cost,
            "Trades": len(profit),
            "Hits": hits,
            "Calls": len(calls),
        }
    return pd.DataFrame(results)


def rw_report(results):
    """Display either comparison, keeping full precision until the last step."""
    print(f"{'':16} {'Past average':>14} {'Last close':>14}")
    for name, row in results.iterrows():
        digits = 0 if name in ("Hits", "Calls", "Trades") else 4
        print(f"{name:16} {row.avg:14.{digits}f} {row.eop:14.{digits}f}")

    avg, eop = results.avg, results.eop
    if avg.MSFE > 0 and avg.MAE > 0:
        print(
            f"Error reduction from the close   MSFE {1 - eop.MSFE/avg.MSFE:.1%}   "
            f"MAE {1 - eop.MAE/avg.MAE:.1%}"
        )
    print(
        f"Past average minus close   Direction {avg.Direction_pct - eop.Direction_pct:+.1f} pp   "
        f"Gross profit {avg.Gross - eop.Gross:+.2f}"
    )


# ----------------------------------------------------------------------
# 4. Forecast evaluation. Hold the model forecast fixed across benchmarks.
# ----------------------------------------------------------------------
def score(a, forecast="forecast", reference="eop"):
    """Score an aligned table. A relative error below one favors the model."""
    if reference not in ("eop", "avg"):
        raise ValueError("Choose eop or avg")
    model = a[forecast] if isinstance(forecast, str) else forecast
    if not isinstance(model, pd.Series) or not model.index.equals(a.index):
        raise ValueError("Index the model forecast by the aligned forecast origins")
    data = pd.DataFrame({"target": a.target, "model": model, "base": a[reference]}).dropna()
    if data.empty or not np.isfinite(data.to_numpy(dtype=float)).all():
        raise ValueError("No matched forecasts or non-finite values")

    # Compare the model and benchmark on exactly the same dates.
    error = data.target - data.model
    change = data.target - data.base
    msfe = (error**2).mean()
    mae = error.abs().mean()
    base_msfe = (change**2).mean()
    base_mae = change.abs().mean()

    # Both changes start at the chosen reference price.
    prediction = data.model - data.base
    calls = (prediction != 0) & (change != 0)
    correct = np.sign(prediction[calls]) == np.sign(change[calls])
    return {
        "n": len(data),
        "msfe": float(msfe),
        "reference_msfe": float(base_msfe),
        "ratio": float(msfe / base_msfe) if base_msfe else math.nan,
        "mae": float(mae),
        "reference_mae": float(base_mae),
        "mae_ratio": float(mae / base_mae) if base_mae else math.nan,
        "hits": int(correct.sum()),
        "calls": len(correct),
        "mda": float(correct.mean()) if len(correct) else math.nan,
    }


# ----------------------------------------------------------------------
# 5. One-step diagnostics. Test the restrictions in Section 7.
# ----------------------------------------------------------------------
def diagnostics(table, log=False):
    """With log=True, use averages of log prices and log closing prices."""
    data = align(table)
    if not log and (data[["avg", "eop"]] == 0).any().any():
        raise ValueError("Growth requires nonzero denominators")

    def change(price, base):
        return price - base if log else price / base - 1

    growth = change(data.target, data.avg)
    gap = change(data.eop, data.avg)
    relative = change(data.target, data.eop)
    sample = pd.DataFrame(
        {
            "g": growth,
            "gap": gap,
            "lag_g": growth.shift(),
            "z": relative,
            "lag_z": relative.shift(),
        }
    ).iloc[1:]

    # The regression on lagged growth alone is descriptive.
    return {
        "naive": _regression(sample, "g", ["lag_g"]),
        "gap": _regression(sample, "g", ["gap", "lag_g"], [0, 1, 0]),
        "relative": _regression(sample, "z", ["lag_z"], [0, 0]),
    }


def _regression(data, outcome, predictors, null=None):
    """OLS estimates and an HC1 Wald test of all coefficients when requested."""
    y = data[outcome].to_numpy()
    x = np.column_stack([np.ones(len(data)), data[predictors]])
    n, k = x.shape
    if n <= k or np.linalg.matrix_rank(x) < k:
        raise ValueError("Insufficient observations or variation for this regression")
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    result = {"coef": dict(zip(["constant"] + predictors, beta.tolist()))}
    if null is None:
        return result

    residuals = y - x @ beta
    influence = np.linalg.pinv(x) * residuals
    covariance = (influence @ influence.T) * n / (n - k)
    if np.linalg.matrix_rank(covariance) < k:
        raise ValueError("Singular covariance for diagnostics")
    difference = beta - null
    wald = max(0.0, float(difference @ np.linalg.solve(covariance, difference)))

    # Exact chi-square upper tails for the two sets of restrictions, without SciPy.
    half = wald / 2
    if k == 2:
        p_value = math.exp(-half)
    elif k == 3:
        p_value = math.erfc(math.sqrt(half)) + 2 * math.sqrt(half / math.pi) * math.exp(-half)
    else:
        raise ValueError("Expected two or three joint restrictions")
    return {**result, "wald": wald, "p_value": p_value}

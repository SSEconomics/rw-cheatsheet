"""Check the cheat sheet using simulated daily prices. NumPy only.

Run python code/verify.py --days 21 to compare theory with simulated moments.
Run python code/verify.py --wti for a separate check using the archived WTI data.
"""

import argparse
import csv
from pathlib import Path
import math
import numpy as np


# 1. Population values for a driftless daily random walk.
def theory(n):
    """Independent N(0,1) daily increments and n prices per period."""
    if n < 2:
        raise ValueError("Use at least two days for the direction experiment")
    # A = period average, C = closing price.
    # X = C[t] - A[t]. Z = A[t+1] - C[t]. X and Z are independent.
    vx = (n - 1) * (2 * n - 1) / (6 * n)
    vz = (n + 1) * (2 * n + 1) / (6 * n)
    v = vx + vz
    r = vz / v
    rho = (n * n - 1) / (6 * n * v)
    q = 0.5 + math.asin(math.sqrt(vx / v)) / math.pi
    return {
        # Forecast errors, direction and alternative benchmarks
        "next average MSFE using past average": v,
        "next average MSFE using last close": vz,
        "next average MAE using past average": math.sqrt(2 * v / math.pi),
        "next average MAE using last close": math.sqrt(2 * vz / math.pi),
        "close MSFE / previous-average MSFE": r,
        "reduction in MSFE": 1 - r,
        "lag-one correlation of average changes": rho,
        "lag-two correlation of average changes": 0.0,
        "lag-one correlation of close changes": 0.0,
        "direction from average": q,
        "direction from close": 0.5,
        "midpoint MSFE / previous-average MSFE": r + (1 - r) / 4,
        "midpoint MSFE / close MSFE": 1 + vx / (4 * vz),
        "best linear gain from past averages": (1 - math.sqrt(1 - 4 * rho * rho)) / 2,
        "last average change MSFE / close MSFE": 2 * (1 - rho) / r,
        "last close change MSFE / zero MSFE": 2.0,
        # Unpredictability of changes measured from the last daily price
        "one-step mean error (standardized)": 0.0,
        "two-step mean error (standardized)": 0.0,
        "close error on gap": 0.0,
        "two-step close error on gap": 0.0,
        "average change on gap": 1.0,
        "later incremental change on gap": 0.0,
        "joint regression constant (standardized)": 0.0,
        # Joint restrictions and the variance of the closing-price gap
        "joint regression gap slope": 1.0,
        "joint regression lag slope": 0.0,
        "relative change lag slope": 0.0,
        "covariance of gap and previous change / variance": rho,
        "gap share of average change variance": vx / v,
        # The fixed trading signal. Both entries use the same position.
        "fixed signal, direction from close": 0.5,
        "gross profit from average (daily SD units)": math.sqrt(2 * vx / math.pi),
        "gross profit from close (daily SD units)": 0.0,
    }


# 2. Simulate daily paths separately from the formulas above.
def simulate(n, paths, seed):
    # Generate each period from the actual daily shocks, in bounded batches.
    rng = np.random.default_rng(seed)
    a, c = np.empty((10, paths)), np.empty((10, paths))
    # Day 1 enters every daily price. Day n enters only the last price.
    weights = np.arange(n, 0, -1) / n
    for t in range(len(a)):
        for start in range(0, paths, 4096):
            ix = slice(start, min(paths, start + 4096))
            shocks = rng.standard_normal((ix.stop - start, n))
            origin = c[t - 1, ix] if t else 0.0
            a[t, ix] = origin + np.einsum("ij,j->i", shocks, weights)
            c[t, ix] = origin + shocks.sum(axis=1)
    # All regressions in this experiment are in differences, not ratios.
    # On a log scale A is the mean log price.
    # Period 7 is the forecast origin. Periods 8 and 9 supply outcomes.
    x = c[7] - a[7]  # Closing price gap known at the origin
    z = a[8] - c[7]  # Next average minus the last close
    z2 = a[9] - c[7]
    d = a[8] - a[7]  # Next average minus the current average
    lag = a[7] - a[6]
    dc, lc = c[8] - c[7], c[7] - c[6]
    midpoint = z + 0.5 * x  # Forecast error of the midpoint rule

    def mse(u):
        return np.mean(u * u)

    def slope(y, v):
        return np.mean((y - y.mean()) * (v - v.mean())) / v.var()

    def corr(y, v):
        return np.corrcoef(y, v)[0, 1]

    def reg(y, *xs):
        m = np.column_stack([np.ones(paths), *xs])
        b = np.linalg.lstsq(m, y, rcond=None)[0]
        return b, 1 - (y - m @ b).var() / y.var()

    coef, _ = reg(d, x, lag)
    # Six lags approximate the infinite-history linear forecast.
    _, gain = reg(d, *[a[t] - a[t - 1] for t in range(2, 8)])
    return {
        # Forecast errors, direction and alternative benchmarks
        "next average MSFE using past average": mse(d),
        "next average MSFE using last close": mse(z),
        "next average MAE using past average": np.mean(abs(d)),
        "next average MAE using last close": np.mean(abs(z)),
        "close MSFE / previous-average MSFE": mse(z) / mse(d),
        "reduction in MSFE": 1 - mse(z) / mse(d),
        "lag-one correlation of average changes": corr(d, lag),
        "lag-two correlation of average changes": corr(d, a[6] - a[5]),
        "lag-one correlation of close changes": corr(dc, lc),
        "direction from average": np.mean(x * d > 0),
        "direction from close": np.mean(-x * z > 0),
        "midpoint MSFE / previous-average MSFE": mse(midpoint) / mse(d),
        "midpoint MSFE / close MSFE": mse(midpoint) / mse(z),
        "best linear gain from past averages": gain,
        "last average change MSFE / close MSFE": mse(d - lag) / mse(z),
        "last close change MSFE / zero MSFE": mse(dc - lc) / mse(dc),
        # Unpredictability of changes measured from the last daily price
        "one-step mean error (standardized)": z.mean() / z.std(),
        "two-step mean error (standardized)": z2.mean() / z2.std(),
        "close error on gap": slope(z, x),
        "two-step close error on gap": slope(z2, x),
        "average change on gap": slope(d, x),
        "later incremental change on gap": slope(a[9] - a[8], x),
        "joint regression constant (standardized)": coef[0] / d.std(),
        # Joint restrictions and the variance of the closing-price gap
        "joint regression gap slope": coef[1],
        "joint regression lag slope": coef[2],
        "relative change lag slope": slope(z, a[7] - c[6]),
        "covariance of gap and previous change / variance": slope(x, lag),
        "gap share of average change variance": mse(x) / mse(d),
        # The fixed trading signal. Both entries use the same position.
        "fixed signal, direction from close": np.mean(x * z > 0),
        "gross profit from average (daily SD units)": np.mean(np.sign(x) * d),
        "gross profit from close (daily SD units)": np.mean(np.sign(x) * z),
    }


# 3. Reproduce the historical illustration directly from the two price columns.
def wti():
    """Keep the same position when changing the hypothetical entry price."""
    with (Path(__file__).resolve().parents[1] / "examples/wti.csv").open() as f:
        rows = list(csv.DictReader(f))
    avg = np.array([float(row["avg"]) for row in rows])
    close = np.array([float(row["eop"]) for row in rows])
    position = np.sign(close[:-1] - avg[:-1])
    profit_a = position * (avg[1:] - avg[:-1])
    profit_c = position * (avg[1:] - close[:-1])
    np.testing.assert_allclose(profit_a - profit_c, abs(close[:-1] - avg[:-1]))
    for label, profit in [("Past average", profit_a), ("Last close", profit_c)]:
        wins = (profit > 0).sum()
        calls = (profit != 0).sum()
        print(
            f"{label:13} {wins}/{calls} ({wins/calls:.1%}), "
            f"mean gross profit ${profit[position!=0].mean():.2f} per barrel"
        )
    print(f"Difference ${(profit_a-profit_c)[position!=0].mean():.2f} per barrel")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=21, choices=range(2, 253), metavar="2..252")
    parser.add_argument("--paths", type=int, default=100000)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument(
        "--wti", action="store_true", help="Show the fixed-signal WTI illustration only"
    )
    args = parser.parse_args()
    if args.wti:
        wti()
        raise SystemExit(0)
    if args.paths < 20000:
        parser.error("Use at least 20,000 paths")
    expected = theory(args.days)
    observed = simulate(args.days, args.paths, args.seed)
    print(f"{args.days} daily observations, {args.paths:,} Gaussian paths, seed {args.seed}")
    print(f"{'Check':49} {'Theory':>9} {'Simulated':>10}")
    passed = 0
    if expected.keys() != observed.keys():
        raise ValueError("The theory and simulation report different statistics")
    for label, value in expected.items():
        got = observed[label]
        # Monte Carlo tolerance, allowing for higher slope variance for short periods.
        tol = 0.025 * max(1, abs(value)) * math.sqrt(100000 / args.paths)
        if "on gap" in label or "gap slope" in label:
            tol *= max(1, math.sqrt(6 / args.days))
        if label.startswith("gross profit"):
            # The standard error of the payoff grows with the period length.
            tol = 5 * math.sqrt((2 * args.days * args.days + 1) / (3 * args.days * args.paths))
        ok = abs(got - value) < tol
        print(f"{label:49} {value:9.4f} {got:10.4f}  {'PASS' if ok else 'FAIL'}")
        passed += int(ok)
    print(f"{passed}/{len(expected)} checks passed")
    raise SystemExit(int(passed != len(expected)))

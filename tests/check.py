"""Run from the repository root with python tests/check.py."""

from pathlib import Path
import sys
import unittest
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "code"))
from rw_benchmarks import align, score, diagnostics, period_table, rw_calculator, rw_trade
from verify import theory


def prices(market="wti"):
    x = pd.read_csv(f"examples/{market}.csv")
    x.index = pd.PeriodIndex(x.pop("period"), freq="M")
    x["forecast"] = (x.avg + x.eop) / 2
    return x


class Checks(unittest.TestCase):
    def test_tables(self):
        for market, n, avg, eop, hits_a, hits_c in [
            ("wti", 490, 0.72190127096, 1.19759458604, (353, 490), (229, 490)),
            ("brent", 473, 0.74142356245, 1.16268902650, (348, 471), (200, 469)),
        ]:
            a = align(prices(market))
            self.assertEqual(len(a), n)
            for reference, ratio, hits in [("avg", avg, hits_a), ("eop", eop, hits_c)]:
                s = score(a, reference=reference)
                self.assertAlmostEqual(s["ratio"], ratio, places=9)
                self.assertEqual((s["hits"], s["calls"]), hits)
            self.assertEqual(score(a, "eop")["ratio"], 1)
            self.assertTrue(np.isnan(score(a, "eop")["mda"]))

    def test_dates(self):
        x = prices()
        x.iloc[3, x.columns.get_loc("forecast")] = np.nan
        for h in [1, 3, 12]:
            a = align(x, h)
            self.assertTrue((a.index + h == a.target_period).all())
            np.testing.assert_array_equal(a.target, x.avg.iloc[h:])
            self.assertEqual(score(a)["n"], len(x) - h - 1)
            self.assertRaises(ValueError, score, a, a.forecast.iloc[::-1])
        for h in [0, 1.5, -1, len(x)]:
            self.assertRaises(ValueError, align, x, h)
        for bad in [x.drop(x.index[2]), x.iloc[::-1], pd.concat([x, x.tail(1)])]:
            self.assertRaises(ValueError, align, bad)

    def test_daily(self):
        p = pd.Series(
            [90.0, 100.0, 99.0, 103.0],
            pd.to_datetime(["2020-01-02", "2020-01-31", "2020-02-03", "2020-02-28"]),
        )
        x = period_table(p)
        self.assertEqual(x.avg.tolist(), [95.0, 101.0])
        self.assertEqual(x.eop.tolist(), [100.0, 103.0])
        self.assertAlmostEqual(period_table(p, log=True).avg.iloc[0], np.log(9000) / 2)
        self.assertRaises(ValueError, period_table, -p, log=True)
        self.assertRaises(ValueError, period_table, p[::-1])
        self.assertRaises(ValueError, period_table, p.iloc[[0, 0, 2]])
        self.assertRaises(ValueError, period_table, p.replace(90, np.nan))
        self.assertEqual(len(period_table(p, freq="Q")), 1)

    def test_tests(self):
        d = diagnostics(prices())
        self.assertAlmostEqual(d["gap"]["p_value"], 0.06484129371339)
        self.assertAlmostEqual(d["relative"]["p_value"], 0.014387721344)
        result = diagnostics(np.log(prices()), log=True)
        self.assertTrue(0 <= result["gap"]["p_value"] <= 1)

    def test_calculator(self):
        # Sum daily shock weights independently of the closed-form variances.
        for n in range(2, 253):
            sigma = 1.70
            cost = 0.23
            table = rw_calculator(n, sigma, cost)
            gap = sum((sigma * k / n) ** 2 for k in range(1, n))
            news = gap + sigma**2
            rate = 50 + 100 * np.arctan(np.sqrt(gap / news)) / np.pi
            np.testing.assert_allclose(table.loc["MSFE"], [gap + news, news])
            np.testing.assert_allclose(table.loc["MAE"], np.sqrt(2 * table.loc["MSFE"] / np.pi))
            np.testing.assert_allclose(table.loc["Direction_pct"], [rate, 50])
            np.testing.assert_allclose(table.loc["Gross"], [np.sqrt(2 * gap / np.pi), 0])
            np.testing.assert_allclose(table.loc["Net"], table.loc["Gross"] - cost)
        for inputs in [(1, 1, 0.1), (2.1, 1, 0.1), (21, 0, 0.1), (21, 1, -0.1)]:
            self.assertRaises(ValueError, rw_calculator, *inputs)

    def test_same_position(self):
        for market, hits, calls, profit in [
            ("wti", [353, 261], [490, 490], [2.227774489796, 0.368815306122]),
            ("brent", [348, 269], [471, 469], [2.384156303715, 0.447850571231]),
        ]:
            x = prices(market)
            result = rw_trade(x)
            np.testing.assert_equal(result.loc["Hits"].to_numpy(), hits)
            np.testing.assert_equal(result.loc["Calls"].to_numpy(), calls)
            np.testing.assert_allclose(result.loc["Gross"], profit)
            np.testing.assert_allclose(result.loc["Net"], np.array(profit) - 0.10)
            # The midpoint is on the opposite side of the close from the gap signal.
            custom = rw_trade(x, forecast="forecast")
            np.testing.assert_allclose(custom.loc["Gross"], -result.loc["Gross"])
            for ref in ("avg", "eop"):
                sc = score(align(x), reference=ref)
                self.assertAlmostEqual(sc["reference_mae"], result.loc["MAE", ref])
                self.assertAlmostEqual(sc["reference_msfe"], result.loc["MSFE", ref])
                self.assertAlmostEqual(sc["mae_ratio"], sc["mae"] / sc["reference_mae"])

    def test_timing(self):
        x = pd.DataFrame(
            {
                "avg": [95.0, 99.0, 101.0, 100.0],
                "eop": [100.0, 101.0, 101.0, 100.0],
                "forecast": [102.0, np.nan, 101.0, 100.0],
            },
            index=pd.period_range("2020-01", periods=4, freq="M"),
        )
        # First trade gives +4 from the average and -1 from the close.
        # Second trade breaks even from the close. Third has no position.
        result = rw_trade(x, cost=0.10)
        np.testing.assert_allclose(result.loc["Trades"], [2, 2])
        np.testing.assert_allclose(result.loc["Calls"], [2, 1])
        np.testing.assert_allclose(result.loc["Gross"], [3, -0.5])
        np.testing.assert_allclose(result.loc["Net"], [2.9, -0.6])
        custom = rw_trade(x, forecast="forecast")
        np.testing.assert_allclose(custom.loc["Gross"], [4, -1])
        self.assertEqual(score(align(x))["n"], 2)
        x["eop"] = x.avg
        self.assertTrue(rw_trade(x).loc[["Gross", "Direction_pct"]].isna().all().all())
        x["avg"] = x["eop"] = 100
        s = score(align(x))
        self.assertTrue(np.isnan(s["mae_ratio"]) and np.isnan(s["ratio"]))

    def test_theory(self):
        d = theory(21)
        self.assertAlmostEqual(d["direction from average"], 0.7386350081)
        self.assertAlmostEqual(d["reduction in MSFE"], 0.4643261608)
        self.assertAlmostEqual(d["lag-one correlation of average changes"], 0.24915062287656)


if __name__ == "__main__":
    unittest.main()

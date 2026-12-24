"""Run from the project folder:  python -m unittest discover -s tests -v"""
import math
import sqlite3
import statistics
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import chay_sql
import kiem_tra_bo_sung
import phan_tich
import sinh_du_lieu
import spc


def range_cdf(w, n):
    """P(range of n standard normal values <= w), by numerical integration."""
    x = np.linspace(-9, 9, 6001)
    cdf = lambda v: 0.5 * (1 + np.array([math.erf(a / math.sqrt(2)) for a in v]))
    pdf = np.exp(-x * x / 2) / math.sqrt(2 * math.pi)
    return float(np.trapezoid(n * pdf * (cdf(x + w) - cdf(x)) ** (n - 1), x))


def slow_rules(z):
    """The run rules again, written point by point, to check the fast version."""
    out = {k: [] for k in ("W1", "W2", "W3", "W4", "N3")}
    for i in range(len(z)):
        def side(line, need, window):
            last = z[max(0, i - window + 1): i + 1]
            return (z[i] > line and sum(v > line for v in last) >= need) or \
                   (z[i] < -line and sum(v < -line for v in last) >= need)
        out["W1"].append(abs(z[i]) > 3)
        out["W2"].append(side(2, 2, 3))
        out["W3"].append(side(1, 4, 5))
        out["W4"].append(side(0, 8, 8))
        six = z[i - 5: i + 1] if i >= 5 else []
        pairs = list(zip(six, six[1:]))
        out["N3"].append(bool(pairs) and (all(a < b for a, b in pairs) or all(a > b for a, b in pairs)))
    return out


class Constants(unittest.TestCase):
    def test_d2_a2_d4_from_the_range_distribution(self):
        w = np.linspace(0, 9, 451)
        tail = np.array([1 - range_cdf(v, 5) for v in w])
        d2 = np.trapezoid(tail, w)                                  # mean of the range
        d3 = math.sqrt(np.trapezoid(2 * w * tail, w) - d2 ** 2)     # its standard deviation
        self.assertAlmostEqual(d2, spc.D2, delta=0.0005)
        self.assertAlmostEqual(3 / (d2 * math.sqrt(5)), spc.A2, delta=0.0005)
        self.assertAlmostEqual(1 + 3 * d3 / d2, spc.D4, delta=0.001)
        self.assertLess(1 - 3 * d3 / d2, 0)                         # negative, so D3 = 0

    def test_r_chart_false_alarm_rate_is_not_0_27_percent(self):
        self.assertAlmostEqual(1 - range_cdf(spc.D4 * spc.D2, 5), 0.0046, delta=0.0002)


class Limits(unittest.TestCase):
    def test_worked_by_hand(self):
        # means 10, 11, 12 -> grand mean 11;  ranges 4, 2, 6 -> R-bar 4
        groups = [[8, 9, 10, 11, 12], [10, 11, 11, 11, 12], [9, 12, 12, 12, 15]]
        lim = spc.phase1_limits(groups)
        self.assertAlmostEqual(lim.center, 11)
        self.assertAlmostEqual(lim.rbar, 4)
        self.assertAlmostEqual(lim.x_limits[0], 11 - 0.577 * 4)     # 8.692
        self.assertAlmostEqual(lim.x_limits[1], 13.308)
        self.assertAlmostEqual(lim.r_limits[1], 8.456)
        self.assertAlmostEqual(lim.sigma, 4 / 2.326)


class Rules(unittest.TestCase):
    def points(self, rule, z):
        return (np.flatnonzero(spc.rule_signals(z)[rule]) + 1).tolist()

    def test_simple_patterns(self):
        self.assertEqual(self.points("W1", [0, 3.0, 3.1, -3.1]), [3, 4])          # exactly 3 is not beyond
        self.assertEqual(self.points("W2", [0, 2.1, 0, 2.1, 0]), [4])
        self.assertEqual(self.points("W2", [0, 2.1, 0, -2.1, 0]), [])             # opposite sides
        self.assertEqual(self.points("W3", [1.1, 1.1, 0, 1.1, 1.1]), [5])
        self.assertEqual(self.points("W4", [0.1] * 9), [8, 9])
        self.assertEqual(self.points("W4", [0.1] * 7 + [-0.1]), [])
        self.assertEqual(self.points("N3", [0, 1, 2, 3, 4, 5]), [6])
        self.assertEqual(self.points("N3", [0, 1, 2, 3, 4, 4]), [])               # a tie is not a rise

    def test_r_rule(self):
        found = spc.rule_signals([0, 0], r_ratio=[2.114, 2.12])
        self.assertEqual(found["R1"].tolist(), [False, True])

    def test_fast_version_equals_slow_version(self):
        rng = np.random.default_rng(1)
        for z in rng.normal(0.4, 1.3, (20, 200)):
            fast, slow = spc.rule_signals(z), slow_rules(z.tolist())
            for rule in slow:
                self.assertEqual(fast[rule].tolist(), slow[rule], rule)


class RunLength(unittest.TestCase):
    def test_exact_arl_equals_published_values(self):
        # Champ & Woodall 1987, Table 1 (reproduced in the R package spc); W1-W4: NIST handbook
        published = {("W1",): 370.40, ("W1", "W2"): 225.44, ("W1", "W3"): 166.05, ("W1", "W4"): 152.73,
                     ("W1", "W2", "W3", "W4"): 91.75}
        for rules, arl in published.items():
            self.assertAlmostEqual(kiem_tra_bo_sung.exact_arl(rules), arl, delta=0.006)


class Capability(unittest.TestCase):
    def test_nist_example(self):
        # https://www.itl.nist.gov/div898/handbook/pmc/section1/pmc16.htm : LSL 8, USL 20, mean 16, s 2
        cp, cpk = spc.capability_index(16, 2, 8, 20)
        self.assertAlmostEqual(cp, 1.0)
        self.assertAlmostEqual(cpk, 0.6667, places=4)

    def test_against_plain_python(self):
        rng = np.random.default_rng(2)
        groups = np.round(rng.normal(30.01, 0.04, (30, 5)), 3).tolist()
        values = [v for g in groups for v in g]
        mean = statistics.fmean(values)
        within = statistics.fmean(max(g) - min(g) for g in groups) / 2.326
        overall = statistics.stdev(values)
        got = spc.capability(groups, 29.85, 30.15)
        self.assertAlmostEqual(got["Cpk"], min((30.15 - mean) / (3 * within), (mean - 29.85) / (3 * within)))
        self.assertAlmostEqual(got["Ppk"], min((30.15 - mean) / (3 * overall), (mean - 29.85) / (3 * overall)))


class Database(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con = sinh_du_lieu.build(":memory:")
        cls.sql = chay_sql.load_queries()
        cls.python = {name: phan_tich.analyse_machine(cls.con, i)
                      for i, name in cls.con.execute("SELECT * FROM machine").fetchall()}

    @classmethod
    def tearDownClass(cls):
        cls.con.close()

    def test_same_data_every_time_and_valid_keys(self):
        again = sinh_du_lieu.build(":memory:")
        query = "SELECT * FROM measurement ORDER BY subgroup_id, sample_no"
        self.assertEqual(self.con.execute(query).fetchall(), again.execute(query).fetchall())
        again.close()
        self.assertEqual(self.con.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM measurement").fetchone()[0], 3600)
        self.assertEqual(chay_sql.run(self.con, self.sql["q8_incomplete_groups"])[1], [])

    def test_sql_limits_equal_python_limits(self):
        for name, _, lcl, center, ucl, rbar, ucl_r in chay_sql.run(self.con, self.sql["q3_phase1_limits"])[1]:
            lim = self.python[name]["limits"]
            for a, b in ((lcl, lim["x_limits"][0]), (center, lim["center"]), (ucl, lim["x_limits"][1]),
                         (rbar, lim["rbar"]), (ucl_r, lim["r_limits"][1])):
                self.assertAlmostEqual(a, b, delta=0.00001)

    def test_sql_alarms_equal_python_alarms(self):
        sql = {(row[0], row[1]) for row in chay_sql.run(self.con, self.sql["q4_before_alarm"])[1]}
        python = set()
        for name, res in self.python.items():
            groups = sorted(set(res["signal_groups"]["W1"]) | set(res["signal_groups"]["R1"]))
            first_of_day = {}
            for g in groups:
                first_of_day.setdefault((g - 1) // sinh_du_lieu.GROUPS_PER_DAY, g)
            python |= {(name, g) for g in first_of_day.values()}
        self.assertEqual(sql, python)

    def test_phase1_check_sql_equals_python(self):
        sql = {(row[0], row[1], row[5]) for row in chay_sql.run(self.con, self.sql["q9_phase1_check"])[1]}
        python = {(name, g, chart) for name, res in self.python.items()
                  for rule, chart in (("W1", "X"), ("R1", "R")) for g in res["phase1_signals"][rule]}
        self.assertEqual(sql, python)
        for res in self.python.values():
            steps = res["phase1_if_removed"]
            self.assertEqual(steps[0]["limits"], res["limits"])                     # nothing removed
            self.assertEqual(steps[0]["phase2_rules"], res["rules"])
            self.assertEqual(steps[-1]["outside"], {"x": [], "r": []})              # the loop ends when clean

    def test_missing_reading_is_found(self):
        con = sinh_du_lieu.build(":memory:")
        con.execute("DELETE FROM measurement WHERE subgroup_id = 7 AND sample_no = 3")
        self.assertEqual(chay_sql.run(con, self.sql["q8_incomplete_groups"])[1], [(7, 1, 4)])
        with self.assertRaises(ValueError):
            phan_tich.load_groups(con, 1)
        con.close()

    def test_sql_run_of_8_equals_python(self):
        points = {name: 0 for name in self.python}
        for name, _, _, count in chay_sql.run(self.con, self.sql["q5_run_of_8"])[1]:
            points[name] += count
        self.assertEqual(points, {n: len(r["signal_groups"]["W4"]) for n, r in self.python.items()})


if __name__ == "__main__":
    unittest.main()

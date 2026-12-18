import calendar
import importlib.util
import unittest
from unittest.mock import patch

import run_history as history
from discovery.symbolic import evaluate_pair, load


def model(name):
    return load(history.HERE / "cases" / f"{name}.json")


class HistoryTests(unittest.TestCase):
    def test_offline_replay(self):
        with patch.object(history, "analyze", side_effect=AssertionError):
            rows = history.run()["cases"]
        self.assertEqual(len(rows), 5)
        for row in rows.values():
            self.assertNotEqual(row["before"], row["expected"])
            self.assertEqual(row["after"], row["expected"])

    def test_upstream_references(self):
        keys = load(history.HERE / "oracle.json")
        self.assertEqual(len({v["commit"] for v in keys.values()}), 5)
        for row in keys.values():
            self.assertRegex(row["commit"], r"^https://github\.com/[\w.-]+/[\w.-]+/commit/[0-9a-f]{40}$")
            self.assertRegex(row["test"], r"^.+#.+$")

    def test_catches_stale_or_inadequate_choices(self):
        case = model("guava-layout")
        key = load(history.HERE / "oracle.json")[case["name"]]
        for bad in (dict(key, expected=False), dict(key, expected=2),
                    dict(key, reconstructed_before=0), dict(key, refinement="True"),
                    dict(key, inputs={"columns": 1, "occupied": 1})):
            with self.subTest(key=bad), self.assertRaises(ValueError):
                history.replay(case, bad)
        for bad in (dict(case, before=case["after"]), dict(case, ensures="result == 1"),
                    dict(case, change="before == after")):
            with self.subTest(case=bad), self.assertRaises(ValueError):
                history.replay(bad, key)

    def test_half_day_boundaries(self):
        case = model("commons-half-day")
        for h in range(24):
            self.assertEqual(evaluate_pair(case, {"hour": h}),
                             (12 * ((h + 5) // 12), 12 * ((h + 6) // 12)))

    def test_duration_signed_overflow_and_ties(self):
        case = model("go-duration")
        for unit in (1, 2, 3, 2**62, 2**62 + 1, 3 * 2**61, 2**63 - 1):
            for d in (0, unit // 2, (unit - 1) // 2, min(2**62, unit - 1), unit - 1):
                signed = int.from_bytes((2 * d).to_bytes(8, "big"), "big", signed=True)
                pair = evaluate_pair(case, {"duration": d, "quantum": unit})
                self.assertEqual(pair, (unit if signed >= unit else 0,
                                        unit * ((d + unit // 2) // unit)))

    def test_power_ten_entire_slice(self):
        case = model("go-power-ten")
        for n in range(1, 1100):
            old = 1
            while n // old > 10:
                old *= 10
            self.assertEqual(evaluate_pair(case, {"n": n}), (old, 10 ** (len(str(n)) - 1)))

    def test_guava_threshold_and_signed_area(self):
        case = model("guava-layout")
        for c in (2, 3, 4, 32767, 32768, 32769, 65535, 65536):
            area = 65536 * c
            signed = (area + 2**31) % 2**32 - 2**31
            for k in (65536, 65537, 98304, 98305, 131070, 131072):
                self.assertEqual(evaluate_pair(case, {"columns": c, "occupied": k}),
                                 (int(2 * k > signed), int(2 * k > area)))

    def test_set_year_keeps_october_day(self):
        case = model("moment-october")
        for year in range(1900, 2100):
            for day in (1, 4, 31):
                inputs = {"year": year, "target": 2004, "day": day}
                self.assertEqual(evaluate_pair(case, inputs),
                                 (20041031 if calendar.isleap(year) else 20041000 + day,
                                  20041000 + day))

    def test_unknown_cannot_pass(self):
        report = {"queries": {k: {"status": "sat" if k in history.SAT["broad"] else "unsat"}
                              for k in history.QUERIES}}
        report["queries"]["after_violation"]["status"] = "unknown"
        with patch.object(history, "analyze", return_value=report), self.assertRaises(ValueError):
            history.solve_case(model("go-duration"), "broad")

    @unittest.skipUnless(importlib.util.find_spec("z3"), "requires optional z3-solver")
    def test_live_solver(self):
        for row in history.run(solve=True)["cases"].values():
            self.assertEqual(row["broad"]["status"], "pass")
            self.assertEqual(row["refined"]["status"], "fail")
            self.assertIn("witness", row["refined"]["queries"]["before_violation"])


if __name__ == "__main__":
    unittest.main()

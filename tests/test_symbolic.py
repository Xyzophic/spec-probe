from contextlib import redirect_stdout, redirect_stderr
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import symbolic
from discovery.symbolic import Model, analyze, evaluate_pair, load

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo/symbolic"
BASE = dict(name="same", bits=8, inputs=["x"], before="x", after="x",
            ensures="result == x", change="before == after")


class TestModel(unittest.TestCase):
    def test_schema(self):
        for override in (dict(inputs=[]), dict(inputs=["x", "x"]), dict(bits=7),
                         dict(inputs=["result"]), dict(inputs=["A"]), dict(inputs=["if"]),
                         dict(inputs=["x", "y", "a", "b", "c", "d", "e"]),
                         dict(other="oops"), dict(requires="result == 0"),
                         dict(ensures="after == 0"), dict(change="result == before"),
                         dict(after=True), dict(name="\x1b"), dict(ensures="1")):
            with self.subTest(override=override), self.assertRaises(ValueError):
                Model({**BASE, **override})
        for field in BASE:
            with self.assertRaises(ValueError):
                Model({k: v for k, v in BASE.items() if k != field})

    def test_strict_file(self):
        with tempfile.TemporaryDirectory() as out:
            path = Path(out) / "model.json"
            for invalid in [b'{"name":"a","name":"b"}', b'[' * 1200, b' '*32768 + b'0', b'\xff']:
                path.write_bytes(invalid)
                with self.assertRaises(ValueError):
                    load(path)

    def test_inputs(self):
        case = dict(BASE, requires="x > 0", after="wrap(x + 1)")
        self.assertEqual(evaluate_pair(case, {"x": 255}), (255, 0))
        for env in ({}, {"x": 1, "y": 0}, {"x": 0}, {"x": -1}, {"x": 256}, {"x": True}):
            with self.assertRaises(ValueError):
                evaluate_pair(case, env)

    def test_concrete_replay(self):
        model = Model(BASE)
        row = dict(inputs={"x": 0}, before=0, after=0)
        self.assertTrue(model.verify("domain", row))
        self.assertFalse(model.verify("domain", dict(row, after=1)))
        self.assertFalse(model.verify("domain", dict(row, after=False)))
        self.assertFalse(model.verify("ambiguity", dict(row, options=[0, 1])))
        self.assertFalse(model.verify("difference", row))

    def test_invalid_timeout(self):
        for timeout in (0, 120001, True, 2.5):
            with self.assertRaises(ValueError):
                analyze(BASE, timeout)

    def test_stability_requires_explicit_rule(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            symbolic.main([str(DEMO / "discount.json"), "--require-stable-contract"])
        self.assertEqual(error.exception.code, 2)


@unittest.skipUnless(importlib.util.find_spec("z3"), "optional z3-solver")
class TestSolver(unittest.TestCase):
    def cli(self, name, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = symbolic.main([str(DEMO / f"{name}.json"), "--json", *args])
        return code, json.loads(out.getvalue())

    def test_gates(self):
        code, record = self.cli("discount")
        self.assertEqual(code, 1)
        queries = record["queries"]
        self.assertEqual(queries["after_violation"]["status"], "unsat")
        row = queries["change_violation"]["witness"]
        self.assertEqual(row["inputs"]["seats"], 19)
        self.assertGreaterEqual(row["inputs"]["months"], 12)
        self.assertEqual(row["after"] - row["before"], 5)
        self.assertEqual(self.cli("rounding")[0], 0)
        self.assertEqual(self.cli("rounding", "--require-unique")[0], 1)
        self.assertEqual(self.cli("guarantee")[0], 0)
        code, record = self.cli("guarantee", "--require-stable-contract")
        self.assertEqual(code, 1)
        self.assertEqual(record["policy_failures"], ["added_output"])
        self.assertEqual(record["queries"]["difference"]["status"], "unsat")

    def test_unknown_and_empty_fail_closed(self):
        import z3
        with patch.object(z3.Solver, "check", return_value=z3.unknown), \
                patch.object(z3.Solver, "reason_unknown", return_value="timeout"):
            code, record = self.cli("rounding")
        self.assertEqual((code, record["status"]), (3, "unknown"))
        self.assertEqual(record["queries"]["domain"]["reason"], "timeout")
        with patch.object(symbolic, "load", return_value=dict(BASE, requires="x > 255")):
            code, record = self.cli("rounding")
        self.assertEqual((code, record["status"]), (3, "vacuous"))

    def test_replay_mismatch_is_hard_error(self):
        with patch.object(Model, "verify", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "replay disagreed"):
                analyze(BASE)

    def test_range_is_part_of_contract(self):
        for expression in ("-1", "x + 1"):
            record = analyze(dict(BASE, after=expression, ensures="True", change="True"))
            self.assertEqual(record["status"], "fail")
            self.assertEqual(record["queries"]["after_violation"]["status"], "sat")

    def test_single_bad_input_among_two_to_the_64(self):
        record = analyze(dict(BASE, bits=64, after="wrap(x + 1) if x == 18446744073709551615 else x"))
        self.assertEqual(record["status"], "fail")
        witness = record["queries"]["after_violation"]["witness"]
        self.assertEqual(witness["inputs"]["x"], 2**64 - 1)
        self.assertEqual(witness["after"], 0)

    def test_export(self):
        import z3
        with tempfile.TemporaryDirectory() as dest:
            target = Path(dest) / "smt"
            _, report = self.cli("guarantee", "--smt2", str(target))
            for key, query in report["queries"].items():
                solver = z3.Solver()
                solver.from_file(str(target / f"{key}.smt2"))
                self.assertEqual(str(solver.check()), query["status"])
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                self.cli("discount", "--smt2", str(target))
            self.assertEqual(error.exception.code, 2)

    def test_differential_against_direct_byte_enumeration(self):
        # The oracle uses Python sets and ordinary arithmetic, independent of the AST.
        rules = [
            ("result == x", lambda x: {x}),
            ("result <= x", lambda x: set(range(x+1))),
            ("result == x + 1", lambda x: {x+1} if x < 255 else set()),
            ("result == x or result == 255 - x", lambda x: {x, 255-x}),
        ]
        for prior, old in rules:
            for ensures, new in rules:
                with self.subTest(prior=prior, ensures=ensures):
                    case = dict(BASE, prior_ensures=prior, ensures=ensures,
                                after="wrap(x + 1)", change="after == before + 1")
                    expected = {"domain"}
                    for x in range(256):
                        y, p, q = (x+1) % 256, old(x), new(x)
                        checks = dict(before_violation=x not in p, after_violation=y not in q,
                                      change_violation=y != x+1, added_output=q-p,
                                      removed_output=p-q, ambiguity=len(q) > 1,
                                      difference=x in p and y in q and x != y)
                        expected.update(k for k, value in checks.items() if value)
                    report = analyze(case)
                    for name, record in report["queries"].items():
                        self.assertEqual(record["status"], "sat" if name in expected else "unsat")


if __name__ == "__main__":
    unittest.main()

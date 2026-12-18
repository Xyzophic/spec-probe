"""Fast tests for the finite model. No Rattle checkout needed."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import discover
import run_discovery
from discovery import model, prediction, questions, rattle
from native import prediction_check
from spec_probe import parse

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evaluation/cases"


def source(body, rule="", args="first: u8, last: u8"):
    return f"pub fn pick({args}) -> u8 {rule} {{ {body} }}".encode()


class Reader(unittest.TestCase):
    def test_calls_and_side_effects_refused(self):
        for body in ("helper(first)", "return first;", "let x = 0; x", "first + 1",
                     "if first < 2 { last }", "first; last", "256", "unknown",
                     "if first == 1 { first } else { if last == 2 { last } else "
                     "{ if last < first { 0 } else { 1 } } }"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                rattle.read(source(body))

    def test_one_plain_function(self):
        s = source("last")
        for data in (s + s, b"#[total] #[total] " + s, b"#[broken] " + s,
                     s + b"/*", b" " * 4097, s.replace(b"last:", b"first:"),
                     s.replace(b"first:", b"result:"), s.replace(b"u8", b"u16"),
                     source("first", "requires { first < 5 }"),
                     source("first", "ensures { result ≡ x }")):
            with self.subTest(data=data[:40]), self.assertRaises(ValueError):
                rattle.read(data)

    def test_lexical_boundaries(self):
        ok = source("first", "ensures { result ≡ first }")
        self.assertEqual(rattle.read(ok), rattle.read(b"// demo\n/* note */ " + ok))
        for bad in (ok.replace(b"u8 ensures", b"u8ensures"),
                    ok.replace(b"first", b"ghost"),
                    ok.replace(b"fn ", "fn\u00a0".encode()), b"//\r" + ok,
                    "//\u202e\n".encode() + ok,
                    source("first", "ensures { result≡first }"),
                    source("first", "ensures { result /* a */ ≡ first }"),
                    source("first", "ensures { result ≡ first // skip\n}")):
            with self.assertRaises(ValueError):
                rattle.read(bad)

    def test_comments_and_all_comparisons(self):
        for op, expected in {"<": 1, "<=": 1, "==": 0, "!=": 1, ">": 0, ">=": 0}.items():
            fn = rattle.read(b"// if last < first\n#[total]\n" +
                             source(f"if first {op} last {{ 1 }} else {{ /* nested /* */ */ 0 }}"))
            self.assertTrue(fn.total)
            self.assertEqual(model.evaluate(fn.body, 2, 3), expected)

    def test_aliases_by_position(self):
        f = rattle.read(source("y", "ensures { result ≡ y }", "y: u8, x: u8"))
        self.assertEqual(f.clause, "ensures { result ≡ x }")
        self.assertEqual(f.display(f.clause), "ensures { result ≡ y }")
        self.assertEqual(model.evaluate(f.body, 13, 18), 13)


class Discovery(unittest.TestCase):
    def test_behavior_does_not_depend_on_provided_clause(self):
        body = "if first <= last { first } else { last }"
        _, a = discover.discover(source(body))
        _, b = discover.discover(source(body, "ensures { result ≤ last }"))
        self.assertEqual(a["inferred"], b["inferred"])
        self.assertEqual(a["outputs_sha256"], b["outputs_sha256"])
        self.assertEqual(a["status"], "unspecified")
        self.assertEqual(b["status"], "flexible")
        self.assertEqual(b["counts"]["ambiguous"], 65280)
        row = b["review"][0]
        self.assertEqual(row["inputs"], [1, 2])
        self.assertEqual(set(row["policies"].values()), {0, 1, 2})

    def test_impossibility_distinct_from_conflict(self):
        _, report = discover.discover(source("0", "ensures { first < result }"))
        self.assertEqual(report["counts"]["impossible"], 256)
        self.assertEqual(report["counts"]["violations"], 65280)
        self.assertFalse(report["valid_simple_policies"])
        self.assertEqual([q["kind"] for q in report["review"]], ["impossible", "violation"])

    def test_both_sides_of_nested_condition(self):
        data = source("if first == last { if last != 0 { 88 } else { 6 } } "
                      "else { if first > 250 { 0 } else { last } }")
        expr, report = discover.discover(data)
        self.assertEqual(report["status"], "unspecified")
        check = parse("ensures { " + model.formula(expr) + " }")
        for a, b, answer in ((0, 0, 6), (5, 5, 88), (255, 18, 0), (250, 1, 1)):
            self.assertEqual(check(a, b), 1 << answer)

    def test_owner_example_can_disagree_with_both_sources(self):
        data = (CASES / "case07.rt").read_bytes()
        candidate, report = discover.discover(data)
        self.assertEqual(report["status"], "exact")
        self.assertFalse(questions.enrich(rattle.read(data), candidate, report, [(40, 40, 1)]))
        self.assertFalse(report["expectations"][0]["allowed_by_rule"])
        self.assertFalse(report["expectations"][0]["matches_body"])
        self.assertIn({"inputs": [1, 1], "observed": 0, "alternative": 1,
                       "alternative_allowed": False}, report["boundaries"])

    def test_assumptions_do_not_enter_learner(self):
        with self.assertRaises(ValueError):
            model.infer(b"", set())
        outputs = bytes((x + y) % 256 for x, y in model.pairs())
        with self.assertRaises(ValueError):
            model.infer(outputs, set())

    def test_bad_owner_data(self):
        for values in ([(1, 2, 300)], [(1, 2, 3), (1, 2, 4)]):
            with self.assertRaises(ValueError):
                list(questions.owner_examples("x", lambda x, y: 0, values))

    def test_cli(self):
        for name, args, expected in [
            ("case07.rt", ["--expect", "2", "2", "1"], 1),
            ("case04.rt", ["--require-conformance"], 1),
            ("case06.rt", ["--require-conformance"], 0),
        ]:
            buf = io.StringIO()
            with redirect_stdout(buf):
                status = discover.main([str(CASES / name), "--json", *args])
            self.assertEqual(status, expected)
            self.assertNotIn("native", json.loads(buf.getvalue()))
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            discover.main([str(CASES / "missing.rt")])
        self.assertEqual(stop.exception.code, 2)

    def test_native_claim_generated_from_observations(self):
        data = (CASES / "case05.rt").read_bytes()
        candidate, report = discover.discover(data)
        proof, names = prediction.render(data, candidate, report)
        self.assertIn("pub characterizes", proof)
        self.assertNotIn("declared", proof)
        self.assertEqual(names, ())
        report["inferred"] = "ensures { result ≡ 42 }"
        with self.assertRaises(ValueError):
            prediction.render(data, candidate, report)

    def test_conflict_has_a_witness_and_no_conformance_theorem(self):
        data = (CASES / "case11.rt").read_bytes()
        candidate, report = discover.discover(data)
        proof, names = prediction.render(data, candidate, report)
        self.assertNotIn("conforms", proof)
        self.assertEqual(names, ("Prediction.violation", "Prediction.ambiguity"))
        self.assertIn("¬ (declared 255 0 (predict 255 0))", proof)
        self.assertIn("declared 255 1 0", proof)

    def test_replay_detects_stale_or_partial_records(self):
        name = "case07.rt"
        data = (CASES / name).read_bytes()
        proof, names = prediction.render(data, *discover.discover(data))
        record = json.loads((ROOT / "results/discovery-native.json").read_bytes())[name]
        run_discovery.check_record(name, data, proof, names, record)
        for changes in (dict(kernel_checks=["new"]), dict(source_sha256="0" * 64),
                        dict(axioms=["unexpected"]), dict(statement_hashes={}),
                        dict(wrong_prediction="unknown")):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run_discovery.check_record(name, data, proof, names, record | changes)
        with self.assertRaises(ValueError):
            run_discovery.check_record(name, data, proof + " ", names, record)

    def test_missing_native_tools_never_pass(self):
        with TemporaryDirectory() as tmp, self.assertRaises(FileNotFoundError):
            prediction_check.check(Path(tmp), b"", "")


if __name__ == "__main__":
    unittest.main()

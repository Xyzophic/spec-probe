"""Equal-input probes and exploratory post-hoc coverage on the frozen blind cases."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import unittest

import blind_review as study
import discover
from discovery import questions, rattle
from discovery.model import pairs
from spec_probe import parse

ROOT = Path(__file__).resolve().parents[1]


class TieProbes(unittest.TestCase):
    def test_body_and_rule_literals_ignore_names_and_comments(self):
        source = """fn pick77(left8: u8, right9: u8) -> u8
            ensures { (result ≡ 30) ⊎ (result ≡ 31) }
            { if left8 < 20 { /* 67 */ 20 } else { right9 } }"""
        fn = rattle.read(source.encode())
        rows = questions.tie_probes(fn, parse(fn.clause))
        expected = [0, 1, 19, 20, 21, 29, 30, 31, 32, 254, 255]
        self.assertEqual([r["inputs"] for r in rows], [[i, i] for i in expected])
        for i, row in zip(expected, rows):
            self.assertEqual(row, dict(inputs=[i, i], observed=max(20, i),
                                       allowed_by_rule=i in (30, 31), allowed_count=2,
                                       allowed_examples=[30, 31]))

    def test_cap_keeps_endpoints_then_prefers_literals(self):
        rule = "result ≡ 300"
        for n in range(10, 101, 10):
            rule = f"(result ≡ {n}) ⊎ ({rule})"
        fn = rattle.read(f"fn f(x: u8, y: u8) -> u8 ensures {{ {rule} }} {{ x }}".encode())
        rows = questions.tie_probes(fn, parse(fn.clause))
        self.assertEqual([r["inputs"][0] for r in rows],
                         [0, 1, 10, 20, 30, 40, 50, 60, 70, 80, 254, 255])
        self.assertEqual(rows[5]["allowed_count"], 10)
        self.assertEqual(rows[5]["allowed_examples"], [10, 40, 100])

    def test_impossible_and_unspecified(self):
        fn = rattle.read(b"fn f(x: u8, y: u8) -> u8 ensures { x < result } { x }")
        rows = questions.tie_probes(fn, parse(fn.clause))
        self.assertEqual(rows[-1], dict(inputs=[255, 255], observed=255, allowed_count=0,
                                        allowed_examples=[], allowed_by_rule=False))
        fn = rattle.read(b"fn f(x: u8, y: u8) -> u8 { x }")
        report = {}
        self.assertTrue(questions.enrich(fn, "x", report, [], probe_ties=True))
        for row in report["tie_probes"]:
            self.assertEqual(row["allowed_count"], 256)
            self.assertIn(row["observed"], row["allowed_examples"])
            self.assertTrue(row["allowed_by_rule"])

    def test_cli_is_opt_in_and_preserves_expectations(self):
        def invoke(*options):
            with redirect_stdout(StringIO()) as output:
                code = discover.main([str(ROOT / "demo/loose.rt"), *options])
            return code, output.getvalue()

        code, default = invoke("--json")
        self.assertEqual(code, 0)
        self.assertNotIn("tie_probes", json.loads(default))
        code, text = invoke("--json", "--probe-ties")
        self.assertEqual(code, 0)
        result = json.loads(text)
        rows = result.pop("tie_probes")
        self.assertEqual(result, json.loads(default))
        self.assertEqual([r["allowed_count"] for r in rows], [256, 255, 2, 1])
        code, text = invoke("--probe-ties", "--expect", "1", "1", "0")
        self.assertEqual(code, 1)
        self.assertIn("max(254, 254) returns 254. 2 allowed results (254, 255).", text)
        self.assertIn("was expected to return 0", text)


class ExploratoryCoverage(unittest.TestCase):
    def test_post_hoc_first_prompt_and_ties(self):
        """Measure exposed input pairs on reused cases, without rescoring reviewers."""
        probes = {}
        for _, item, _ in study.items("A"):
            source = item["source"].encode()
            match = re.match(r"At \((\d+), (\d+)\)", study.prompt(source))
            self.assertIsNotNone(match)
            first = tuple(map(int, match.groups()))
            fn = rattle.read(source)
            rule = parse(fn.clause)
            ties = [tuple(row["inputs"]) for row in questions.tie_probes(fn, rule)]
            probes[item["id"]] = (rule, first, ties)

        # Generate every example before opening the answer key for scoring.
        study.frozen("key.py", study.KEY)
        from evaluation.blind.key import intended

        self.assertEqual(len(probes), 8)
        self.assertEqual(sum(len(ties) for _, _, ties in probes.values()), 59)
        self.assertEqual(sum(len(set(ties) - {first}) for _, first, ties in probes.values()), 56)
        defective, first_hits, tie_hits = set(), set(), {}
        for name, (rule, first, ties) in probes.items():
            def differs(pair):
                return rule(*pair) != intended(name, *pair)

            if any(map(differs, pairs())):
                defective.add(name)
            if differs(first):
                first_hits.add(name)
            witness = next((p for p in ties if differs(p)), None)
            if witness is not None:
                tie_hits[name] = witness

        self.assertEqual(defective, {"archive", "bids", "channel", "refill"})
        self.assertEqual(first_hits, {"archive", "bids"})
        self.assertEqual(tie_hits, dict(bids=(20, 20), channel=(1, 1), refill=(31, 31)))
        self.assertEqual(first_hits.union(tie_hits), defective)


if __name__ == "__main__":
    unittest.main()

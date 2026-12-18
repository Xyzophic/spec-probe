"""Proof preparation can be tested offline. Run prove.py for a native verdict."""
import json
import subprocess
from pathlib import Path
import tempfile
import unittest

from native import contracts, examples
import prove


class ProofTests(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads((prove.HERE / "examples.json").read_bytes())
        self.exact = (prove.HERE / "demo/exact.rt").read_bytes()
        self.loose = (prove.HERE / "demo/loose.rt").read_bytes()

    def test_import_clauses(self):
        source = contracts.render(self.exact, self.loose)
        self.assertIn("exact left right result = ((left ≤ result) × (right ≤ result)) ×", source)
        self.assertIn("loose left right result = (left ≤ result) × (right ≤ result)", source)
        self.assertNotIn("if right", source)

    def test_input_order_matters(self):
        with self.assertRaises(ValueError):
            contracts.render(self.exact.replace(b"left", b"other"), self.loose)

    def test_invalid_formula(self):
        self.cases[0]["rule"] = "ensures { result ≤ x }\naxiom bad : ⊥"
        with self.assertRaises(ValueError):
            examples.render(self.cases)

    def test_every_pair_of_rules_is_checked(self):
        text = examples.render(self.cases)
        self.assertEqual(text.count("_range : (result : ℕ) → result < 256"), 40)
        self.assertIn("(case_16_rule 4 4 result) ↔ (⊥)", text)
        self.assertIn("(case_19_baseline 0 0 result) ↔ ((result ≡ 3))", text)
        self.assertIn("result ≤ max x y", text)
        with self.assertRaises(ValueError):
            examples.render(self.cases[:-1])

    def test_invalid_expected_intervals(self):
        for intervals in ([[0, 256]], [[7, 5]], [[False, 0]]):
            with self.assertRaises(ValueError):
                examples.membership(intervals)

    def test_source_embedded_verbatim(self):
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp) / "src"
            hashes = prove.generate(src, self.exact, self.loose, self.cases)
            self.assertIn("Machine", hashes)
            encoded = (src / "Bytes.antt").read_text().partition("source = [ ")[2]
            self.assertEqual(bytes(map(int, encoded.split(" ]")[0].split(", "))), self.exact)
            self.assertEqual(prove.digest((src / "Bytes.antt").read_bytes()), hashes["Bytes"])

    def test_recorded_run_matches_sources(self):
        report = json.loads((prove.HERE / "results/native.json").read_bytes())
        for path in ("demo/exact.rt", "demo/loose.rt", "examples.json"):
            self.assertEqual(prove.digest((prove.HERE / path).read_bytes()),
                             report["input_sha256"][path])
        with tempfile.TemporaryDirectory() as temp:
            modules = prove.generate(Path(temp) / "src", self.exact, self.loose, self.cases)
        self.assertEqual(modules, report["generated_module_sha256"])
        self.assertEqual(set(report["statement_hashes"]), set(prove.THEOREMS))
        self.assertEqual(prove.digest(prove.swapped(self.exact)),
                         report["swapped_branches"]["sha256"])

    def test_negative_control_leaves_the_spec_untouched(self):
        mutant = prove.swapped(self.exact)
        self.assertNotEqual(self.exact, mutant)
        self.assertEqual(contracts.render(self.exact, self.loose),
                         contracts.render(mutant, self.loose))
        with self.assertRaises(ValueError):
            prove.swapped(mutant)

    def test_unrelated_failure_is_not_a_negative_control(self):
        contract = "NoProofFound: in `source_contract`"
        mir = "TypeMismatch: in `lowered`"
        for status, error in [(1, "Parse error"), (1, contract), (1, mir),
                              (3, contract + mir), (0, "")]:
            with self.assertRaises(RuntimeError):
                prove.require_rejection(subprocess.CompletedProcess([], status, stdout=error))

    def test_partial_kernel_reports_fail(self):
        for text in ("passed", "kernel: new\npassed", "kernel: new\nkernel: proved\npassed"):
            with self.assertRaises(RuntimeError):
                prove.verdict(text)

    def test_missing_tools(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                prove.tools(Path(temp))


if __name__ == "__main__":
    unittest.main()

"""Exercise CLI boundaries, observations without a fit and the compiled corpus replay."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import review_study
import run_portable
import scan
from prove import digest


class Scan(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.first = Path(temp.name) / "first.bin"
        self.first.write_bytes(bytes(65536))
        self.other = self.first.with_name("second.bin")
        self.other.write_bytes(bytes([1]) * 65536)

    def read(self, *args, status=0):
        output = io.StringIO()
        with redirect_stdout(output):
            actual = scan.main([str(self.first), "--table", "--json", *args])
        self.assertEqual(actual, status)
        return json.loads(output.getvalue())

    def test_gate_checks_second_policy_and_owner_decisions(self):
        args = ("--against", str(self.other))
        result = self.read(*args, "--rule", "ensures { result ≡ 0 }", "--require-conformance",
                           status=1)
        self.assertEqual(result["comparison"]["excluded_pairs"], [0, 65536])
        result = self.read(*args, "--expect", "255", "255", "1", status=1)
        self.assertFalse(result["first"]["expectations"][0]["matches_body"])
        self.assertTrue(result["second"]["expectations"][0]["matches_body"])
        self.read("--expect", "2", "5", "0")
        self.read("--rule", "ensures { result ≡ 1 }", "--expect", "2", "5", "0", status=1)

    def test_compilation_must_be_explicit(self):
        with patch("scan.rust.sample") as sample, redirect_stderr(io.StringIO()):
            for options in ([], ["--table", "--rustc", "rustc"], ["--table", "--function", "f"],
                            ["--table", "--require-conformance"],
                            ["--rustc", "rustc", "--function", "f", "--expect", "0", "-1", "0"]):
                with self.assertRaises(SystemExit) as err:
                    scan.main([str(self.first), *options])
                self.assertEqual(err.exception.code, 2)
            sample.assert_not_called()

    def test_comparison_survives_unfitted_data(self):
        self.first.write_bytes(bytes(x < 65 and y == (37*x) % 256
                                     for x in range(256) for y in range(256)))
        result = self.read("--against", str(self.other), "--rule", "ensures { result ≡ 0 }")
        self.assertIsNone(result["first"]["inferred"])
        self.assertEqual(result["first"]["representation"], "observations")
        self.assertEqual(result["comparison"]["excluded_pairs"], [65, 65536])

    def test_oversized_and_truncated_tables(self):
        for n in (65535, 65537):
            self.first.write_bytes(bytes(n))
            with self.assertRaises(ValueError):
                scan.read_table(self.first)

    def test_preflight_detects_upstream_drift(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            run_portable.extract(self.first.parent, {"files": {"first.bin": "bad-hash"}})

    def test_replay_against_recorded_hashes(self):
        report = json.loads(run_portable.RESULT.read_bytes())["evaluation"]
        manifest = json.loads((run_portable.FIXTURES / "upstream.json").read_bytes())
        tables = run_portable.replay(report)
        self.assertEqual(len(tables), 9)
        self.assertEqual({k: digest(v) for k, v in tables.items()}, manifest["outputs_sha256"])

    def test_interactive_answers_stay_blind_until_finished(self):
        with patch("review_study.questions_for", return_value=["case"] * 8), \
             patch("review_study.load") as load, redirect_stdout(io.StringIO()):
            with patch("builtins.input", side_effect=["", "KEEP", "change"] * 4):
                self.assertEqual(review_study.interactive("B"), ["keep", "change"] * 4)
            with patch("builtins.input", return_value="quit"):
                self.assertIsNone(review_study.interactive("A"))
            load.assert_not_called()


if __name__ == "__main__":
    unittest.main()

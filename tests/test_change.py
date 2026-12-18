"""A signed change needs both a new result in scope and preservation outside it."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from discovery import change, rust
import scan

DEMO = Path(__file__).resolve().parents[1] / "demo"
REQUEST = DEMO / "discount-change.json"
ZERO = bytes(65536)


class RequestedChange(unittest.TestCase):
    def test_bad_rules_fail_before_compilation(self):
        with TemporaryDirectory() as tmp, patch("scan.rust.sample") as sampler:
            path = Path(tmp) / "change.json"
            before = ["demo/discount.rs", "--rustc", "rustc", "--function", "before"]
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
                scan.main([*before, "--require-change", str(REQUEST)])
            self.assertEqual(stopped.exception.code, 2)
            for text in ('{}', '[]', '{"x":[1,1],"y":[0,9],"delta":1,"delta":-1}',
                         '{"x":[1,1],"y":[0,9],"delta":true}', ' ' * 4097):
                path.write_text(text, encoding="utf-8")
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
                    scan.main([*before, "--against", "proposed", "--require-change", str(path)])
                self.assertEqual(stopped.exception.code, 2)
            sampler.assert_not_called()

    def test_invalid_bounds_and_deltas(self):
        rule = change.read(REQUEST)
        for update in (dict(x=[2, 1]), dict(y=[0, 256]), dict(y=[False, 3]), dict(x=[1]),
                       dict(delta=0), dict(delta=256), dict(delta=-256), dict(delta=5.0),
                       dict(unknown=True)):
            with self.subTest(update=update), self.assertRaises(ValueError):
                change.check(ZERO, ZERO, rule | update)
        for invalid in (ZERO[:-1], ZERO + b"x", [0] * 65536):
            with self.assertRaises(ValueError):
                change.check(ZERO, invalid, rule)

    def test_signed_delta_no_wrapping(self):
        last = dict(x=[255, 255], y=[255, 255], delta=255)
        high = ZERO[:-1] + b"\xff"
        self.assertTrue(change.check(ZERO, high, last)["passed"])
        self.assertTrue(change.check(high, ZERO, last | dict(delta=-255))["passed"])
        for before, after, delta, expected in [(high, ZERO, 1, 256), (ZERO, high, -1, -1)]:
            verdict = change.check(before, after, last | dict(delta=delta))
            self.assertFalse(verdict["passed"])
            self.assertEqual(verdict["witnesses"]["out_of_range"]["expected"], expected)

    def test_failures_do_not_cancel_each_other(self):
        new = bytearray(ZERO)
        new[1] = 5
        new[256] = 5
        new[257] = 4
        result = change.check(ZERO, bytes(new), dict(x=[1, 1], y=[0, 2], delta=5))
        self.assertEqual(result["counts"], dict(applied=1, preserved=65532, unexpected=1,
                                                wrong_delta=1, missing=1, out_of_range=0))
        self.assertEqual(result["witnesses"]["unexpected"]["inputs"], [0, 1])
        self.assertEqual(result["witnesses"]["wrong_delta"]["inputs"], [1, 1])
        self.assertEqual(result["witnesses"]["missing"]["inputs"], [1, 2])

    def test_table_cli_detects_an_extra_change(self):
        with TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "first", Path(tmp) / "second"
            a.write_bytes(ZERO)
            after = bytearray(5 if x >= 20 and y >= 12 else 0
                              for x in range(256) for y in range(256))
            for error in (0, 1):
                after[19*256 + 12] = error
                b.write_bytes(after)
                out = io.StringIO()
                with redirect_stdout(out):
                    status = scan.main([str(a), "--table", "--against", str(b), "--json",
                                        "--require-change", str(REQUEST)])
                self.assertEqual(status, error)
                report = json.loads(out.getvalue())["change"]
                self.assertEqual(report["passed"], not error)
                self.assertEqual(report["counts"]["unexpected"], error)

    @unittest.skipUnless(shutil.which("rustc"), "Rust integration requires rustc")
    def test_discount_implementations(self):
        source = (DEMO / "discount.rs").read_bytes()
        rule = change.read(REQUEST)
        old, bad, fixed = [rust.sample(source, name, "rustc")[0]
                           for name in ("before", "proposed", "corrected")]
        self.assertTrue(all(max(data) <= 20 for data in (old, bad, fixed)))
        result = change.check(old, bad, rule)
        self.assertFalse(result["passed"])
        self.assertEqual(result["counts"]["unexpected"], 244)
        self.assertEqual(result["witnesses"]["unexpected"],
                         dict(inputs=[19, 12], before=5, after=10, expected=5))
        self.assertEqual([divmod(i, 256) for i in range(65536) if bad[i] != fixed[i]],
                         [(19, y) for y in range(12, 256)])
        passed = change.check(old, fixed, rule)
        self.assertTrue(passed["passed"])
        self.assertEqual(passed["counts"]["applied"], 57584)
        self.assertEqual(change.check(old, old, rule)["counts"]["missing"], 57584)

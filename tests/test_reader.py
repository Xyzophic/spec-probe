"""Regression checks for the exact subset read from .rt files."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import rattle_probe as reader
import spec_probe

ROOT = Path(__file__).resolve().parents[1]
EXACT = ROOT / "demo/exact.rt"
LOOSE = ROOT / "demo/loose.rt"


class TestReader(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "src" / "lib.rt"
        self.path.parent.mkdir()
        self.template = "#[inline]\n#[total]\npub fn f(x: u8, y: u8) -> u8 ensures { result ≡ x } { x }"

    def read(self, source):
        self.path.write_text(source, encoding="utf-8")
        return reader.read_contract(self.path, "f")

    def test_twenty_case_roundtrips(self):
        cases = json.loads((ROOT / "examples.json").read_text(encoding="utf-8"))
        checked = 0
        for case in cases:
            for key in ("baseline", "rule"):
                text = case[key]
                source = self.template.replace("ensures { result ≡ x }", text)
                if "specs." in text:
                    # External semantics require the real approved helper's bytes.
                    with self.assertRaises(ValueError):
                        self.read(source)
                    continue
                self.assertEqual(self.read(source)[0], text)
                checked += 1
        self.assertEqual(checked, 39)

    def test_nested_comments_and_other_declarations(self):
        source = ("// fn f() {}\n/* fn f( /* } */ ) */\n"
                  "impl Demo { fn f() {} }\n" + self.template + "\n// end")
        self.assertEqual(self.read(source)[1](4, 10), 1 << 4)

    def test_duplicate_names_fail(self):
        for source in (self.template * 2, self.template.replace("y:", "x:")):
            with self.assertRaises(ValueError):
                self.read(source)

    def test_unsupported_constructs_are_rejected(self):
        for source in [
            self.template.replace("ensures", "requires { x < y } ensures"),
            self.template.replace("ensures", "ensures { result ≡ 1 } ensures"),
            self.template.replace("u8", "u16"), self.template.replace("#[total]", ""),
            self.template.replace("result ≡ x", "result ≡ z"),
            self.template.replace("result ≡ x", "result ≡ x + y"),
            self.template.replace("pub fn", "pub async fn"),
            self.template.replace("result ≡ x", "result ≡ specs.something x y"),
            self.template + " /*", self.template + " {", self.template + ' "',
        ]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.read(source)

    def test_changed_helper_refused(self):
        spec = self.path.parent.parent / "specs" / "Lib.antt"
        spec.parent.mkdir()
        spec.write_text("larger x y = x", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unrecognized definition"):
            self.read(self.template.replace("result ≡ x", "result ≡ specs.larger x y"))

    def test_no_reference_means_no_equivalence_claim(self):
        data = reader.review(LOOSE, "max")
        self.assertIsNone(data["equivalent"])
        self.assertFalse(data["native_proof_checked"])
        self.assertNotIn("newly_allowed", data["counts"])
        self.assertNotIn("reference", data["example"])

    def test_compare_two_real_files(self):
        data = reader.review(LOOSE, "max", EXACT)
        self.assertFalse(data["equivalent"])
        self.assertEqual(data["counts"]["newly_allowed"], 65025)
        self.assertEqual(data["counts"]["newly_excluded"], 0)
        self.assertEqual(data["example"]["reference"], [5])
        self.assertEqual(data["example"]["allowed"], list(range(5, 256)))
        expected = spec_probe.review(spec_probe.parse(spec_probe.WEAK),
                                     spec_probe.parse(spec_probe.REFERENCE))
        self.assertEqual(data["counts"], expected["counts"])

    def test_exit_codes_and_json(self):
        for file, code in [(LOOSE, 1), (EXACT, 0)]:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = reader.main([str(file), "--function", "max", "--baseline",
                                      str(EXACT), "--json", "--require-equivalent"])
            self.assertEqual(code, status)
            self.assertEqual(json.loads(out.getvalue())["equivalent"], code == 0)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
            reader.main([str(EXACT), "--function", "max", "--require-equivalent"])
        self.assertEqual(err.exception.code, 2)

    def test_bad_example(self):
        with self.assertRaises(ValueError):
            reader.review(LOOSE, "max", example=(-1, 256))

    def test_impossibility(self):
        self.read(self.template.replace("result ≡ x", "x < result"))
        data = reader.review(self.path, "f")
        self.assertEqual(data["counts"]["impossible"], 256)
        self.assertEqual(data["first_witnesses"]["impossible"]["inputs"], [255, 0])


if __name__ == "__main__":
    unittest.main()

"""Cross-check the browser's standalone rule evaluator against spec_probe."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import unittest

import spec_probe as probe

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


def run_engine(script, data=None):
    prefix = """
    require('./playground/engine.js');
    const {check, parse, values} = globalThis.ProbeEngine;
    const assert = require('node:assert/strict');
    const data = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
    """
    result = subprocess.run([NODE, "-e", prefix + script], input=json.dumps(data),
                            cwd=ROOT, text=True, capture_output=True, timeout=30)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout) if result.stdout.strip() else None


@unittest.skipUnless(NODE, "Browser engine tests require Node.js 18+")
class PlaygroundTests(unittest.TestCase):
    def test_challenge_promises_and_explanations(self):
        run_engine("""
            require('./playground/cases.js');
            const cases = Object.fromEntries(ProbeCases.map(c => [c.slug, c]));
            const retry = cases.retry;
            const report = check(retry.draft, retry.expected);
            assert.equal(report.total, 65536);
            assert.equal(report.changed, 1);
            assert.deepEqual(report.first, {x: 0, y: 0, actual: [0], expected: [3]});
            // The sample tests pass, but each explanation names a different input.
            const examples = {
                retry: [[0, 0], [0], [3]],
                withdrawal: [[100, 40], Array.from({length: 101}, (_, i) => i), [40]],
                shipping: [[50, 50], [0, 1], [1]],
                scores: [[18, 18], [], [0]],
                expiry: [[12, 12], [1], [0]]
            };
            for (const [slug, [point, proposed, intended]] of Object.entries(examples)) {
                const c = cases[slug];
                assert.deepEqual(c.example, point);
                assert.deepEqual(values(parse(c.draft)(...point)), proposed);
                assert.deepEqual(values(parse(c.expected)(...point)), intended);
                assert.ok(c.samples.every(([x,y]) => x !== point[0] || y !== point[1]));
            }
        """)

    def test_interactive_cases_are_live_regressions(self):
        run_engine("""
          require('./playground/cases.js');
          assert.equal(ProbeCases.length, 5);
          assert.equal(new Set(ProbeCases.map(c=>c.slug)).size, 5);
          for (const c of ProbeCases) {
            const fixture = data.find(row => row.id === c.id);
            assert.equal("ensures { " + c.draft + " }", fixture.rule);
            assert.equal("ensures { " + c.expected + " }", fixture.baseline);
            const actual = parse(c.draft), reference = parse(c.expected);
            assert.equal(c.samples.length, 3);
            for (const [x,y,z] of c.samples) {
              assert.ok(actual(x,y) & reference(x,y) & (1n << BigInt(z)));
            }
            assert.notEqual(actual(...c.example), reference(...c.example));
            assert.equal(check(c.expected, c.expected).changed, 0);
          }
        """, json.loads((ROOT / 'examples.json').read_text(encoding="utf-8")))

    def test_all_twenty_reference_counts_and_examples(self):
        cases = json.loads((ROOT / "examples.json").read_text(encoding="utf-8"))
        rows = run_engine("""
            console.log(JSON.stringify(data.map(({rule, baseline, example}) => {
                const {grid, first, ...counts} = check(rule, baseline);
                assert.ok(grid instanceof Uint8Array);
                assert.equal(grid.length, 65536);
                return [counts, values(parse(rule)(...example)), values(parse(baseline)(...example))];
            })));
        """, cases)
        self.assertEqual(len(rows), 20)
        for case, (row, draft, intended) in zip(cases, rows):
            with self.subTest(case=case["id"]):
                counts = case["expected"]["counts"]
                self.assertEqual(row["total"], 65536)
                self.assertEqual(row["impossible"], counts["impossible"])
                self.assertEqual(row["ambiguous"], counts["multiple"])
                self.assertEqual(row["added"], counts["newly_allowed"])
                self.assertEqual(row["removed"], counts["newly_excluded"])
                for field, outputs in [("rule", draft), ("baseline", intended)]:
                    rule = probe.parse(case[field])
                    self.assertEqual(outputs, probe.values(rule(*case["example"])))

    def test_exhaustive_grid_and_first_difference(self):
        cases = [
            (probe.WEAK, probe.REFERENCE),
            (probe.REPAIR, probe.REFERENCE),
            ("ensures { result ≡ x }", "ensures { result ≡ y }"),
            ("ensures { (x < result) × (result ≤ y) }", "ensures { result ≡ 256 }"),
            ("ensures { x < y }", "ensures { y ≤ 58 }"),
        ]
        rows = run_engine("""
            const hash = require("node:crypto").createHash;
            console.log(JSON.stringify(data.map(([draft, reference]) => {
                const {grid, changed, first} = check(draft, reference);
                return [hash("sha256").update(grid).digest("hex"), changed, first];
            })));
        """, cases)
        for (draft, reference), (digest, changed, first) in zip(cases, rows):
            with self.subTest(draft=draft):
                a, b = probe.parse(draft), probe.parse(reference)
                grid = bytearray()
                witness = None
                for x in probe.BYTE:
                    for y in probe.BYTE:
                        p, q = a(x, y), b(x, y)
                        grid.append(int(bool(p & ~q)) + 2 * bool(q & ~p))
                        if witness is None and p != q:
                            witness = dict(x=x, y=y, actual=probe.values(p), expected=probe.values(q))
                self.assertEqual(sha256(grid).hexdigest(), digest)
                self.assertEqual(changed, len(grid) - grid.count(0))
                self.assertEqual(first, witness)

    def test_ascii_aliases_and_grammar_edges(self):
        run_engine("""
            const all = (1n << 256n) - 1n;
            const a = parse("((x <= result) && (result <= y)) || (result == 255)");
            const b = parse("ensures { ((x ≤ result) × (result ≤ y)) ⊎ (result ≡ 255) }");
            assert.deepEqual(values(a(3, 5)), [3, 4, 5, 255]);
            assert.equal(a(3, 5), b(3, 5));
            assert.equal(parse("x\\u001c==\\u0085x")(0, 0), all);
            assert.throws(() => parse("result == x\\ufeff"), /Unexpected/);
            assert.equal(parse("result < result")(0, 0), 0n);
            assert.equal(parse("result <= result")(0, 0), all);
            assert.equal(parse("result == result")(0, 0), all);
            assert.equal(parse("result == specs.larger x y")(3, 5), 32n);
            assert.equal(parse("255 < result")(0, 0), 0n);
            assert.equal(parse("000255 <= result")(0, 0), 1n << 255n);
            assert.equal(parse("result <= 256")(0, 0), all);
            assert.equal(parse("result < 255")(0, 0), all >> 1n);
            assert.equal(parse("256 == result")(0, 0), 0n);
            assert.equal(parse("9007199254740992 < 9007199254740993")(0, 0), all);
            assert.equal(parse("9".repeat(950) + " < result")(0, 0), 0n);
            const empty = check("result < result", "result < result");
            assert.equal(empty.impossible, 65536);
            assert.equal(empty.changed, 0);
            assert.equal(empty.first, null);
        """)

    def test_rejects_unrecognized_input_and_invalid_bytes(self):
        run_engine("""
            for (const rule of [null, 5, "", "ensures", "ensures { result == 0",
                    "result == 0 }", "x == 4 && y == 0", "(result == x) || ()",
                    "result == x y", "result == specs.larger y x", "result = x",
                    "x >= y", "result == -1", "x == 1.5", "result == __proto__",
                    "result == globalThis.test()", "result == 0; test()"]) {
                assert.throws(() => parse(rule), /Expected|Unexpected|Wrap|Enter/);
            }
            assert.throws(() => parse(" ".repeat(1001)), /1,000/);
            assert.throws(() => parse("(".repeat(161)), /160/);
            for (const n of [-1, 256, NaN, "1", true, 0.5]) {
                assert.throws(() => parse("result == y")(n, 1), /0 through 255/);
                assert.throws(() => parse("result == x")(1, n), /0 through 255/);
            }
            assert.throws(() => values(-1n), /256-bit/);
            assert.throws(() => values(1n << 256n), /256-bit/);
        """)


if __name__ == "__main__":
    unittest.main()

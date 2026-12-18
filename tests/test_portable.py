"""Offline checks for language-independent discovery and contract comparisons."""
import json
import unittest

from discovery import portable, review


def table(f):
    return bytes(f(x, y) for x in range(256) for y in range(256))


ZERO = bytes(65536)
FIRST = table(lambda x, y: x)
SECOND = bytes(range(256)) * 256
BETWEEN = "ensures { ((x ≤ result) × (result ≤ y)) ⊎ ((y ≤ result) × (result ≤ x)) }"


class PortableRules(unittest.TestCase):
    def test_only_complete_byte_tables(self):
        for data in (ZERO[:-1], ZERO + b"!", [256] * 65536):
            with self.assertRaises(ValueError):
                portable.infer(data)
            with self.assertRaises(ValueError):
                portable.contrast(data, ZERO, None)
            with self.assertRaises(ValueError):
                portable.contrast(ZERO, data, None)
            with self.assertRaises(ValueError):
                review.compare(data, None, "0", lambda x, y: 1)

    def test_malformed_rules_rejected(self):
        for expr in (False, 256, -1, "unknown", [], [[], 1, 2], ["div", 1, 2],
                     ["if", 1, 2], ["or", 3], ["member", [[1]]],
                     ["member", [[1, 2, 3]]], ["member", [[0, 256]]],
                     ["member", [[False, 1]]], ["member", [None]]):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                portable.bind(expr)

    def test_empty_text_is_not_an_omitted_clause(self):
        with self.assertRaises(ValueError):
            portable.contrast(FIRST, SECOND, "")
        with self.assertRaises(ValueError):
            portable.analyze(ZERO, "")

    def test_sparse_membership_preserves_argument_order(self):
        data = bytearray(65536)
        data[5 * 256 + 201] = data[65535] = 1
        report = portable.analyze(bytes(data))
        self.assertEqual(report["status"], "unspecified")
        self.assertEqual(report["representation"], "lookup")
        self.assertEqual(report["expression"], ["member", [[5, 201], [255, 255]]])
        f = portable.bind(report["expression"])
        self.assertEqual((f(5, 201), f(201, 5), f(255, 255)), (1, 0, 1))

    def test_irregular_table_beyond_lookup_limit(self):
        data = table(lambda x, y: x < 65 and y == (37 * x) % 256)
        with self.assertRaises(ValueError):
            portable.infer(data)

    def test_bit_guards_and_masks_round_trip(self):
        data = table(lambda x, y: (x & 7) | (16 if y & 4 else 0))
        expr = json.loads(json.dumps(portable.infer(data)))
        self.assertEqual(table(portable.bind(expr)), data)

    def test_arithmetic_boundaries(self):
        for op, expected in (("wrap_add", 1), ("sat_add", 255),
                             ("abs_diff", 253), ("wrap_sub", 3), ("sat_sub", 0)):
            with self.subTest(op=op):
                self.assertEqual(portable.bind([op, "x", "y"])(2, 255), expected)

    def test_rounding_policies_and_shared_witness(self):
        lo = table(lambda x, y: (x + y) // 2)
        hi = table(lambda x, y: (x + y + 1) // 2)
        for data in (lo, hi):
            self.assertEqual(table(portable.bind(portable.infer(data))), data)
        self.assertEqual(portable.contrast(lo, hi, BETWEEN), dict(
            different_pairs=32768, both_allowed_differences=32768,
            excluded_pairs=[0, 0], both_conform=True,
            witness=dict(inputs=[0, 1], first=0, second=1)))


class Review(unittest.TestCase):
    def test_replay_must_give_exact_singleton_even_on_last_input(self):
        for incorrect in (0, 2, 3):
            with self.assertRaisesRegex(ValueError, "255, 255"):
                review.compare(ZERO, None, "0",
                               lambda x, y: incorrect if x == y == 255 else 1)

    def test_local_choices_do_not_imply_two_global_policies(self):
        clause = "ensures { (result ≡ x) ⊎ ((x < y) × (result ≡ y)) }"
        report = portable.contrast(FIRST, SECOND, clause)
        self.assertFalse(report["both_conform"])
        self.assertEqual(report["excluded_pairs"], [0, 32640])
        self.assertEqual(report["both_allowed_differences"], 32640)
        self.assertEqual(report["witness"], dict(inputs=[0, 1], first=0, second=1))
        exact = portable.contrast(FIRST, SECOND, "ensures { result ≡ x }")
        self.assertEqual(exact["different_pairs"], 65280)
        self.assertIsNone(exact["witness"])

    def test_questions_distinguish_impossible_and_excluded(self):
        report = portable.analyze(ZERO, "ensures { x < result }")
        self.assertEqual(report["status"], "conflict")
        self.assertEqual(report["counts"], dict(
            unconstrained=0, ambiguous=65024, impossible=256, violations=65280))
        self.assertEqual(report["valid_simple_policies"], [])
        impossible, violation = report["review"]
        self.assertEqual((impossible["kind"], impossible["inputs"]), ("impossible", [255, 0]))
        self.assertEqual((violation["kind"], violation["inputs"]), ("violation", [0, 0]))
        self.assertEqual(violation["allowed_examples"], [1])

    def test_flexible_rule_separates_three_global_choices(self):
        report = review.compare(FIRST, "ensures { result ≤ x }", "x", lambda x, y: 1 << x)
        self.assertEqual(report["status"], "flexible")
        question, = report["review"]
        self.assertEqual(question["kind"], "ambiguity")
        self.assertEqual(question["inputs"], [2, 1])
        self.assertEqual(question["policies"], {"x": 2, "min(x, y)": 1, "0": 0})

    def test_exact_rule_still_asks_for_confirmation(self):
        report = portable.analyze(ZERO, "ensures { result ≡ 0 }")
        self.assertEqual(report["status"], "exact")
        self.assertEqual(report["review"], [
            dict(kind="confirm", samples=[dict(inputs=[0, 0], observed=0)])])


if __name__ == "__main__":
    unittest.main()

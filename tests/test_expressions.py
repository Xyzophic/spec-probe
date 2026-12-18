"""Check parsing and replay offline. Cross-check Z3 if installed."""
from itertools import product
import sys
import unittest
from unittest.mock import patch

from discovery.expressions import Expression

try:
    import z3
except ModuleNotFoundError:
    z3 = None


class CheckedExpressions(unittest.TestCase):
    def test_arithmetic_is_unbounded_except_for_explicit_operations(self):
        with patch.dict(sys.modules, {"z3": None}):
            for text, expected in (
                ("-x + y * 3", 510), ("x * y", 65025), ("wrap(x + y)", 254),
                ("saturate(x + y)", 255), ("wrap(-x)", 1), ("saturate(-x)", 0),
                ("max(-x, min(123, abs(-y)))", 123), ("-8 // 3", -3), ("-8 % 3", 1),
                ("1 if x != y else 2", 2),
            ):
                with self.subTest(text=text):
                    term = Expression(text, ["x", "y"], 8)
                    value = term.concrete(dict(x=255, y=255))
                    self.assertIs(type(value), int)
                    self.assertEqual(value, expected)

    def test_width_and_sign(self):
        for bits in (1, 8, 16, 32, 64):
            limit = 1 << bits
            wrap = Expression("wrap(i)", ["i"], bits)
            clamp = Expression("saturate(i)", ["i"], bits)
            for i in (-limit - 3, -limit, -1, 0, 1, limit - 1, limit, limit + 1):
                with self.subTest(bits=bits, i=i):
                    self.assertEqual(wrap.concrete({"i": i}), i % limit)
                    self.assertEqual(clamp.concrete({"i": i}), max(0, min(limit - 1, i)))

    def test_boolean_types_and_chained_comparison(self):
        rule = Expression("not (0 <= x < y <= 7) or (True if x == 1 else False)",
                          {"x", "y"}, 8, boolean=True)
        for x, y in product(range(-1, 9), repeat=2):
            self.assertIs(rule.concrete(dict(x=x, y=y)), not (0 <= x < y <= 7) or x == 1)

    def test_binding_validation_all_branches(self):
        expr = Expression("1 if True else x", {"x", "unused"}, 8)
        self.assertEqual(expr.concrete({"x": 3}), 1)
        for env in ({}, {"x": False}, {"x": 1.0}, {"x": "3"}, {"x": None}):
            with self.subTest(env=env), self.assertRaises(ValueError):
                expr.concrete(env)

    def test_constructor_validation(self):
        for width in (False, 0, -1, 8.0, 257, 1 << 32):
            with self.subTest(width=width), self.assertRaises(ValueError):
                Expression("1", [], width)
        for names in (None, "xx", [[1]], [None], ["x y"], ["if"], ["K"]):
            with self.subTest(names=names), self.assertRaises(ValueError):
                Expression("1", names, 8)
        with self.assertRaises(ValueError):
            Expression("True", [], 8, boolean=1)

    def test_rejects_malformed_or_executable_syntax(self):
        for text in (
            None, 5, "", " ", "x +", "x # ignored", "x\x00", "ｘ", "ｍax(x, y)", "missing",
            "__import__('os').system('echo unsafe')", "globals()", "eval(x)", "x.bit_count()",
            "x.__class__", "x[0]", "(x := 1)", "(lambda: 5)()", "[x for x in y]", "x; y",
            "(x,)", "(x for x in y)", "x if True else missing", "2 if True else globals()",
            "min(x)", "min(x,y,1)", "max()", "max(x, y=2)", "abs(*x)", "wrap(x,y)",
            "saturate(x, **y)", "abs(x)(y)", "True and False", "None", "1.0", "2e0", "1j",
            "x / 2", "x ** 2", "x << 1", "x & y", "+x", "~x", "x ^ y",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                Expression(text, {"x", "y"}, 8)

    def test_rejects_implicit_coercion_and_wrong_result_type(self):
        for boolean, invalid in (
            (False, ("True", "x < 2", "-False", "1 + True", "x * (x == 1)", "abs(False)",
                     "min(x, False)", "wrap(True)", "x if x else 1", "1 if True else False")),
            (True, ("1", "x", "not 0", "x and True", "False or x", "False and missing",
                    "x == False", "True < 2", "1 < x <= False", "True if x < 1 else 0",
                    "x is y", "x in y")),
        ):
            for text in invalid:
                with self.subTest(text=text), self.assertRaises(ValueError):
                    Expression(text, {"x", "y"}, 8, boolean=boolean)

    def test_divisors_must_be_positive_integer_literals(self):
        for op, divisor in product(("//", "%"), ("0", "-1", "True", "y", "(1+1)", "abs(3)")):
            with self.subTest(op=op, divisor=divisor), self.assertRaises(ValueError):
                Expression(f"x {op} {divisor}", {"x", "y"}, 8)

    def test_resource_limits(self):
        maximum = (1 << 128) - 1
        self.assertEqual(Expression(str(maximum), [], 8).concrete({}), maximum)
        for text, message in ((" " * 4096 + "1", "characters"), ("-" * 32 + "1", "levels"),
                              (" < ".join(["0"] * 129), "nodes"), (str(1 << 128), "literal"),
                              ("0x" + "f" * 1024, "literal")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                Expression(text, [], 8, boolean=message == "nodes")
        for text in ("(" * 1500 + "1" + ")" * 1500, "-" * 4095 + "1"):
            with self.assertRaises(ValueError):
                Expression(text, [], 8)


@unittest.skipUnless(z3 is not None, "requires optional z3-solver")
class SymbolicExpressions(unittest.TestCase):
    def test_constants_have_z3_sorts(self):
        for text, answer in (
            ("True", True), ("False", False), ("1 == 2", False), ("3 < 4 <= 5", True),
            ("7", 7), ("-9 // 2", -5), ("-9 % 2", 1), ("wrap(-2)", 254),
            ("saturate(999)", 255), ("abs(-33)", 33), ("min(1, max(2, 3))", 1),
            ("0 if True else 1", 0), ("True if False else False", False),
        ):
            with self.subTest(text=text):
                boolean = type(answer) is bool
                term = Expression(text, [], 8, boolean=boolean).symbolic({})
                self.assertTrue(z3.is_bool(term) if boolean else z3.is_int(term))
                self.assertTrue(z3.is_true(z3.simplify(term == answer)))

    def test_noninteger_and_missing_bindings(self):
        term = Expression("x", ["x"], 8)
        for value in (False, 1.5, None, z3.Bool("b"), z3.BitVec("v", 8), z3.Real("r")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                term.symbolic({"x": value})
        with self.assertRaises(ValueError):
            term.symbolic({})
        self.assertTrue(z3.is_int(term.symbolic({"x": 0})))

    def test_context_propagation(self):
        ctx = z3.Context()
        x = z3.Int("x", ctx=ctx)
        term = Expression("x + y // 3", ["x", "y"], 8)
        self.assertEqual(term.symbolic({"x": x, "y": 2}).ctx, ctx)
        self.assertEqual(Expression("0", [], 8).symbolic({"x": x}).ctx, ctx)
        with self.assertRaises(ValueError):
            term.symbolic({"x": x, "y": z3.Int("y")})

    def test_signed_floor_and_remainder(self):
        x = z3.Int("x")
        for d in (1, 2, 3, 7, 256, (1 << 64) - 1):
            terms = [Expression(f"x {op} {d}", {"x"}, 64) for op in ("//", "%")]
            formulae = [expr.symbolic({"x": x}) for expr in terms]
            for n in (-2 * d - 1, -d, -d + 1, -1, 0, 1, d - 1, d, d + 1, 1 << 100):
                with self.subTest(n=n, d=d):
                    actual = tuple(z3.simplify(z3.substitute(f, (x, z3.IntVal(n)))).as_long()
                                   for f in formulae)
                    self.assertEqual(actual, divmod(n, d))
                    self.assertEqual(actual, tuple(expr.concrete({"x": n}) for expr in terms))

    def test_differential_symbolic_substitution(self):
        x, y = z3.Ints("x y")
        for text, boolean in (
            ("wrap((x - y) * 3 + 1) if x != y else saturate(-x)", False),
            ("abs(min(x, y)) - max(x, -y) + (x - y) % 7", False),
            ("0 <= x < y <= 7 or not (y > x and x >= -2)", True),
            ("x == 0 if x != y else y < 1", True),
        ):
            expr = Expression(text, {"x", "y"}, 8, boolean=boolean)
            formula = expr.symbolic(dict(x=x, y=y))
            for a, b in product((-300, -1, 0, 1, 3, 7, 255, 256), repeat=2):
                with self.subTest(text=text, a=a, b=b):
                    term = z3.substitute(formula, (x, z3.IntVal(a)), (y, z3.IntVal(b)))
                    concrete = expr.concrete(dict(x=a, y=b))
                    self.assertTrue(z3.is_true(z3.simplify(term == concrete)))


if __name__ == "__main__":
    unittest.main()

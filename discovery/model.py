"""A tiny, language-independent expression model and exact rule synthesis."""
from dataclasses import dataclass
from itertools import product
import operator

from spec_probe import BYTE

SIZE = 256 ** 2
OPS = {"<": operator.lt, "<=": operator.le, "==": operator.eq,
       ">": operator.gt, ">=": operator.ge, "!=": operator.ne}


def pairs():
    return product(BYTE, repeat=2)


def value(term, x, y):
    if term == "x":
        return x
    if term == "y":
        return y
    return int(term)


@dataclass(frozen=True)
class Test:
    left: str
    op: str
    right: str

    def holds(self, x, y):
        return OPS[self.op](value(self.left, x, y), value(self.right, x, y))

    def clauses(self):
        """Positive and negative guards, in the finite reviewer's grammar."""
        a, b = self.left, self.right
        if self.op == "==":
            return f"{a} ≡ {b}", f"({a} < {b}) ⊎ ({b} < {a})"
        if self.op == "<":
            return f"{a} < {b}", f"{b} ≤ {a}"
        raise ValueError("Only canonical comparisons are used in learned rules")


@dataclass(frozen=True)
class Branch:
    test: Test
    yes: "str | Branch"
    no: "str | Branch"


def evaluate(expr, x, y):
    while isinstance(expr, Branch):
        expr = expr.yes if expr.test.holds(x, y) else expr.no
    return value(expr, x, y)


def formula(expr):
    if isinstance(expr, str):
        return f"result ≡ {expr}"
    pos, neg = expr.test.clauses()
    return f"(({pos}) × ({formula(expr.yes)})) ⊎ (({neg}) × ({formula(expr.no)}))"


def mask(truth):
    """One bit per input pair, ordered by x then y."""
    packed = bytearray(SIZE // 8)
    for i, flag in enumerate(truth):
        if flag:
            packed[i // 8] |= 1 << (i % 8)
    return int.from_bytes(packed, "little")


def guards(numbers):
    """Enumerate split masks without re-evaluating each threshold 65,536 times."""
    for a, op, b in (("x", "<", "y"), ("y", "<", "x"), ("x", "==", "y")):
        test = Test(a, op, b)
        yield test, mask(test.holds(x, y) for x, y in pairs())
    all_pairs = (1 << SIZE) - 1
    stripe = all_pairs // ((1 << 256) - 1)
    for k in sorted(numbers):
        for arg, before, equal in (
            ("x", (1 << (256 * k)) - 1, ((1 << 256) - 1) << (256 * k)),
            ("y", stripe * ((1 << k) - 1), stripe << k),
        ):
            yield Test(arg, "<", str(k)), before
            yield Test(str(k), "<", arg), all_pairs ^ (before | equal)
            yield Test(arg, "==", str(k)), equal


def infer(outputs, numbers):
    """Fit a shallow decision tree from observations and a vocabulary of literals.

    No body, names, declared contract, benchmark metadata or reference outputs
    are available here. Prefer fewer tests, then deterministic vocabulary order.
    """
    if len(outputs) != SIZE:
        raise ValueError("Expected one output for each byte pair")
    leaves = [("x", mask(z == i // 256 for i, z in enumerate(outputs))),
              ("y", mask(z == i % 256 for i, z in enumerate(outputs)))]
    for k in sorted(numbers & set(outputs)):
        leaves.append((str(k), mask(z == k for z in outputs)))
    return fit_tree(leaves, list(guards(numbers)))


class NoFit(ValueError):
    """A well-formed table has no exact tree in this vocabulary."""


def fit_tree(leaves, splits):
    """Find a small exact tree from opaque labels and their input coverage masks."""
    def fit(rows, depth):
        for name, matches in leaves:
            if rows & matches == rows:
                return 0, name
        if not depth:
            return None
        best = None
        for test, bits in splits:
            yes = rows & bits
            if not yes or yes == rows:
                continue
            a = fit(yes, depth - 1)
            if a is None:
                continue
            b = fit(rows ^ yes, depth - 1)
            if b is None:
                continue
            cost = 1 + a[0] + b[0]
            if best is None or cost < best[0]:
                best = cost, Branch(test, a[1], b[1])
                if cost == 1:
                    break
        return best

    fitted = fit((1 << SIZE) - 1, 2)
    if fitted is None:
        raise NoFit("No exact decision tree found in the supported vocabulary")
    return fitted[1]

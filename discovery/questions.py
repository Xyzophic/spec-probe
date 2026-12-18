"""Prompt for intent at decision boundaries and replay owner-provided examples."""
from spec_probe import BYTE, ALL, parse

from .model import Branch, evaluate


def ties(test):
    """Enumerate equal operands at this comparison. Prefer nonzero examples."""
    ordered = (*range(1, 256), 0)
    if test.left in ("x", "y") and test.right in ("x", "y"):
        for i in ordered:
            yield i, i
    else:
        arg, threshold = ((test.left, int(test.right)) if test.left in ("x", "y")
                          else (test.right, int(test.left)))
        for i in ordered:
            yield (threshold, i) if arg == "x" else (i, threshold)


def boundaries(candidate, allowed):
    """Show one reachable tie per split where flipping the choice changes the result."""
    def visit(expr, path):
        if not isinstance(expr, Branch):
            return
        for x, y in ties(expr.test):
            if any(t.holds(x, y) != required for t, required in path):
                continue
            current = evaluate(expr, x, y)
            alternative = evaluate(expr.no if expr.test.holds(x, y) else expr.yes, x, y)
            if current == alternative:
                continue
            yield dict(inputs=[x, y], observed=current, alternative=alternative,
                       alternative_allowed=bool(allowed(x, y) & (1 << alternative)))
            break
        yield from visit(expr.yes, path + [(expr.test, True)])
        yield from visit(expr.no, path + [(expr.test, False)])

    return list(visit(candidate, []))


def owner_examples(body, allowed, examples):
    return check_examples(lambda x, y: evaluate(body, x, y), allowed, examples)


def validate_examples(examples):
    seen = {}
    for x, y, z in examples:
        if any(type(n) is not int or n not in BYTE for n in (x, y, z)):
            raise ValueError("Expected three bytes per owner example")
        if seen.setdefault((x, y), z) != z:
            raise ValueError(f"Conflicting expected answers for ({x}, {y})")


def check_examples(result_at, allowed, examples):
    """Check a reviewer's decisions independently of any learned expression."""
    examples = list(examples)
    validate_examples(examples)
    for x, y, z in examples:
        actual = result_at(x, y)
        yield dict(inputs=[x, y], expected=z, observed=actual, matches_body=(actual == z),
                   allowed_by_rule=bool(allowed(x, y) & (1 << z)))


def enrich(fn, candidate, report, examples):
    allowed = parse(fn.clause) if fn.clause else lambda x, y: ALL
    report["boundaries"] = boundaries(candidate, allowed)
    report["expectations"] = list(owner_examples(fn.body, allowed, examples))
    return all(row["matches_body"] and row["allowed_by_rule"] for row in report["expectations"])

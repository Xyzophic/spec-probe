"""Prompt for intent at decision boundaries and replay owner-provided examples."""
import re

from spec_probe import BYTE, ALL, parse, values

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


def tie_probes(fn, allowed):
    """Choose up to twelve equal-input pairs from syntax alone, then replay them."""
    # The reader has already removed comments and normalized parameter names.
    literals = sorted(fn.numbers | {int(n) for n in re.findall(r"\b[0-9]+\b", fn.clause or "")})
    selected = {0, 1, 254, 255}
    # Reserve the endpoints, then prefer exact literals to their neighbors.
    for offset in (0, -1, 1):
        for n in literals:
            if n + offset in BYTE and len(selected) < 12:
                selected.add(n + offset)

    rows = []
    for n in sorted(selected):
        actual = evaluate(fn.body, n, n)
        choices = values(allowed(n, n))
        examples = choices
        if len(choices) > 3:
            middle = actual if actual in choices[1:-1] else choices[len(choices) // 2]
            examples = [choices[0], middle, choices[-1]]
        rows.append(dict(inputs=[n, n], observed=actual, allowed_by_rule=actual in choices,
                         allowed_count=len(choices), allowed_examples=examples))
    return rows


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


def enrich(fn, candidate, report, examples, *, probe_ties=False):
    allowed = parse(fn.clause) if fn.clause else lambda x, y: ALL
    report["boundaries"] = boundaries(candidate, allowed)
    report["expectations"] = list(owner_examples(fn.body, allowed, examples))
    if probe_ties:
        report["tie_probes"] = tie_probes(fn, allowed)
    return all(row["matches_body"] and row["allowed_by_rule"] for row in report["expectations"])

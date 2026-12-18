"""Discover a small executable rule from a table, without source or language hints."""
from collections import Counter
import math
import operator

from spec_probe import ALL, parse, BYTE
from .model import Branch, NoFit, SIZE, fit_tree, guards, mask, pairs
from .review import compare

# JSON expressions have an opcode followed by arguments. Use mathematical integers
# inside a rule. Only the final answer must be a byte.
OPS = {
    "lt": operator.lt, "eq": operator.eq, "and": operator.and_, "or": operator.or_,
    "xor": operator.xor, "floor_mean": lambda a, b: (a + b) // 2,
    "ceil_mean": lambda a, b: (a + b + 1) // 2,
    "sat_add": lambda a, b: min(255, a + b), "sat_sub": lambda a, b: max(0, a - b),
    "wrap_add": lambda a, b: (a + b) % 256, "wrap_sub": lambda a, b: (a - b) % 256,
    "abs_diff": lambda a, b: abs(a - b), "gcd": math.gcd,
}


def bind(expr):
    """Interpret a JSON rule without using eval, compiling or loading subject code."""
    if expr == "x":
        return lambda x, y: x
    if expr == "y":
        return lambda x, y: y
    if type(expr) is int and expr in BYTE:
        return lambda x, y: expr
    if not isinstance(expr, list) or not expr:
        raise ValueError("Invalid portable expression")
    op, *args = expr
    if not isinstance(op, str):
        raise ValueError("Invalid portable operator")
    if op == "if" and len(args) == 3:
        test, yes, no = map(bind, args)
        return lambda x, y: yes(x, y) if test(x, y) else no(x, y)
    if op == "member" and len(args) == 1:
        if not isinstance(args[0], list) or len(args[0]) > 64 or any(
                not isinstance(p, list) or len(p) != 2 or any(type(i) is not int or i not in BYTE
                                                             for i in p) for p in args[0]):
            raise ValueError("Expected a list of at most 64 byte pairs")
        members = frozenset(tuple(p) for p in args[0])
        return lambda x, y: int((x, y) in members)
    if op not in OPS or len(args) != 2:
        raise ValueError("Unknown portable operator or arity")
    function = OPS[op]
    a, b = map(bind, args)
    return lambda x, y: function(a(x, y), b(x, y))


def describe(expr):
    if not isinstance(expr, list):
        return str(expr)
    op, *args = expr
    if op == "member":
        return f"1 on {len(args[0])} listed pairs, 0 elsewhere"
    if op == "if":
        test, yes, no = map(describe, args)
        return f"if {test} then {yes} else {no}"
    a, b = map(describe, args)
    if op in ("lt", "eq", "and", "or", "xor"):
        token = {"lt": "<", "eq": "==", "and": "&", "or": "|", "xor": "^"}[op]
        return f"({a} {token} {b})"
    return f"{op}({a}, {b})"


def _expression(tree):
    if not isinstance(tree, Branch):
        return tree
    return ["if", tree.test, _expression(tree.yes), _expression(tree.no)]


def _hints(table):
    """Suggest constants at row/column changes and unary masks from distinct slices."""
    constants, extra = {0, 255}, []
    residual = {z for i, z in enumerate(table) if z != i >> 8 and z != i % 256}
    if len(residual) <= 8:
        constants.update(residual)
    for arg, slices in (("x", [table[i::256] for i in BYTE]),
                        ("y", [table[i*256:(i+1)*256] for i in BYTE])):
        # Each slice is a function of arg. Its index is the opposite argument.
        changes = [i for i in range(1, 256) if slices[i] != slices[i-1]]
        if len(changes) <= 6:
            constants.update(changes)
        distinct = set(slices)
        if len(distinct) <= 8:
            for s in sorted(distinct):
                keep, add = s[255] & ~s[0], s[0]
                if not keep or keep == 255 or not all(((v & keep) | add) == s[v] for v in BYTE):
                    continue
                base = ["and", arg, keep]
                extra.append(["or", base, add] if add else base)
        # A frequent positive difference suggests subtraction with a constant.
        drops = Counter(i-z for s in slices for i, z in enumerate(s) if i > z)
        for delta, count in drops.most_common(2):
            if count >= 256:
                extra.append(["sat_sub", arg, delta])
    return constants, extra


def infer(table):
    if not isinstance(table, bytes) or len(table) != SIZE:
        raise ValueError("Expected 65,536 bytes in x-major order")
    if table.count(table[0]) == SIZE:
        return table[0]
    # A rare true set is represented honestly as a lookup, never as a recovered
    # algorithm. Cap its size so an arbitrary truth table cannot pass this way.
    if set(table) == {0, 1} and table.count(1) <= 64:
        return ["member", [list(divmod(i, 256)) for i, z in enumerate(table) if z]]
    for op in OPS:
        if op in ("lt", "eq"):
            continue
        f = OPS[op]
        if all(f(x, y) == z for (x, y), z in zip(pairs(), table)):
            return [op, "x", "y"]
    numbers, extra = _hints(table)
    terms = ["x", "y", *sorted(numbers & set(table)), *extra]
    leaves = []
    for expr in terms:
        f = bind(expr)
        leaves.append((expr, mask(f(x, y) == z for (x, y), z in zip(pairs(), table))))
    splits = []
    for test, bits in guards(numbers):
        a, b = [int(n) if n.isdecimal() else n for n in (test.left, test.right)]
        splits.append((["eq" if test.op == "==" else "lt", a, b], bits))
    for arg, index in (("x", 0), ("y", 1)):
        for bit in (1, 2, 4, 8, 16, 32, 64, 128):
            splits.append((["and", arg, bit], mask(p[index] & bit for p in pairs())))
    return _expression(fit_tree(leaves, splits))


def analyze(table, clause=None):
    """Fit without the proposed contract, then verify all rows and review the contract."""
    try:
        expr = infer(table)
    except NoFit:
        # Keep the observed contract evidence usable when synthesis is inconclusive.
        report = compare(table, clause, None, None)
        report.update(expression=None, declared=clause, representation="observations")
        return report
    f = bind(expr)
    report = compare(table, clause, describe(expr), lambda x, y: 1 << f(x, y))
    report.update(expression=expr, declared=clause,
                  representation="lookup" if isinstance(expr, list) and expr[0] == "member"
                  else "formula")
    return report


def contrast(first, second, clause):
    """Distinguish local flexibility from two globally acceptable policies."""
    if any(not isinstance(t, bytes) or len(t) != SIZE for t in (first, second)):
        raise ValueError("Expected two complete tables")
    allowed = parse(clause) if clause is not None else lambda x, y: ALL
    mismatches = [0, 0]
    differing = joint = 0
    witness = None
    for i, (a, b) in enumerate(zip(first, second)):
        x, y = divmod(i, 256)
        choices = allowed(x, y)
        ok = [bool(choices & (1 << z)) for z in (a, b)]
        for k in range(2):
            mismatches[k] += not ok[k]
        if a != b:
            differing += 1
            if all(ok):
                joint += 1
                if witness is None:
                    witness = dict(inputs=[x, y], first=a, second=b)
    return dict(different_pairs=differing, both_allowed_differences=joint,
                excluded_pairs=mismatches, both_conform=not any(mismatches), witness=witness)

"""Checked integer expressions with concrete and optional Z3 interpretations.

Python supplies the parser only. Validate the entire tree before interpreting
it, including unreachable branches. Variables and intermediate results are
mathematical integers. Only wrap and saturate depend on the unsigned width.
"""
import ast
import keyword
import operator
import re


_ARITHMETIC = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
}
_COMPARISONS = {
    ast.Lt: operator.lt, ast.LtE: operator.le, ast.Eq: operator.eq,
    ast.NotEq: operator.ne, ast.GtE: operator.ge, ast.Gt: operator.gt,
}
_ARITY = {"min": 2, "max": 2, "abs": 1, "wrap": 1, "saturate": 1}


def _parse(text):
    if type(text) is not str or not 1 <= len(text) <= 4096:
        raise ValueError("Expected an expression of 1 through 4096 characters")
    # Reject comments, escapes and Unicode identifier normalization up front.
    if not re.fullmatch(r"[A-Za-z0-9_()+*/%<>=!,\t\r\n -]+", text):
        raise ValueError("Unsupported character in ASCII expression")
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except (SyntaxError, RecursionError, ValueError) as exc:
        raise ValueError("Invalid expression syntax") from exc
    if sum(1 for _ in ast.walk(tree)) > 256:
        raise ValueError("Expression exceeds 256 syntax nodes")
    return tree.body


def _check(node, expected, names, used, depth=1):
    """Check the expected type top-down. Booleans never coerce to integers."""
    if depth > 32:
        raise ValueError("Expression exceeds 32 levels")

    def check(child, kind):
        _check(child, kind, names, used, depth + 1)

    if isinstance(node, ast.Constant) and type(node.value) is expected:
        if expected is int and node.value.bit_length() > 128:
            raise ValueError("Integer literal exceeds 128 bits")
        return
    if isinstance(node, ast.Name) and expected is int:
        if node.id not in names:
            raise ValueError(f"Unknown variable {node.id!r}")
        used.add(node.id)
        return
    if isinstance(node, ast.IfExp):
        check(node.test, bool)
        check(node.body, expected)
        check(node.orelse, expected)
        return
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.Not if expected is bool else ast.USub):
            check(node.operand, expected)
            return
    if isinstance(node, ast.BinOp) and expected is int and type(node.op) in _ARITHMETIC:
        check(node.left, int)
        check(node.right, int)
        if isinstance(node.op, (ast.FloorDiv, ast.Mod)):
            if not isinstance(node.right, ast.Constant) or node.right.value <= 0:
                raise ValueError("Divisor must be a positive integer literal")
        return
    if isinstance(node, ast.Compare) and expected is bool:
        check(node.left, int)
        for op, right in zip(node.ops, node.comparators):
            if type(op) not in _COMPARISONS:
                raise ValueError("Unsupported comparison")
            check(right, int)
        return
    if isinstance(node, ast.BoolOp) and expected is bool and isinstance(node.op, (ast.And, ast.Or)):
        for value in node.values:
            check(value, bool)
        return
    if isinstance(node, ast.Call) and expected is int:
        if (not isinstance(node.func, ast.Name) or node.keywords or
                _ARITY.get(node.func.id) != len(node.args)):
            raise ValueError("Unsupported function or arguments")
        for arg in node.args:
            check(arg, int)
        return
    raise ValueError(f"Expected a supported {expected.__name__} expression, got {type(node).__name__}")


class Expression:
    """Parse once, then evaluate with bindings for all referenced variables."""

    def __init__(self, text, names, bits, *, boolean=False):
        if type(bits) is not int or not 1 <= bits <= 256:
            raise ValueError("Expected an integer width from 1 through 256")
        if type(boolean) is not bool:
            raise ValueError("Expected a boolean result type flag")
        if isinstance(names, (str, bytes)):
            raise ValueError("Expected a collection of variable names")
        try:
            allowed = frozenset(names)
        except TypeError as exc:
            raise ValueError("Expected a collection of variable names") from exc
        if any(type(n) is not str or not n.isascii() or not n.isidentifier() or keyword.iskeyword(n)
               for n in allowed):
            raise ValueError("Expected ASCII variable identifiers")
        self.text = text
        self._limit = 1 << bits
        self._root = _parse(text)
        self._used = set()
        _check(self._root, bool if boolean else int, allowed, self._used)

    def concrete(self, env):
        """Evaluate with Python integers. Missing or noninteger inputs are errors."""
        values = {}
        for name in self._used:
            value = env.get(name)
            if type(value) is not int:
                raise ValueError(f"Expected an integer binding for {name!r}")
            values[name] = value
        return self._interpret(values)

    def symbolic(self, env):
        """Translate to Z3 Int or Bool, including purely constant expressions."""
        import z3

        ctx = next((v.ctx for v in env.values() if z3.is_int(v)), None)
        values = {}
        for name in self._used:
            value = env.get(name)
            if type(value) is int:
                value = z3.IntVal(value, ctx)
            elif not z3.is_int(value) or value.ctx != ctx:
                raise ValueError(f"Expected an integer binding in the same context for {name!r}")
            values[name] = value
        return self._interpret(values, z3, ctx)

    def _interpret(self, values, z3=None, ctx=None):
        limit = self._limit

        def visit(node):
            if isinstance(node, ast.Constant):
                if z3 is None:
                    return node.value
                literal = z3.BoolVal if type(node.value) is bool else z3.IntVal
                return literal(node.value, ctx)
            if isinstance(node, ast.Name):
                return values[node.id]
            if isinstance(node, ast.IfExp):
                test = visit(node.test)
                if z3 is None:
                    return visit(node.body if test else node.orelse)
                return z3.If(test, visit(node.body), visit(node.orelse))
            if isinstance(node, ast.UnaryOp):
                value = visit(node.operand)
                if isinstance(node.op, ast.Not):
                    return not value if z3 is None else z3.Not(value)
                return -value
            if isinstance(node, ast.BinOp):
                a, b = visit(node.left), visit(node.right)
                if z3 is not None and isinstance(node.op, ast.FloorDiv):
                    # Both operands have Int sort. For a positive divisor, SMT
                    # integer division rounds down even on negative dividends.
                    return a / b
                return _ARITHMETIC[type(node.op)](a, b)
            if isinstance(node, ast.Compare):
                terms = [visit(node.left), *map(visit, node.comparators)]
                tests = [_COMPARISONS[type(op)](a, b)
                         for op, a, b in zip(node.ops, terms, terms[1:])]
                return all(tests) if z3 is None else z3.And(tests)
            if isinstance(node, ast.BoolOp):
                conjunction = isinstance(node.op, ast.And)
                if z3 is None:
                    return (all if conjunction else any)(map(visit, node.values))
                return (z3.And if conjunction else z3.Or)(*map(visit, node.values))
            if isinstance(node, ast.Call):
                name = node.func.id
                a, *args = map(visit, node.args)
                if name == "wrap":
                    return a % limit
                if name == "saturate":
                    if z3 is None:
                        return min(max(a, 0), limit - 1)
                    return z3.If(a < 0, 0, z3.If(a >= limit, limit - 1, a))
                if name == "abs":
                    return abs(a) if z3 is None else z3.If(a < 0, -a, a)
                b, = args
                if name == "min":
                    return min(a, b) if z3 is None else z3.If(a <= b, a, b)
                if name == "max":
                    return max(a, b) if z3 is None else z3.If(a >= b, a, b)
            raise AssertionError("Unexpected node in checked expression")

        return visit(self._root)

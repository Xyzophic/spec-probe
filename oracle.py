"""Optional independent check for the two-byte specification experiment.

Requires NumPy. Evaluate the documented fragment directly over every
(x, y, result) triple, then compare both sets of outputs and the review
summary to spec_probe. Only the comparison stage calls the original parser.
This checks agreement within this finite model, not the intended business rule.
"""
import operator
import re

import numpy as np

_N = 256
_X, _Y, _RESULT = np.ogrid[:_N, :_N, :_N]
_TERMS = {"x": _X, "y": _Y, "result": _RESULT, "specs.larger x y": np.maximum(_X, _Y)}
_TERM = r"(?:x|y|result|[0-9]+|specs\.larger\s+x\s+y)"
_OPS = {"≡": operator.eq, "≤": operator.le, "<": operator.lt,
        "×": np.logical_and, "⊎": np.logical_or}


def _group(text):
    """Read one balanced parenthesized operand and return the remainder."""
    if text.startswith("("):
        depth = 0
        for i, char in enumerate(text):
            depth += (char == "(") - (char == ")")
            if depth == 0:
                return text[1:i].strip(), text[i + 1:].strip()
    raise ValueError(f"Expected a complete group in {text!r}")


def _term(text):
    if text.isdecimal():
        return int(text)
    return _TERMS[" ".join(text.split())]


def _eval(text):
    if text.startswith("("):
        left, tail = _group(text)
        if not tail:
            return _eval(left)
        if tail[0] not in ("×", "⊎"):
            raise ValueError(f"Unexpected operator in {text!r}")
        right, rest = _group(tail[1:].strip())
        if rest:
            raise ValueError(f"Unexpected suffix {rest!r}")
        return _OPS[tail[0]](_eval(left), _eval(right))
    match = re.fullmatch(rf"({_TERM})\s*([≡≤<])\s*({_TERM})", text)
    if not match:
        raise ValueError(f"Unrecognized comparison {text!r}")
    a, symbol, b = match.groups()
    return _OPS[symbol](_term(a), _term(b))


def _table(rule):
    match = re.fullmatch(r"\s*ensures\s*\{([^{}]+)\}\s*", rule)
    if not match or len(rule) > 1000:
        raise ValueError("Expected a single supported ensures clause")
    return np.broadcast_to(_eval(match.group(1).strip()), (_N, _N, _N))


def _summary(new, old, example):
    sizes = new.sum(axis=2, dtype=np.uint16)
    counts = {"single": int(np.count_nonzero(sizes == 1))}
    witnesses = {}

    def record(name, pairs, table):
        counts[name] = int(np.count_nonzero(pairs))
        if counts[name]:
            x, y = divmod(int(pairs.argmax()), _N)
            witnesses[name] = {"inputs": [x, y],
                               "examples": np.flatnonzero(table[x, y])[:2].tolist()}

    record("multiple", sizes > 1, new)
    record("impossible", sizes == 0, new)
    for label, a, b in (("newly_allowed", new, old), ("newly_excluded", old, new)):
        change = a & ~b
        record(label, change.any(axis=2), change)
        del change
    x, y = example
    return {"input_pairs": _N ** 2, "counts": counts, "first_witnesses": witnesses,
            "example": {"inputs": [x, y], "allowed": np.flatnonzero(new[x, y]).tolist(),
                        "reference": np.flatnonzero(old[x, y]).tolist()}}


def _check_masks(case, field, table):
    import spec_probe

    actual = spec_probe.parse(case[field])
    packed = np.packbits(table, axis=2, bitorder="little").tobytes()
    width = _N // 8
    for i in range(_N ** 2):
        x, y = divmod(i, _N)
        expected = int.from_bytes(packed[i * width:(i + 1) * width], "little")
        if actual(x, y) != expected:
            raise AssertionError(f"{case['id']} {field} output set differs at ({x}, {y})")


def check_case(case, report):
    """Raise AssertionError on any discrepancy, otherwise return True."""
    candidate = _table(case["rule"])
    baseline = _table(case["baseline"])
    expected = _summary(candidate, baseline, case["example"])
    for field, value in expected.items():
        if report.get(field) != value:
            raise AssertionError(
                f"{case['id']} {field}: expected {value!r}, observed {report.get(field)!r}"
            )
    _check_masks(case, "rule", candidate)
    _check_masks(case, "baseline", baseline)
    return True

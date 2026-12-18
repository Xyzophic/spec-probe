"""Check a requested change relative to a baseline over the full byte-pair domain."""
import json

from .model import SIZE


def _unique_fields(items):
    fields = {}
    for key, value in items:
        if key in fields:
            raise ValueError(f"Duplicate change field {key!r}")
        fields[key] = value
    return fields


def read(path):
    """Accept one inclusive range per argument and a required signed difference."""
    with path.open("rb") as stream:
        data = stream.read(4097)
    if len(data) > 4096:
        raise ValueError("Change file exceeds 4,096 bytes")
    try:
        rule = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_fields)
    except RecursionError as exc:
        raise ValueError("Change file is nested too deeply") from exc
    _validate(rule)
    return rule


def _validate(rule):
    if not isinstance(rule, dict) or set(rule) != {"x", "y", "delta"}:
        raise ValueError("Expected exactly x, y and delta in the change file")
    for axis in ("x", "y"):
        bounds = rule[axis]
        if (not isinstance(bounds, list) or len(bounds) != 2 or
                any(type(n) is not int for n in bounds) or not 0 <= bounds[0] <= bounds[1] <= 255):
            raise ValueError(f"Expected {axis} to be [low, high] with 0 ≤ low ≤ high ≤ 255")
    if type(rule["delta"]) is not int or not 1 <= abs(rule["delta"]) <= 255:
        raise ValueError("Expected a nonzero integer delta from -255 through 255")


def check(before, after, rule):
    """Require the exact delta inside the specified region and equality everywhere else."""
    _validate(rule)
    if any(not isinstance(t, bytes) or len(t) != SIZE for t in (before, after)):
        raise ValueError("Expected two complete byte tables")
    x0, x1 = rule["x"]
    y0, y1 = rule["y"]
    counts = dict(applied=0, preserved=0, unexpected=0, missing=0, wrong_delta=0, out_of_range=0)
    witnesses = {}
    for i, (old, new) in enumerate(zip(before, after)):
        x, y = divmod(i, 256)
        inside = x0 <= x <= x1 and y0 <= y <= y1
        expected = old + rule["delta"] if inside else old
        if new == expected:
            counts["applied" if inside else "preserved"] += 1
            continue
        if not inside:
            kind = "unexpected"
        elif not 0 <= expected <= 255:
            kind = "out_of_range"
        elif old == new:
            kind = "missing"
        else:
            kind = "wrong_delta"
        counts[kind] += 1
        if kind not in witnesses:
            witnesses[kind] = dict(inputs=[x, y], before=old, after=new, expected=expected)
    return dict(rule=rule, counts=counts, witnesses=witnesses, passed=not witnesses)

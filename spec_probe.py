#!/usr/bin/env python3
"""A small, offline specification review experiment. Requires Python 3.10+.

Run:  python3 spec_probe.py
      python3 spec_probe.py --example 255 7 --json
      python3 spec_probe.py --rule 'ensures { (x < result) × (y < result) }'
      python3 spec_probe.py --rule 'ensures { (result ≡ x) ⊎ (result ≡ y) }'
      python3 spec_probe.py --test

Scope: total functions from two unsigned bytes to one unsigned byte. Each
input is independent. The probe enumerates the allowed outputs of a small
model. It does not run code, compile Rattle, or produce an AnTT proof.

The reference is modeled on the max example in Anthropic's Rattle guide:
https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md#contracts
The weaker example is intentional. The guide's actual max has the exact rule.

Supported grammar for a Rattle-style postcondition (UTF-8):
  rule   := 'ensures' '{' expr '}'
  expr   := atom | '(' expr ')' | '(' expr ')' ('×' | '⊎') '(' expr ')'
  atom   := term ('≤' | '<' | '≡') term
  term   := x | y | result | decimal natural | specs.larger x y
Parenthesize each operand of × or ⊎. Only the guide's meaning of
specs.larger is modeled. No imports, user definitions or preconditions.
"""
import argparse
from collections import Counter
from itertools import product
import json
import re
import sys
import unittest

REFERENCE = "ensures { result ≡ specs.larger x y }"
WEAK = "ensures { (x ≤ result) × (y ≤ result) }"
REPAIR = "ensures { ((x ≤ result) × (y ≤ result)) × ((result ≡ x) ⊎ (result ≡ y)) }"
BYTE = range(256)
ALL = (1 << 256) - 1


# Finite model. For fixed inputs, bit i means output i is allowed.
def less_than(n):
    return (1 << min(n, 256)) - 1


def compare(left, op, right):
    if left is None and right is None:  # result compared with itself
        return 0 if op == "<" else ALL
    if left is None:  # result op constant
        if op == "≡":
            return (1 << right) if right < 256 else 0
        return less_than(right + (op == "≤"))
    if right is None:  # constant op result
        if op == "≡":
            return compare(None, op, left)
        return ALL ^ less_than(left + (op == "<"))
    holds = {"≤": left <= right, "<": left < right, "≡": left == right}
    return ALL if holds[op] else 0


def values(bits):
    return [i for i in BYTE if bits & (1 << i)]


def review(rule, baseline, example=(3, 5)):
    """Both inputs are functions (x, y) -> output mask, independent of syntax."""
    counts = Counter(single=0, multiple=0, impossible=0,
                     newly_allowed=0, newly_excluded=0)
    witnesses = {}
    for x, y in product(BYTE, repeat=2):
        new, old = rule(x, y), baseline(x, y)
        size = new.bit_count()
        category = "impossible" if size == 0 else "single" if size == 1 else "multiple"
        counts[category] += 1
        changes = {"newly_allowed": new & ~old, "newly_excluded": old & ~new}
        for label, mask in changes.items():
            counts[label] += int(bool(mask))
        for label, mask in [(category, new), *changes.items()]:
            if label in witnesses or label == "single" or (label in changes and not mask):
                continue
            choices = values(mask)
            witnesses[label] = dict(inputs=[x, y], examples=choices[:2])
    return dict(input_pairs=256**2, counts=dict(counts), first_witnesses=witnesses,
                example=dict(inputs=list(example), allowed=values(rule(*example)),
                             reference=values(baseline(*example))))


# Narrow adapter for a few AnTT-style expressions. Unknown syntax fails closed.
def parse(text):
    if len(text) > 1000:
        raise ValueError("Rule exceeds the 1,000-character demo limit.")
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_.]*|[0-9]+|\S", text)
    if len(tokens) > 160:
        raise ValueError("Too many tokens for this demo.")
    stream = iter(tokens)
    current = next(stream, None)

    def take(*valid):
        nonlocal current
        if current not in valid:
            raise ValueError(f"Expected {' or '.join(valid)}, got {current!r}.")
        token = current
        current = next(stream, None)
        return token

    def term():
        if current and re.fullmatch(r"[0-9]+", current):
            n = int(take(current))
            return lambda x, y: n
        name = take("x", "y", "result", "specs.larger")
        if name == "specs.larger":
            take("x")
            take("y")
            return max
        return {"x": lambda x, y: x, "y": lambda x, y: y,
                "result": lambda x, y: None}[name]

    def expr():
        if current == "(":
            take("(")
            a = expr()
            take(")")
            if current not in ("×", "⊎"):
                return a
            op = take("×", "⊎")
            take("(")
            b = expr()
            take(")")
            if op == "×":
                return lambda x, y: a(x, y) & b(x, y)
            return lambda x, y: a(x, y) | b(x, y)
        left = term()
        op = take("≡", "<", "≤")
        right = term()
        return lambda x, y: compare(left(x, y), op, right(x, y))

    take("ensures")
    take("{")
    result = expr()
    take("}")
    if current is not None:
        raise ValueError("Unexpected content after the rule.")
    return result


class ProbeTests(unittest.TestCase):
    def test_weakened(self):
        report = review(parse(WEAK), parse(REFERENCE))
        self.assertEqual(report["counts"], dict(single=511, multiple=65025,
                         impossible=0, newly_allowed=65025, newly_excluded=0))
        self.assertEqual(report["example"]["allowed"], list(range(5, 256)))

    def test_repair_and_reference(self):
        fixed, ref = parse(REPAIR), parse(REFERENCE)
        for x, y in product(BYTE, repeat=2):
            expected = 1 << (x if x >= y else y)
            self.assertEqual(ref(x, y), expected)
            self.assertEqual(fixed(x, y), expected)

    def test_impossible(self):
        strict = parse("ensures { (x < result) × (y < result) }")
        self.assertEqual(review(strict, parse(REFERENCE))["counts"]["impossible"], 511)

    def test_unique_but_wrong(self):
        counts = review(parse("ensures { result ≡ x }"), parse(REFERENCE))["counts"]
        self.assertEqual(counts["single"], 65536)
        self.assertEqual(counts["newly_excluded"], 32640)

    def test_unsupported(self):
        for rule in ["", WEAK + " junk", "ensures { result ≡ specs.other x y }",
                     "ensures { (result ≡ x) × }", "ensures { x < result + 1 }"]:
            with self.assertRaises(ValueError):
                parse(rule)


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--rule", default=WEAK, help="Proposed postcondition")
    cli.add_argument("--baseline", default=REFERENCE, help="Previously approved rule")
    cli.add_argument("--example", type=int, nargs=2, default=(3, 5), metavar=("X", "Y"))
    cli.add_argument("--json", action="store_true")
    cli.add_argument("--test", action="store_true")
    options = cli.parse_args()
    if options.test:
        unittest.main(argv=[sys.argv[0]])
    if any(n not in BYTE for n in options.example):
        cli.error("Inputs must be integers from 0 to 255.")
    try:
        report = review(parse(options.rule), parse(options.baseline), options.example)
    except ValueError as error:
        cli.error(str(error))
    report.update(rule=options.rule, baseline=options.baseline,
                  scope="Independent u8 result sets per input pair. No AnTT proof.")
    if options.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return
    print(report["scope"])
    print("Baseline  ", options.baseline)
    print("Proposed  ", options.rule)
    print("\nInput pairs by number of permitted outputs")
    c = report["counts"]
    for label, key in [("None", "impossible"), ("One", "single"), ("Several", "multiple")]:
        print(f"  {label:12} {c[key]:6,}")
    print(f"\nInputs with newly allowed outcomes   {c['newly_allowed']:,}")
    print(f"Inputs with newly excluded outcomes  {c['newly_excluded']:,}")
    for label, witness in report["first_witnesses"].items():
        print(f"  {label.replace('_', ' ')} at {witness['inputs']}", witness["examples"] or "(no output)")
    e = report["example"]
    print(f"\nExample inputs {e['inputs']}")
    for label in ["reference", "allowed"]:
        outputs = e[label]
        print(f"  {label:10} {len(outputs)} possible", outputs if len(outputs) <= 5
              else f"(examples {outputs[0]}, {outputs[1]}, {outputs[-1]})")
    if options.rule == WEAK and options.baseline == REFERENCE:
        print("\nShould the result have to equal one of the inputs?")
        repaired, ref = parse(REPAIR), parse(REFERENCE)
        if any(repaired(x, y) != ref(x, y) for x, y in product(BYTE, repeat=2)):
            raise RuntimeError("Repair check failed.")
        print("If yes, this rule agrees with the reference on every input pair.")
        print(REPAIR)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Replay five historical regression examples on bounded integer models."""
import argparse
import json
from pathlib import Path
import sys

from discovery.symbolic import Model, analyze, evaluate_pair, load

HERE = Path(__file__).resolve().parent / "evaluation" / "history"
QUERIES = {"domain", "before_violation", "after_violation", "change_violation",
           "difference", "ambiguity"}
SAT = {"broad": {"domain", "difference", "ambiguity"},
       "refined": {"domain", "before_violation"}}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def replay(case, key):
    """Check the upstream answer, reconstructed baseline and local contract effects."""
    name = case["name"]
    inputs = key["inputs"]
    a, b = evaluate_pair(case, inputs)
    prior, expected = key["reconstructed_before"], key["expected"]
    check(type(prior) is int and type(expected) is int and prior != expected,
          f"{name} needs distinct integer outputs")
    check((a, b) == (prior, expected),
          f"{name} expected ({prior}, {expected}), got ({a}, {b})")
    refined = dict(case, ensures=f"({case['ensures']}) and ({key['refinement']})")
    witness = dict(inputs=inputs, before=a, after=b)
    broad, strict = Model(case), Model(refined)
    check(broad.verify("difference", witness) and not broad.verify("change_violation", witness),
          f"{name} should permit both outputs and the change")
    check(strict.verify("before_violation", witness) and not strict.verify("after_violation", witness),
          f"{name} refinement should reject only the old output")
    return dict(**witness, expected=expected), refined


def solve_case(case, phase):
    report = analyze(case)
    statuses = {k: row["status"] for k, row in report["queries"].items()}
    expected = {k: "sat" if k in SAT[phase] else "unsat" for k in QUERIES}
    check(statuses == expected, f"{case['name']} {phase} unexpected query results {statuses}")
    return report


def run(*, solve=False):
    keys = load(HERE / "oracle.json")
    paths = sorted((HERE / "cases").glob("*.json"))
    check(len(paths) == 5 and {p.stem for p in paths} == keys.keys(),
          "Expected five models and one matching oracle record per model")
    rows = {}
    for path in paths:
        name = path.stem
        case = load(path)
        check(case["name"] == name, f"Wrong model name in {path}")
        row, refined = replay(case, keys[name])
        if solve:
            row["broad"] = solve_case(case, "broad")
            row["refined"] = solve_case(refined, "refined")
        rows[name] = row
    return dict(scope="Historical test replay on reconstructed models only", cases=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--solve", action="store_true", help="also run both sets of Z3 queries")
    parser.add_argument("--json", action="store_true", help="print all results and solver witnesses")
    args = parser.parse_args()
    report = run(solve=args.solve)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return
    print(report["scope"])
    for name, row in report["cases"].items():
        print(f"{name:18} {row['before']} -> {row['after']}  expected {row['expected']}")
    print("PASS  Replayed all five historical examples.")
    if args.solve:
        print("PASS  60 Z3 query results matched across broad and refined contracts.")


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        print(f"FAILED  {exc}", file=sys.stderr)
        sys.exit(1)

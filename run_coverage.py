#!/usr/bin/env python3
"""Measure how often proposed inputs expose a disagreement with an independent rule."""
import argparse
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import re

from discovery import questions, rattle
from discovery.model import pairs, SIZE
from review_study import prompt
from spec_probe import parse

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "evaluation/coverage/cases.json"
RESULT = ROOT / "results/coverage.json"


def select(source):
    """Select inputs from source alone, before reading any intended rule."""
    first = re.match(r"At \(([0-9]+), ([0-9]+)\)", prompt(source))
    if first is None:
        raise ValueError("Expected a concrete review prompt")
    fn = rattle.read(source)
    ties = questions.tie_probes(fn, parse(fn.clause))
    choices = [tuple(map(int, first.groups())), *(tuple(t["inputs"]) for t in ties)]
    return list(dict.fromkeys(choices))


def hit_probability(bad, budget):
    """Probability of hitting a defect with budget distinct uniform byte pairs."""
    return 1 - comb(SIZE - bad, budget) / comb(SIZE, budget)


def score(row, choices):
    fn = rattle.read(row["source"].encode())
    actual, intended = parse(fn.clause), parse(row["intended"])

    def differs(x, y):
        return actual(x, y) != intended(x, y)

    bad = 0
    for x, y in pairs():
        if not actual(x, y) or not intended(x, y):
            raise ValueError(f"Incomplete relation in {row['id']}")
        bad += differs(x, y)
    if bool(bad) is not row["defective"]:
        raise ValueError(f"Unexpected contract comparison in {row['id']}")
    hits = [[x, y] for x, y in choices if differs(x, y)]
    return dict(id=row["id"], mismatch_pairs=bad, inputs=[list(p) for p in choices],
                first_hit=differs(*choices[0]), hits=hits,
                uniform_hit_probability=round(hit_probability(bad, len(choices)), 8))


def measure():
    raw = CASES.read_bytes()
    cases = json.loads(raw)
    proposals = [select(case["source"].encode()) for case in cases]
    rows = [score(case, choices) for case, choices in zip(cases, proposals)]
    return dict(cases_sha256=sha256(raw).hexdigest(), cases=len(rows),
                defective=sum(bool(r["mismatch_pairs"]) for r in rows),
                first=sum(r["first_hit"] for r in rows),
                combined=sum(bool(r["hits"]) for r in rows),
                pairs=sum(len(r["inputs"]) for r in rows),
                uniform_expected=round(sum(r["uniform_hit_probability"] for r in rows), 4),
                records=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print the freshly computed results")
    args = parser.parse_args()
    report = measure()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        if report != json.loads(RESULT.read_bytes()):
            raise SystemExit("Coverage has changed. Inspect --json.")
        print("Matched the recorded results for", report["cases"], "cases.")
        print("Defective rules exposed out of", report["defective"])
        print("First question", report["first"])
        print("First plus tie probes", report["combined"], "across", report["pairs"], "distinct case/input pairs")
        print("Uniform sampling with the same per-case budget would expose",
              report["uniform_expected"], "rules in expectation.")


if __name__ == "__main__":
    main()

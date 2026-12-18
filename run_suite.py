#!/usr/bin/env python3
"""Run the 20 specification examples with the original spec_probe engine.

Python 3.10+ with no dependencies. --cross-check additionally requires NumPy.
An expected failure of a proposed rule is a passing benchmark test.
"""
import argparse
import csv
import hashlib
import json
from itertools import product
from pathlib import Path
import sys

import spec_probe as probe

HERE = Path(__file__).resolve().parent
PROBE_SHA256 = '63887733759fe491748b2515dcdb2815d5ceafa43389e75d55bb252e25c902be'
N = 256**2


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expand(ranges):
    return [v for lo, hi in ranges for v in range(lo, hi + 1)]


def display(numbers):
    groups = []
    for n in numbers:
        if groups and groups[-1][1] == n - 1:
            groups[-1][1] = n
        else:
            groups.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in groups) or "none"


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def run_case(case, cross_check):
    rule = probe.parse(case["rule"])
    base = probe.parse(case["baseline"])
    example = case["example"]
    check(len(example) == 2 and all(type(n) is int and n in probe.BYTE for n in example),
          "example must be a pair of bytes")
    # Always run the same review() used by the original command-line prototype.
    report = probe.review(rule, base, tuple(example))
    c = report["counts"]
    exp = case["expected"]
    check(report["input_pairs"] == N == c["single"] + c["multiple"] + c["impossible"],
          "input counts do not partition the domain")
    check(c == exp["counts"], f"observed {c}, expected {exp['counts']}")
    for label in ["allowed", "reference"]:
        expected = expand(exp[f"example_{label}_ranges"])
        check(report["example"][label] == expected, f"{label} example did not match")
    check(report["example"]["allowed"] != report["example"]["reference"],
          "the curated example does not expose a difference")

    # Count each input pair once even if it both loses and gains outcomes.
    differing = 0
    for x, y in product(probe.BYTE, repeat=2):
        old = base(x, y)
        check(old != 0, f"reference has no output at {x}, {y}")
        differing += rule(x, y) != old
    check(0 < differing <= N, "expected some policy difference")
    if cross_check:
        from oracle import check_case
        check_case(case, report)
    if c["impossible"]:
        finding = "no valid output for some inputs"
    elif c["multiple"]:
        finding = "multiple outputs for some inputs"
    else:
        finding = "unique but different"
    return dict(id=case["id"], title=case["title"], finding=finding,
                different_pairs=differing, passed=True, report=report)


def controls():
    # Distinguish legitimate choice from divergence and logical equivalence from textual identity.
    exact = probe.review(probe.parse(probe.REPAIR), probe.parse(probe.REFERENCE))
    flex = probe.review(probe.parse("ensures { (result ≡ x) ⊎ (result ≡ y) }"),
                        probe.parse("ensures { (result ≡ y) ⊎ (result ≡ x) }"))
    for name, r, many in [("equivalent_max", exact, 0), ("permitted_choice", flex, 65280)]:
        c = r["counts"]
        check(c["multiple"] == many and c["single"] == N - many and
              c["newly_allowed"] == c["newly_excluded"] == c["impossible"] == 0,
              f"control failed: {name}")
    return {"equivalent_max": exact, "permitted_choice": flex}


def summarize(results):
    counts = [r["report"]["counts"] for r in results]
    return {
        "examples": len(results), "input_pairs_per_case": N,
        "case_input_pairs": len(results) * N,
        "at_least_one_multi_output": sum(c["multiple"] > 0 for c in counts),
        "at_least_one_impossible": sum(c["impossible"] > 0 for c in counts),
        "both_multi_and_impossible": sum(c["multiple"] > 0 and c["impossible"] > 0 for c in counts),
        "unique_but_different": sum(c["single"] == N and r["different_pairs"] > 0
                                    for c, r in zip(counts, results)),
        "different_case_input_pairs": sum(r["different_pairs"] for r in results),
        "passed": sum(r["passed"] for r in results)
    }


def save(folder, cases, results, cross_check, fixtures, checked_controls):
    payload = dict(
        scope="Independent finite byte model. Tests measure agreement with authored fixtures.",
        engine_sha256=digest(HERE / "spec_probe.py"), examples_sha256=digest(fixtures),
        python_version=sys.version.split()[0], independent_check=bool(cross_check),
        summary=summarize(results), cases=results, controls=checked_controls)
    if cross_check:
        import numpy as np
        payload["numpy_version"] = np.__version__
        payload["oracle_sha256"] = digest(HERE / "oracle.py")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    rows = []
    for case, data in zip(cases, results):
        rep, demo = data["report"], data["report"]["example"]
        rows.append(dict(id=data["id"], title=data["title"], section=case["section"],
                         finding=data["finding"], input_pairs=N, **rep["counts"],
                         different_pairs=data["different_pairs"],
                         x_name=case["inputs"]["x"], x=demo["inputs"][0],
                         y_name=case["inputs"]["y"], y=demo["inputs"][1],
                         output=case["output"], proposed_outputs=display(demo["allowed"]),
                         reference_outputs=display(demo["reference"]), question=case["question"],
                         intended_policy=case["intended_policy"], rule=case["rule"],
                         baseline=case["baseline"], test="PASS"))
    with (folder / "summary.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(payload["summary"], indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cross-check", action="store_true", help="independently check with NumPy")
    parser.add_argument("--out", type=Path, default=HERE / "rerun", help="report output directory")
    args = parser.parse_args()
    if args.cross_check:
        try:
            import numpy
        except ImportError:
            parser.error("--cross-check requires NumPy. Omit the flag to use only Python.")
    if digest(HERE / "spec_probe.py") != PROBE_SHA256:
        print("Note: current engine differs from the original file.", file=sys.stderr)
    fixtures = HERE / "examples.json"
    cases = json.loads(fixtures.read_text(encoding="utf-8"))
    check([c["id"] for c in cases] == [f"{i:02d}" for i in range(1, 21)],
          "expected 20 ordered cases with IDs 01 through 20")
    check(len(set((c["rule"], c["baseline"]) for c in cases)) == 20, "duplicate rule pair")
    results, errors = [], []
    for case in cases:
        try:
            result = run_case(case, args.cross_check)
            results.append(result)
            print(f"{case['id']} PASS  {case['title']:<28} {result['different_pairs']:6,} changed pairs", flush=True)
        except (AssertionError, ValueError, KeyError) as error:
            errors.append(f"{case['id']} FAIL  {error}")
            print(errors[-1], file=sys.stderr, flush=True)
    if errors:
        raise SystemExit(f"{len(errors)} failures. No reports written.")
    checked_controls = controls()
    print("2 controls passed (separate from the 20 cases).")
    save(args.out, cases, results, args.cross_check, fixtures, checked_controls)


if __name__ == "__main__":
    main()

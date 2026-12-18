#!/usr/bin/env python3
"""Review recorded byte tables or explicitly run trusted standalone Rust functions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from discovery import change, portable, rust
from discovery.model import SIZE
from discovery.questions import check_examples, validate_examples
from spec_probe import ALL, parse


def read_table(path):
    with Path(path).open("rb") as stream:
        data = stream.read(SIZE + 1)
    if len(data) != SIZE:
        raise ValueError("Expected a raw table of 65,536 bytes")
    return data


def scan(args):
    allowed = parse(args.rule) if args.rule is not None else lambda x, y: ALL
    # Reject malformed or contradictory examples before running a compiler.
    validate_examples(args.expect)
    requested = change.read(args.require_change) if args.require_change else None

    def review(data):
        row = portable.analyze(data, args.rule)
        row["expectations"] = list(check_examples(
            lambda x, y: data[256*x + y], allowed, args.expect))
        return row

    report = {"scope": "One observed byte per input pair. No native proof or intent claim."}
    if args.rustc is not None:
        if not args.function:
            raise ValueError("Provide --function NAME with --rustc")
        source = args.file.read_bytes()
        first, version = rust.sample(source, args.function, args.rustc)
        report.update(compiler=version, source_sha256=sha256(source).hexdigest(),
                      function=args.function)
        if args.against:
            second, _ = rust.sample(source, args.against, args.rustc)
            report["other_function"] = args.against
    else:
        if args.function:
            raise ValueError("--function requires --rustc")
        first = read_table(args.file)
        if args.against:
            second = read_table(args.against)
    report["first"] = review(first)
    if args.against:
        report["second"] = review(second)
        report["comparison"] = portable.contrast(first, second, args.rule)
        if requested is not None:
            report["change"] = change.check(first, second, requested)
    return report


def describe(report):
    print(report["scope"])
    for k, label in (("first", "First"), ("second", "Second")):
        if k not in report:
            continue
        row = report[k]
        behavior = row["inferred"] or "No compact fit. Using observed results only."
        print(f"{label}   {behavior}   {row['status'].upper()}")
        for q in row["expectations"]:
            suffix = "" if q["allowed_by_rule"] else " The rule excludes the expected answer."
            print(f"At {q['inputs']} expected {q['expected']}, observed {q['observed']}.{suffix}")
        if row["representation"] == "lookup":
            print("Accepted pairs", row["expression"][1])
        if row["declared"] is None:
            continue
        for q in row["review"]:
            if q["kind"] == "confirm":
                print("The rule fixes every result. Does it capture the intended behavior?")
            elif q["kind"] == "impossible":
                print(f"No result satisfies the rule at {q['inputs']}.")
            elif q["kind"] == "violation":
                print(f"At {q['inputs']} the rule excludes {q['observed']}. "
                      f"Should the rule or the implementation change?")
            elif "comparison" not in report:
                print(f"At {q['inputs']} the rule allows {q['allowed_count']} outputs. "
                      f"Should all of them remain valid?")
    if "comparison" in report:
        diff = report["comparison"]
        print(f"The outputs differ on {diff['different_pairs']:,} of 65,536 pairs.")
        if report["first"]["declared"] is None:
            print("No separate output rule was supplied." if "change" in report
                  else "No written rule was supplied.")
        elif diff["both_conform"]:
            print("Both satisfy the supplied rule on all pairs.")
        else:
            a, b = diff["excluded_pairs"]
            print(f"The rule excludes the first answer on {a:,} pairs and the second on {b:,}.")
        if diff["witness"] and "change" not in report:
            w = diff["witness"]
            x, y = w["inputs"]
            print(f"At ({x}, {y}), should {w['first']} and {w['second']} both be allowed?")

    if "change" in report:
        result = report["change"]
        counts = result["counts"]
        status = "PASS" if result["passed"] else "FAIL"
        print(f"Requested change   {status}  {counts['applied']:,} changed as requested, "
              f"{counts['preserved']:,} stayed unchanged as requested.")
        labels = {"unexpected": "Unexpected changes", "missing": "Missing changes",
                  "wrong_delta": "Wrong amounts", "out_of_range": "Impossible byte results"}
        for kind, row in result["witnesses"].items():
            x, y = row["inputs"]
            print(f"{labels[kind]} ({counts[kind]:,}). At ({x}, {y}), "
                  f"{row['before']} became {row['after']}. Expected {row['expected']}.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("file", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--table", action="store_true", help="read raw bytes without execution")
    mode.add_argument("--rustc", metavar="PATH", help="compile and RUN trusted code as your user")
    parser.add_argument("--function", help="Rust function in the supplied file")
    parser.add_argument("--against", help="second table path or Rust function in the same file")
    parser.add_argument("--rule", help="review an independent ensures clause over x, y and result")
    parser.add_argument("--expect", metavar=("X", "Y", "Z"), nargs=3, action="append",
                        type=int, default=[], help="require this result for every function")
    parser.add_argument("--require-change", type=Path, metavar="FILE",
                        help="require the JSON delta inside its input ranges and no changes outside")
    parser.add_argument("--require-conformance", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.require_conformance and args.rule is None:
        parser.error("--require-conformance needs --rule")
    if args.require_change and not args.against:
        parser.error("--require-change needs --against")
    if args.against == "":
        parser.error("Expected a second function name or table path")
    try:
        report = scan(args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        describe(report)
    if "change" in report and not report["change"]["passed"]:
        return 1
    for key in ("first", "second"):
        if key in report:
            row = report[key]
            if args.require_conformance and row["status"] == "conflict":
                return 1
            if any(not (q["matches_body"] and q["allowed_by_rule"]) for q in row["expectations"]):
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

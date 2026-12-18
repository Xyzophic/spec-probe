#!/usr/bin/env python3
"""Infer the observed behavior of one small Rattle function and review its contract."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from discovery import questions, rattle, review


def discover(source):
    return _analyze(source, rattle.read(source))


def _analyze(source, fn):
    candidate, report = review.analyze(fn.observations(), fn.numbers, fn.clause)
    report["inferred"] = fn.display(report["inferred"])
    report["valid_simple_policies"] = [fn.display(p) for p in report["valid_simple_policies"]]
    for row in report["review"]:
        if "policies" in row:
            row["policies"] = {fn.display(k): v for k, v in row["policies"].items()}
    report.update(function=fn.name, parameters=list(fn.parameters),
                  source_sha256=sha256(source).hexdigest(), explicit_total=fn.total,
                  declared=fn.display(fn.clause) if fn.clause else None,
                  scope="Modeled byte returns only. Inferred behavior needs human review.")
    return candidate, report


def describe(report):
    name = report["function"]
    args = ", ".join(report["parameters"])
    print(f"{name}({args})   {report['status'].upper()}")
    print("Declared  ", report["declared"] or "No ensures clause")
    print("Observed  ", report["inferred"])
    print(report["scope"])
    c = report["counts"]
    print(f"Of {report['input_pairs']:,} input pairs, {c['ambiguous']:,} allow several results, "
          f"{c['impossible']:,} allow none, and {c['violations']:,} exclude the body's "
          "answer while allowing another.")
    for q in report["review"]:
        kind = q["kind"]
        if kind == "confirm":
            for sample in q["samples"]:
                print(f"{name}({', '.join(map(str, sample['inputs']))}) returns {sample['observed']}.")
            print("The rule fixes every result. Do these examples reflect the intended behavior?")
            continue
        x, y = q["inputs"]
        print(f"\n{name}({x}, {y}) returns {q['observed']}.")
        if kind == "impossible":
            print("No byte satisfies the rule. Which requirement should change?")
            continue
        examples = ", ".join(map(str, q["allowed_examples"]))
        if not report["declared"]:
            print(f"Without an ensures clause, all 256 bytes remain possible, including {examples}.")
        elif q["allowed_count"] == 1:
            print(f"The rule requires {examples}.")
        else:
            print(f"The rule permits {q['allowed_count']} results, including {examples}.")
        if kind == "violation":
            print("Should the body change, or is the rule excluding a valid result?")
        else:
            print("Should the other permitted answers remain valid?")
        if q["policies"]:
            print("Policies allowed on every input" if report["declared"] else "Example policies")
            for policy, output in q["policies"].items():
                print(f"  {policy} returns {output} here.")

    for row in report.get("boundaries", []):
        x, y = row["inputs"]
        alt = row["alternative"]
        allowed = "allows" if row["alternative_allowed"] else "excludes"
        detail = f"The current rule {allowed} {alt}." if report["declared"] else "No rule is written."
        print(f"\nAt the boundary, {name}({x}, {y}) returns {row['observed']}. "
              f"Should it return {alt} instead? {detail}")
    if "tie_probes" in report:
        print("\nEqual inputs near literals and byte endpoints")
        for row in report["tie_probes"]:
            x, y = row["inputs"]
            count, examples = row["allowed_count"], row["allowed_examples"]
            detail = f"{count} allowed result{'s' if count != 1 else ''}"
            if examples:
                numbers = ", ".join(map(str, examples))
                detail += f" including {numbers}" if len(examples) < count else f" ({numbers})"
            if not row["allowed_by_rule"]:
                detail += " (observed result excluded)"
            print(f"  {name}({x}, {y}) returns {row['observed']}. {detail}.")
    for row in report.get("expectations", []):
        x, y = row["inputs"]
        allowed = "allowed" if row["allowed_by_rule"] else "excluded"
        detail = f"{allowed} by the rule" if report["declared"] else "no written rule"
        print(f"\n{name}({x}, {y}) was expected to return {row['expected']} ({detail}). "
              f"The body returns {row['observed']}.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--probe-ties", action="store_true",
                        help="show up to 12 equal-input examples near literals and byte endpoints")
    parser.add_argument("--expect", nargs=3, type=int, action="append", default=[],
                        metavar=("X", "Y", "Z"), help="require this example result, repeatable")
    parser.add_argument("--native", type=Path, metavar="CHECKOUT",
                        help="check the prediction with a trusted Rattle checkout and built AnTT")
    parser.add_argument("--require-conformance", action="store_true",
                        help="exit 1 if an input has no answer or the body violates the clause")
    args = parser.parse_args(argv)
    try:
        with args.file.open("rb") as stream:
            source = stream.read(4097)
        fn = rattle.read(source)
        candidate, report = _analyze(source, fn)
        agreed = questions.enrich(fn, candidate, report, args.expect, probe_ties=args.probe_ties)
        if args.native:
            from discovery.prediction import render
            from native.prediction_check import check
            proof, names = render(source, candidate, report)
            report["native"] = check(args.native, source, proof, names)
    except RuntimeError as exc:
        print(f"Native check failed. {exc}", file=sys.stderr)
        return 1
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        describe(report)
        if args.native:
            print("Both kernels verified a possible execution returning the inferred result "
                  "for every input pair. Other executions remain open.")
    return int(not agreed or (args.require_conformance and report["status"] == "conflict"))


if __name__ == "__main__":
    sys.exit(main())

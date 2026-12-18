#!/usr/bin/env python3
"""Check a pair of bounded integer models and their requested change with Z3."""
import argparse
import json
from pathlib import Path
import sys

from discovery.symbolic import analyze, load


def describe(report):
    print(report["name"], report["status"].upper(), sep="  ")
    print(report["scope"])
    for name, answer in report["queries"].items():
        print(f"  {name:18} {answer['status']}", end="")
        if answer["status"] == "sat":
            row = answer["witness"]
            args = ", ".join(f"{k}={v}" for k, v in row["inputs"].items())
            print(f"  ({args})  before={row['before']}  after={row['after']}", end="")
            if "options" in row:
                lo, hi = row["options"]
                print(f"  Should the rule allow both {lo} and {hi}?", end="")
            if "result" in row:
                print(f"  result={row['result']}", end="")
        if "reason" in answer:
            print(f"  {answer['reason']}", end="")
        print()
    if report["policy_failures"]:
        print("Rejected by policy", ", ".join(report["policy_failures"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("model", type=Path, help="JSON model, up to 32 KiB")
    parser.add_argument("--timeout-ms", type=int, default=5000, help="per query, default 5000")
    parser.add_argument("--json", action="store_true", help="emit machine-readable results")
    parser.add_argument("--smt2", type=Path, metavar="NEW_DIR",
                        help="export each solver query for independent inspection")
    parser.add_argument("--require-unique", action="store_true",
                        help="reject a rule allowing two outputs at any input")
    parser.add_argument("--require-stable-contract", action="store_true",
                        help="reject any added or removed output relative to prior_ensures")
    args = parser.parse_args(argv)
    try:
        case = load(args.model)
        gates = []
        if args.require_unique:
            gates.append("ambiguity")
        if args.require_stable_contract:
            if not isinstance(case, dict) or "prior_ensures" not in case:
                raise ValueError("--require-stable-contract needs prior_ensures")
            gates += ["added_output", "removed_output"]
        queries = {} if args.smt2 else None
        report = analyze(case, args.timeout_ms, smt2=queries)
        report["policy_checks"] = gates
        failures = [key for key in gates if report["queries"][key]["status"] == "sat"]
        report["policy_failures"] = failures
        if failures:
            report["status"] = "fail"
        if args.smt2:
            args.smt2.mkdir()
            for name, text in queries.items():
                with (args.smt2 / f"{name}.smt2").open("x", encoding="ascii") as stream:
                    stream.write(text)
    except ImportError:
        parser.error("Install the optional solver with python3 -m pip install z3-solver==4.13.3.0")
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        describe(report)
    return {"pass": 0, "fail": 1, "unknown": 3, "vacuous": 3}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())

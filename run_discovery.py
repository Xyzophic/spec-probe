#!/usr/bin/env python3
"""Reproduce the 12-case discovery experiment. Use --native to rerun both kernels."""
import argparse
import json
from pathlib import Path
import sys

from discover import discover
from discovery.prediction import render
from native import prediction_check
from prove import HERE, REVISION, digest, source_bytes


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_record(name, source, proof, names, record):
    """Detect stale proof inputs and incomplete reports. This cannot verify a proof."""
    modules = record["generated_module_sha256"]
    require(record["source_sha256"] == digest(source) and
            modules["Bytes"] == digest(source_bytes(source).encode()) and
            modules["Prediction"] == record["prediction_sha256"] == digest(proof.encode()) and
            modules["Machine"] == digest((HERE / "native/Execution.antt").read_bytes()) and
            modules["Source"] == digest(prediction_check.lowering_module().encode()) and
            record["rattle_revision_used_for_reference"] == REVISION,
            f"{name} has stale proof inputs")
    require(set(record["statement_hashes"]) == set(prediction_check.THEOREMS + names) and
            record["kernel_checks"] == ["new", "proved"] and record["axioms"] == [] and
            record["input_pairs"] == 65536 and record["wrong_prediction"] == "TypeMismatch in b0",
            f"{name} has an incomplete proof record")


def run(checkout=None):
    cases = {p.name: p.read_bytes() for p in sorted((HERE / "evaluation/cases").glob("*.rt"))}
    require(len(cases) == 12, "Expected 12 cases")
    # Finish every prediction before opening the answers or the recorded first run.
    predicted = {name: discover(source) for name, source in cases.items()}
    reports = {name: result[1] for name, result in predicted.items()}
    answers = json.loads((HERE / "evaluation/oracle.json").read_bytes())
    require(len(answers) == len(cases) and {r["file"] for r in answers} == set(cases),
            "Oracle must have exactly one row per case")
    for row in answers:
        name = row["file"]
        for key in ("outputs_sha256", "counts"):
            require(reports[name][key] == row[key], f"{name} differs from oracle on {key}")
    snapshot = (HERE / "results/discovery.json").read_bytes()
    encoded = json.dumps(reports, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    require(snapshot == encoded.encode(), "Discovery report differs from the first run")
    print(f"PASS  12 output hashes, all 48 counts and first-run report {digest(snapshot)}", flush=True)

    records = json.loads((HERE / "results/discovery-native.json").read_bytes())
    require(records.keys() == cases.keys(), "Proof records do not match the case list")
    for name, source in cases.items():
        proof, names = render(source, *predicted[name])
        check_record(name, source, proof, names, records[name])
        if checkout:
            print(f"Checking {name} with both kernels...", flush=True)
            fresh = prediction_check.check(checkout, source, proof, names)
            require(fresh == records[name], f"{name} passed but the proof report changed")
    if checkout:
        print("PASS  Both kernels checked all 12 predictions. Every wrong prediction failed.")
    else:
        print("PASS  Recorded proof inputs match. No kernels ran. Use --native to recheck.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--native", type=Path, metavar="CHECKOUT",
                        help="use a trusted Rattle checkout with built AnTT tools")
    args = parser.parse_args()
    try:
        run(args.native)
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        print(f"FAILED  {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

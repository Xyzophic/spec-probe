#!/usr/bin/env python3
"""Replay recorded results, or recompile nine examples with --live CHECKOUT."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from discover import discover
from discovery import portable, prediction, rattle, rust
from discovery.model import SIZE, pairs
from prove import HERE, REVISION, digest
from run_discovery import check_record, require

FIXTURES = HERE / "evaluation/portable"
RESULT = HERE / "results/portable.json"
NUM = ("average_floor", "average_ceil", "gcd")
INTERVAL = "ensures { ((x ≤ result) × (result ≤ y)) ⊎ ((y ≤ result) × (result ≤ x)) }"


def extract(root, manifest):
    """Check whole inputs and the exact bytes of each standalone Rust fragment."""
    sources = {}
    for path, fingerprint in manifest["files"].items():
        data = (root / path).read_bytes()
        require(digest(data) == fingerprint, f"Unexpected {path}. Use revision {REVISION}")
        sources[path] = data.splitlines(keepends=True)
    fragments = {}
    for name, record in manifest["fragments"].items():
        out = bytearray()
        for path, ranges in record["lines"]:
            for span in ranges.split(","):
                ends = [int(v) for v in span.split("-")]
                out.extend(b"".join(sources[path][ends[0]-1:ends[-1]]))
        require(digest(out) == record["sha256"], f"Unexpected extraction for {name}")
        fragments[name] = bytes(out)
    return fragments


def observe(root, manifest):
    """Execute only reviewed fragments and the locked crate using trusted tools."""
    tables = {}
    for name, source in extract(root, manifest).items():
        tables[name], version = rust.sample(source, name, "rustc")
    with tempfile.TemporaryDirectory(prefix="spec-probe-num-") as target:
        p = subprocess.run(["cargo", "run", "--locked", "--offline", "--quiet",
                            "--target-dir", target], cwd=FIXTURES / "num",
                           capture_output=True, timeout=180)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace")[-2000:])
    require(len(p.stdout) == SIZE * len(NUM), "Expected three complete crate tables")
    for i, name in enumerate(NUM):
        tables[name] = p.stdout[i*SIZE:(i+1)*SIZE]
    return tables, version


def replay(report):
    tables = {}
    for name, record in report["cases"].items():
        f = portable.bind(record["expression"])
        tables[name] = bytes(f(x, y) for x, y in pairs())
    return tables


def evaluate(tables, manifest):
    expected = manifest["outputs_sha256"]
    require(tables.keys() == expected.keys(), "Changed case list")
    for name, data in tables.items():
        require(digest(data) == expected[name], f"Unexpected output for {name}")

    source = (FIXTURES / "register.rt").read_bytes()
    model = rattle.read(source)
    require(model.observations() == tables["target"], "Register choices differ")
    recorded = json.loads((HERE / "results/register-native.json").read_bytes())
    proof, names = prediction.render(source, *discover(source))
    check_record("register", source, proof, names, recorded["native"])
    require(recorded["outputs_sha256"] == digest(tables["target"]), "Changed native table")

    # These are review hypotheses, not imported contracts from the upstream files.
    clauses = {
        "average_floor": INTERVAL, "average_ceil": INTERVAL,
        "gcd": "ensures { (result ≤ x) ⊎ (result ≤ y) }",
        "own_flags": "ensures { result ≤ 23 }",
        "left_by": "ensures { result ≤ x }",
        "target": model.clause,
        "division_width": "ensures { (result ≡ 4) ⊎ (result ≡ 8) }",
        "is_escape": "ensures { result ≤ 1 }", "is_header": "ensures { result ≤ 1 }",
    }
    cases = {n: portable.analyze(tables[n], rule) for n, rule in clauses.items()}
    lo, hi = tables["average_floor"], tables["average_ceil"]
    rounding = portable.contrast(lo, hi, INTERVAL)
    require(rounding["both_conform"] and all((a != b) == bool((x + y) % 2)
            for (x, y), a, b in zip(pairs(), lo, hi)), "Unexpected rounding behavior")
    return dict(cases=cases, rounding=rounding, odd_sums_exactly_match_differences=True,
                source_revision=REVISION, register_model_sha256=digest(source),
                inputs_sha256=digest((FIXTURES / "upstream.json").read_bytes()),
                cargo_lock_sha256=digest((FIXTURES / "num/Cargo.lock").read_bytes()))


def run(root=None):
    manifest = json.loads((FIXTURES / "upstream.json").read_bytes())
    if root:
        tables, version = observe(root, manifest)
        print(f"Collected fresh tables using {version}.")
    else:
        tables = replay(json.loads(RESULT.read_bytes())["evaluation"])
        print("Replaying saved rules against output hashes. No compiler or kernel ran.")
    report = evaluate(tables, manifest)
    saved = json.loads(RESULT.read_bytes())
    require(report == saved["evaluation"], "Recorded evaluation differs")
    for name, row in report["cases"].items():
        print(f"{name:16}  {row['inferred']}")
    print("PASS  All nine output hashes, the rounding comparison and register model agree.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--live", type=Path, metavar="CHECKOUT",
                        help="run trusted Rust tools, code and dependencies with your privileges")
    args = parser.parse_args()
    try:
        run(args.live)
    except (ValueError, RuntimeError, OSError, KeyError, subprocess.TimeoutExpired) as e:
        print(f"FAILED  {e}", file=sys.stderr)
        sys.exit(1)

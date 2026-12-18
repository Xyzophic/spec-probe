#!/usr/bin/env python3
"""Check wider models, saved Rust observations and optionally fresh Rust calls."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from discovery.symbolic import Model, analyze, evaluate_pair, load

HERE = Path(__file__).resolve().parent / "evaluation" / "wide"
CRATE = ("Cargo.toml", "Cargo.lock", "src/main.rs")
SEED = "spec-probe-wide-v1"
SAMPLES = 512
QUERIES = {"domain", "before_violation", "after_violation", "difference",
           "ambiguity", "change_violation"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def corpus(case):
    """Return the frontier grid and a separate deterministic full-width sample."""
    bits, name = case["bits"], case["name"]
    width = len(case["inputs"])
    top = (1 << bits) - 1
    points = {0, 1, 2, top // 2, top // 2 + 1, top - 1, top}
    if name == "pages":
        points.update((4095, 4096, 4097))
        points.update(range(top - 4096, top + 1))
    if name == "elapsed":
        points.update((999999, 1000000, 1000001, 999999999, 1000000000, 1000000001))
    if name == "quota":
        points.update((1023, 1024, 1025))
    if name == "allocation":
        points.update((63, 64, 65, top - 64, top - 63, top - 62))

    def allowed(row):
        return name != "range" or row[0] <= row[1]

    boundary = [row for row in product(sorted(points), repeat=width) if allowed(row)]
    seeded = []
    counter = 0
    while len(seeded) < SAMPLES:
        block = sha256(f"{SEED}/{name}/{counter}".encode()).digest()
        counter += 1
        row = tuple(int.from_bytes(block[i:i+8], "little") & top for i in range(0, width*8, 8))
        if allowed(row):
            seeded.append(row)
    return boundary, seeded


def encode(name, values):
    return f"{name} {' '.join(map(str, values))}\n".encode("ascii")


def sample(case, calls):
    """Hash only fixed samples. Solver witnesses can change on every invocation."""
    boundary, seeded = corpus(case)
    name = case["name"]
    inputs, outputs = sha256(), sha256()
    stats = {}
    for label, rows in (("boundary", boundary), ("seeded", seeded)):
        differences = 0
        for values in rows:
            a, b = evaluate_pair(case, dict(zip(case["inputs"], values, strict=True)))
            request, expected = encode(name, values), f"{a} {b}\n".encode("ascii")
            calls.append((request, expected))
            inputs.update(request)
            outputs.update(expected)
            differences += a != b
        stats[label] = dict(rows=len(rows), differences=differences)
    return dict(**stats, inputs_sha256=inputs.hexdigest(), outputs_sha256=outputs.hexdigest())


def witnesses(case, key, report, calls):
    """Grade query outcomes separately and replay every satisfiable witness."""
    name, queries = case["name"], report["queries"]
    check(report["status"] == key["status"], f"{name} returned {report['status']}")
    check(set(queries) == QUERIES and set(key["sat"]) <= QUERIES, f"{name} has changed queries")
    model = Model(case)
    for query, row in queries.items():
        expected = "sat" if query in key["sat"] else "unsat"
        check(row["status"] == expected, f"{name} {query} expected {expected}, got {row['status']}")
        if expected == "sat":
            witness = row["witness"]
            check(model.verify(query, witness), f"Invalid witness in {name} {query}")
            values = [witness["inputs"][p] for p in case["inputs"]]
            calls.append((encode(name, values),
                          f"{witness['before']} {witness['after']}\n".encode("ascii")))


def compare_outputs(calls, output):
    rows = output.splitlines(keepends=True)
    check(len(rows) == len(calls), f"Rust returned {len(rows)} rows for {len(calls)} calls")
    for (request, expected), observed in zip(calls, rows):
        check(observed == expected, f"Rust disagreed for {request.strip()!r}. "
              f"Expected {expected.strip()!r}, got {observed.strip()!r}")


def compile_and_check(sources, calls):
    """Stage only the fixed, fingerprinted files. Cargo and the local cache must be trusted."""
    with tempfile.TemporaryDirectory(prefix="spec-probe-wide-") as directory:
        root = Path(directory)
        (root / "src").mkdir()
        for path in CRATE:
            (root / path).write_bytes(sources[path])

        def run(command, data=b""):
            result = subprocess.run(command, cwd=root, input=data, capture_output=True, timeout=180)
            if result.returncode:
                raise RuntimeError(result.stderr.decode(errors="replace")[-2000:])
            return result.stdout

        version = run(["rustc", "-Vv"]).decode().splitlines()
        output = run(["cargo", "run", "--locked", "--offline", "--quiet"],
                     b"".join(request for request, _ in calls))
        compare_outputs(calls, output)
        return version


def run(*, replay=False, live=False):
    """Compare stored or fresh query answers and every sampled pair with the record."""
    check(not (replay and live), "Choose replay or live mode")
    saved = load(HERE / "observations.json")
    keys = load(HERE / "key.json")
    cases = sorted((HERE / "cases").glob("*.json"))
    paths = [*CRATE, "key.json", *(f"cases/{p.name}" for p in cases)]
    sources = {p: (HERE / p).read_bytes() for p in paths}
    fingerprints = {k: sha256(v).hexdigest() for k, v in sources.items()}
    check(fingerprints == saved["files_sha256"], "Changed Rust source, lockfile, model or key")
    check(cases and {p.stem for p in cases} == keys.keys() == saved["cases"].keys(),
          "Changed case list")
    calls, rows = [], {}
    result = dict(seed=SEED, cases=rows, files_sha256=fingerprints)
    for path in cases:
        case = load(path)
        name = path.stem
        check(case["name"] == name, f"Unexpected name for {path}")
        prior = saved["cases"][name]
        stats = sample(case, calls)
        for k, value in stats.items():
            check(value == prior[k], f"Unexpected {k} for {name}")
        if replay:
            verdict = prior
        else:
            witnesses(case, keys[name], prior, [])
            verdict = analyze(case)
            result["solver"] = verdict["solver"]
        witnesses(case, keys[name], verdict, calls)
        rows[name] = dict(status=verdict["status"], queries=verdict["queries"], **stats)
    check(saved["calls"] == len(calls) and saved["seed"] == SEED, "Changed sample plan")
    result["calls"] = len(calls)
    if live:
        result["rustc"] = compile_and_check(sources, calls)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--replay", action="store_true", help="check saved witnesses without Z3 or Cargo")
    mode.add_argument("--live", action="store_true", help="also use trusted Cargo and its offline cache")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = run(replay=args.replay, live=args.live)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return
    print(report.get("solver", "Saved witnesses only"),
          report.get("rustc", ["Saved Rust sample hashes only"])[0], sep=" / ")
    total = 0
    for name, row in report["cases"].items():
        n = row["boundary"]["rows"] + row["seeded"]["rows"]
        total += n
        print(f"{name:12} {row['status']}  {n:5} fixed samples")
    print(f"PASS  Expected outcomes for {len(report['cases'])} cases, "
          f"{total} fixed samples and {report['calls'] - total} witness rows.")


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, RuntimeError, ValueError, KeyError, TypeError,
            subprocess.TimeoutExpired) as exc:
        print(f"FAILED  {exc}", file=sys.stderr)
        sys.exit(1)

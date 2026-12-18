#!/usr/bin/env python3
"""Check Spec Probe's native proofs against a trusted Rattle checkout."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

from native import contracts, examples

HERE = Path(__file__).resolve().parent
REVISION = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
FINGERPRINTS = {
    "antt/Cargo.lock": "c8c347f6a3fadb2ff47ae90d5407c86db8d345a13157a2f02df9d7765ea49447",
    "rattle/reference/src/Program/Crates.antt": "33f685139b4706d94375aa81f6defadb655dfa7d7fce883f6d8295e7efdba135",
    "rattle/logic/semantics/machine/src/Machine.antt": "5c757f34a9d479edee94b2079bc3540fd7a70e18acd4bfad3a008b1597bc597a",
    "rattle/logic/semantics/denotation/src/Denotation.antt": "61d0e1897e337f559cf59a64c4daf6057c90df2601b391072e8eae4cc8359e64",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tools(root):
    """Detect obvious version skew. The caller must trust the checkout and binaries."""
    for path, expected in FINGERPRINTS.items():
        if digest((root / path).read_bytes()) != expected:
            raise ValueError(f"Unexpected {path}. Use anthropics/rattle at {REVISION}.")
    binaries = [root / "antt/target/release" / name for name in ("antt", "antt-core")]
    for path in binaries:
        if not path.is_file() or not os.access(path, os.X_OK):
            raise FileNotFoundError(f"Build the native tools first. Missing executable {path}")
    return binaries


MODULES = ("Mir", "Extract", "Source", "Max", "Prediction", "Machine")
THEOREMS = (
    "Max.outlier", "Max.repair", "Max.gap", "Source.source_contract", "Source.lowered",
    "Machine.returns_max", "Machine.verified_example",
) + tuple(f"Examples.case_{i:02}_{rule}_range" for i in range(1, 21)
          for rule in ("rule", "baseline"))
LIMITS = ["-j", "2", "--process-memory", "2800MiB", "--step-limit", "4000000000"]


def source_bytes(data):
    if not data or len(data) > 4096:
        raise ValueError("Expected a small, nonempty Rattle source file")
    return ("from RattleReference.Prelude use Text, [], ◌∷◌\n\n"
            "abbrev pub source : Text\nsource = [ " + ", ".join(map(str, data)) + " ]\n")


def project(root, work):
    """Mount the upstream reference front end and executable semantics."""
    rattle = root / "rattle"
    ref = rattle / "reference"
    config = json.loads((ref / "antt-project.json").read_bytes())
    mounts = {key: str((ref / path).resolve()) for key, path in config["mounts"].items()}
    mounts["RattleReference"] = str(ref)
    mounts["RattleMachineTests"] = str(rattle / "logic/semantics/machine/tests")
    config = {"name": "specprobe", "mounts": mounts, "native-extensions": ["nat", "char", "string"]}
    (work / "antt-project.json").write_text(json.dumps(config), encoding="utf-8")


def generate(src, exact, loose, fixtures):
    files = {"Bytes": source_bytes(exact), "Contracts": contracts.render(exact, loose),
             "Examples": examples.render(fixtures)}
    for name in MODULES:
        files[name] = (HERE / "native" / f"{name}.antt").read_text(encoding="utf-8")
    # Share the lowering and execution proofs with the discovery checker.
    # AnTT requires all imports to precede all declarations.
    for name, prefix in (("Source", "Lower"), ("Machine", "Execution")):
        shared = (HERE / "native" / f"{prefix}.antt").read_text(encoding="utf-8")
        imports, definitions = files[name].split("-- shared proof", 1)
        files[name] = imports + shared + definitions
    files["Lib"] = "".join(f"pub mod {name}\n" for name in files)
    src.mkdir()
    for name, text in files.items():
        (src / f"{name}.antt").write_text(text, encoding="utf-8")
    return {name: digest(text.encode("utf-8")) for name, text in files.items()}


def run(command, work, cache):
    return subprocess.run(command, cwd=work, env={**os.environ, "ANTT_CACHE_DIR": str(cache)},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace")


def require_success(proc):
    if proc.returncode:
        raise RuntimeError(f"Native process exited {proc.returncode}\n{proc.stdout[-6000:]}")
    return proc.stdout


def verdict(output, theorems=THEOREMS):
    if not output.rstrip().endswith("\npassed") or not all(
            f"kernel: {name}\n" in output for name in ("new", "proved")):
        raise RuntimeError("Missing two-kernel verdict")
    statements = dict(re.findall(
        r'-- content hash of the statement of "specprobe\.([^"]+)": ([0-9a-f]{64})', output))
    if set(statements) != set(theorems) or output.count("axioms: none") != len(theorems):
        raise RuntimeError("The kernel report lacks a requested axiom-free theorem")
    return statements


def swapped(source):
    before = b"if right < left { left } else { right }"
    if source.count(before) != 1:
        raise ValueError("Cannot locate the single comparison for the negative control")
    return source.replace(before, b"if right < left { right } else { left }")


def require_rejection(proc):
    # A compiler crash, missing file or syntax error must never count as a detection.
    if (proc.returncode != 1 or "NoProofFound: in `source_contract`" not in proc.stdout
            or "TypeMismatch: in `lowered`" not in proc.stdout):
        raise RuntimeError("Did not see both expected rejections\n" + proc.stdout[-3000:])


def check(root):
    antt, core = tools(root)
    exact = (HERE / "demo/exact.rt").read_bytes()
    loose = (HERE / "demo/loose.rt").read_bytes()
    examples_json = (HERE / "examples.json").read_bytes()
    with tempfile.TemporaryDirectory(prefix="specprobe-") as temp:
        work = Path(temp).resolve()
        cache = work / "cache"
        cache.mkdir()
        project(root, work)
        modules = generate(work / "src", exact, loose, json.loads(examples_json))
        print("Checking source, contracts and 65,536 machine executions...", flush=True)
        command = [antt, "check", *LIMITS, "src"]
        result = require_success(run(command, work, cache))
        print(result.strip().splitlines()[-1], flush=True)
        print("Rechecking the fresh proof objects in both AnTT kernels...", flush=True)
        show = [item for name in THEOREMS for item in ("--show", f"specprobe.{name}")]
        core_args = [core, "--kernel", "both", *LIMITS, "--allow-native-ext", "nat,char,string",
                     "--hashes", *show, cache]
        checked = verdict(require_success(run(core_args, work, cache)))
        print(f"PASS  {len(checked)} named theorems without axioms, including 40 example ranges.",
              flush=True)
        # Mutate only the ephemeral copy after the positive proof objects have been rechecked.
        mutant = swapped(exact)
        (work / "src/Bytes.antt").write_text(source_bytes(mutant), encoding="utf-8")
        require_rejection(run(command, work, cache))
        print("PASS  Swapped branches rejected by the source contract and MIR equality.")
        return {
            "rattle_revision_used_for_reference": REVISION,
            "input_sha256": {"demo/exact.rt": digest(exact), "demo/loose.rt": digest(loose),
                             "examples.json": digest(examples_json)},
            "generated_module_sha256": modules,
            "kernel_checks": ["new", "proved"],
            "extensions": ["nat", "char", "string"],
            "axioms": [],
            "scope": "Every u8 pair has a possible correct return under Rattle MIR semantics.",
            "all_executions_proved": False,
            "production_compiler_run": False,
            "example_scope": "All u8 results at one input pair per draft and reference.",
            "swapped_branches": {"sha256": digest(mutant), "source_contract": "NoProofFound",
                                 "lowered": "TypeMismatch"},
            "statement_hashes": checked,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--checkout", required=True, type=Path,
                        help="path to a trusted anthropics/rattle checkout")
    parser.add_argument("--report", type=Path, help="write a JSON record after every check passes")
    args = parser.parse_args(argv)
    try:
        report = check(args.checkout.expanduser().resolve())
        if args.report:
            args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                   encoding="utf-8")
    except (ValueError, OSError) as exc:
        print(f"UNAVAILABLE: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

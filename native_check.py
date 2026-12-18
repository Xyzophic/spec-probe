"""Check prerequisites or build the upstream Rattle example containing max.

Use a trusted checkout only. Bazel can run checkout code and download dependencies.
This command never verifies Spec Probe's own rules or examples.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys


TARGET = "//tests/programs/separate/a:a"
PACKAGE = Path("rattle/tests/programs/separate/a")
REQUIRED = (
    Path("rattle/MODULE.bazel"),
    Path("antt/Cargo.toml"),
    PACKAGE / "BUILD.bazel",
    PACKAGE / "src/lib.rt",
    PACKAGE / "specs/Lib.antt",
    PACKAGE / "proofs/Lib.antt",
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--checkout", type=Path, required=True,
                        help="root of a trusted anthropics/rattle checkout")
    parser.add_argument("--build", action="store_true",
                        help="run the upstream Bazel build after preflight")
    args = parser.parse_args(argv)
    root = args.checkout.expanduser().resolve()
    if not root.is_dir():
        print(f"UNAVAILABLE: no checkout directory at {root}", file=sys.stderr)
        return 2
    missing = [str(path) for path in REQUIRED if not (root / path).is_file()]
    if missing:
        print("UNAVAILABLE: missing checkout files: " + ", ".join(missing), file=sys.stderr)
        return 2
    bazel = shutil.which("bazel")
    if not bazel:
        print("UNAVAILABLE: install Bazelisk as bazel on PATH.", file=sys.stderr)
        return 2
    if not args.build:
        print("READY: checkout files and bazel found. No build ran.")
        return 0

    print(f"Building upstream target {TARGET} only. Spec Probe rules are outside its scope.",
          flush=True)
    try:
        proc = subprocess.run([str(Path(bazel).absolute()), "build", TARGET],
                              cwd=root / "rattle", check=False, shell=False)
    except OSError as exc:
        print(f"FAILED: could not start bazel: {exc}", file=sys.stderr)
        return 1
    if proc.returncode:
        print(f"FAILED: bazel exited with status {proc.returncode}.", file=sys.stderr)
        return 1
    print(f"BUILT: upstream Rattle target {TARGET}. No Spec Probe proofs checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

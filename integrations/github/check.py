"""Run only trusted Spec Probe commands. Treat files in the PR as data."""
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import re
import sys

# Run with python3 -I so local modules in the PR cannot shadow the trusted tool.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


class InputError(ValueError):
    """Only static diagnostic text can reach the job log."""


def input_file():
    raw = os.environ.get("SPEC_PROBE_PATH", "")
    if not re.fullmatch(r"[A-Za-z0-9_ ./-]{1,1024}", raw):
        raise InputError("Use a simple workspace-relative .rt or .json path.")
    relative = Path(raw)
    limits = {".rt": 4096, ".json": 32768}
    if (relative.is_absolute() or relative.suffix not in limits
            or any(part in {".git", ".."} for part in relative.parts)):
        raise InputError("Use a workspace-relative .rt or .json path without parent traversal.")
    path = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    for part in relative.parts:
        path /= part
        if path.is_symlink():
            raise InputError("Symbolic links are unsupported.")
    if not path.is_file() or path.stat().st_size > limits[relative.suffix]:
        raise InputError("Expected a regular .rt file up to 4 KiB or .json file up to 32 KiB.")
    return path


def flag(key):
    value = os.environ.get(key, "false").lower()
    if value not in ("true", "false"):
        raise InputError("Policy inputs must be true or false.")
    return value == "true"


def invoke(command, argv):
    # The CLI can echo arbitrary file contents, including runner commands.
    # Keep its raw output private and print only selected facts below.
    output = io.StringIO()
    try:
        with redirect_stdout(output), redirect_stderr(io.StringIO()):
            code = command([*argv, "--json"])
    except SystemExit:
        raise InputError("Invalid input. Check the file locally with Spec Probe.") from None
    return code, json.loads(output.getvalue())


def check(path, unique, stable):
    if path.suffix == ".rt":
        if stable:
            raise InputError("require-stable-contract needs a .json model with prior_ensures.")
        from discover import main
        code, report = invoke(main, [str(path), "--require-conformance"])
        if not report["declared"]:
            raise InputError("The function needs an explicit ensures clause.")
        print("Rattle byte model", report["status"], "across", report["input_pairs"], "pairs")
        for row in report["review"]:
            if row["kind"] != "confirm":
                print(row["kind"], "at", row["inputs"], "observed", row["observed"],
                      "allowed outputs", row["allowed_count"])
        if unique and report["counts"]["ambiguous"]:
            print("Multiple legal outputs violate require-unique.")
            return 1
        return code

    if find_spec("z3") is None:
        raise InputError("Install z3-solver==4.13.3.0 in the runner Python environment.")
    from symbolic import main
    args = [str(path)]
    if unique:
        args.append("--require-unique")
    if stable:
        args.append("--require-stable-contract")
    code, report = invoke(main, args)
    print("Bounded integer model", report["status"])
    for name, query in report["queries"].items():
        print(name, query["status"], query.get("witness", ""))
    return code


if __name__ == "__main__":
    try:
        result = check(input_file(), flag("SPEC_PROBE_UNIQUE"), flag("SPEC_PROBE_STABLE"))
    except InputError as error:
        print(f"::error::{error}")
        sys.exit(2)
    except (OSError, ValueError, ImportError, KeyError, RuntimeError):
        print("::error::Could not complete Spec Probe. Check the workspace and tool installation.")
        sys.exit(2)
    sys.exit(result)

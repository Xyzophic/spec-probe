"""Check the behavior allowed by a rule or a proposed change."""
import argparse
from importlib import import_module, metadata
from pathlib import Path
import sys

COMMANDS = {
    "scan": ("scan", "review raw tables or run trusted Rust functions"),
    "discover": ("discover", "infer a rule for a small Rattle function"),
    "compare": ("rattle_probe", "inspect a Rattle contract or compare two contracts"),
    "symbolic": ("symbolic", "check bounded integer models with optional Z3"),
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(
        prog="spec-probe", description=__doc__, allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Commands\n" + "\n".join(
            f"  {name:<12}{help_text}" for name, (_, help_text) in COMMANDS.items()
        ) + "\n\nRun spec-probe COMMAND --help for command options.",
    )
    release = metadata.version("spec-probe") if __package__ else "(source checkout)"
    parser.add_argument("--version", action="version", version=f"%(prog)s {release}")
    parser.add_argument("command", choices=COMMANDS)
    command = parser.parse_args(argv[:1]).command
    # The wheel keeps the standalone scripts and their sibling imports in one
    # private directory. Expose it only while this CLI command is running.
    previous = sys.argv[0]
    sys.argv[0] = f"{parser.prog} {command}"
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        return import_module(COMMANDS[command][0]).main(argv[1:])
    finally:
        sys.path.pop(0)
        sys.argv[0] = previous


if __name__ == "__main__":
    sys.exit(main())

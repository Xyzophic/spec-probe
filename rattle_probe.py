#!/usr/bin/env python3
"""Review a restricted, explicitly total Rattle u8 postcondition without executing the file."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import spec_probe

# Accept the example's external helper only with the exact upstream definition.
# See docs/rattle.md for the pinned source revision and scope.
LARGER_FILE_SHA256 = "89dff0d97fd2cbc09c2be47e1d37164e7a1b72ed84bab97a9c0c52234746f377"
NAME = r"[A-Za-z_][A-Za-z0-9_]*"
SIGNATURE = re.compile(
    rf"\s*\(\s*({NAME})\s*:\s*u8\s*,\s*({NAME})\s*:\s*u8\s*,?\s*\)"
    r"\s*->\s*u8\s+ensures\s*\{([^{}]+)\}\s*\{"
)


def strip_comments(text):
    """Blank comments without shifting source positions. Reject unsupported literals."""
    parts = []
    i = depth = 0
    while i < len(text):
        if not depth and text.startswith("//", i):
            end = text.find("\n", i)
            if end < 0:
                end = len(text)
            parts.append(" " * (end - i))
            i = end
        elif text.startswith("/*", i):
            depth += 1
            parts.append("  ")
            i += 2
        elif depth and text.startswith("*/", i):
            depth -= 1
            parts.append("  ")
            i += 2
        else:
            if not depth:
                if text[i] in ('"', "'", "`"):
                    raise ValueError("Quoted literals and lifetimes are outside the reader's subset.")
                parts.append(text[i])
            else:
                parts.append(" ")
            i += 1
    if depth:
        raise ValueError("Unterminated block comment.")
    return "".join(parts)


def declaration(text, name):
    """Locate a single top-level function without mistaking methods for free functions."""
    if not re.fullmatch(NAME, name):
        raise ValueError("Expected a plain function name.")
    starts = []
    stack = []
    closing = {"}": "{", ")": "(", "]": "["}
    for token in re.finditer(r"[{}()\[\]]|\bfn\s+" + re.escape(name) + r"\b", text):
        word = token.group()
        if word in closing:
            if not stack or stack.pop() != closing[word]:
                raise ValueError("Unbalanced source delimiters.")
        elif word in ("{", "(", "["):
            stack.append(word)
        elif not stack:
            starts.append(token)
    if stack:
        raise ValueError("Unbalanced source delimiters.")
    if len(starts) != 1:
        raise ValueError(f"Expected one top-level fn {name}, found {len(starts)}.")
    token = starts[0]
    before = text[:token.start()]
    attributes = before[max(before.rfind('}'), before.rfind(';')) + 1:]
    if not re.fullmatch(r"\s*(?:#\[\s*(?:total|inline)\s*\]\s*)+(?:pub\s+)?", attributes):
        raise ValueError("Unsupported attributes or missing #[total].")
    if not re.search(r"#\[\s*total\s*\]", attributes):
        raise ValueError("Explicit #[total] required.")
    match = SIGNATURE.match(text, token.end())
    if not match:
        raise ValueError("Expected (u8, u8) -> u8 and one ensures clause without preconditions.")
    return match.groups()


def read_contract(path, name):
    path = Path(path)
    if path.stat().st_size > 1_000_000:
        raise ValueError("The file exceeds the 1 MB prototype limit.")
    a, b, body = declaration(strip_comments(path.read_text(encoding="utf-8")), name)
    aliases = {a: "x", b: "y"}
    if a == b or any(n in {"_", "result", "specs", "u8"} for n in (a, b)):
        raise ValueError("The two parameters need distinct, unreserved names.")
    uses_helper = False

    def rename(match):
        nonlocal uses_helper
        key = match.group()
        if key == "result":
            return key
        if key == "specs.larger":
            uses_helper = True
            return key
        if key not in aliases:
            raise ValueError(f"Unsupported or undeclared name {key!r}.")
        return aliases[key]

    body = re.sub(r"[A-Za-z_][A-Za-z0-9_.]*", rename, body)
    if uses_helper:
        spec = path.parent.parent / "specs" / "Lib.antt"
        if path.parent.name != "src" or not spec.is_file():
            raise ValueError("specs.larger requires the pinned sibling specs/Lib.antt.")
        if hashlib.sha256(spec.read_bytes()).hexdigest() != LARGER_FILE_SHA256:
            raise ValueError("Unrecognized definition of specs.larger. Review stopped.")
    clause = "ensures { " + " ".join(body.split()) + " }"
    return clause, spec_probe.parse(clause)


def review(candidate, name, baseline=None, example=(3, 5)):
    if len(example) != 2 or any(type(v) is not int or v not in spec_probe.BYTE for v in example):
        raise ValueError("Both example arguments must be bytes (0 to 255).")
    clause, proposal = read_contract(candidate, name)
    old_clause, reference = read_contract(baseline, name) if baseline is not None else (None, proposal)
    data = spec_probe.review(proposal, reference, example)
    counts = data["counts"]
    if baseline is None:
        del counts["newly_allowed"], counts["newly_excluded"], data["example"]["reference"]
        equivalent = None
    else:
        equivalent = not (counts["newly_allowed"] or counts["newly_excluded"])
    return dict(function=name, proposed_clause=clause, baseline_clause=old_clause,
                equivalent=equivalent, native_proof_checked=False,
                scope="Allowed u8 results only. Function bodies are ignored.", **data)


def describe(report):
    print(report["scope"])
    print("Draft     ", report["proposed_clause"])
    if report["baseline_clause"] is not None:
        print("Reference ", report["baseline_clause"])
    counts = report["counts"]
    for key, label in (("single", "One possible answer"), ("multiple", "Several answers"),
                       ("impossible", "No answer"), ("newly_allowed", "An answer added"),
                       ("newly_excluded", "An answer lost")):
        if key in counts:
            print(f"{label:<23} {counts[key]:6,} input pairs")
    for key, witness in report["first_witnesses"].items():
        args = ", ".join(map(str, witness["inputs"]))
        call = f"{report['function']}({args})"
        values = witness["examples"]
        if key == "multiple":
            print(f"Should {call} permit both {values[0]} and {values[1]}?")
        elif key == "impossible":
            print(f"No value fits {call}. Which constraint should change?")
        else:
            change = "allows" if key == "newly_allowed" else "excludes"
            print(f"The draft now {change} {values[0]} for {call}. Is that intended?")
    sample = report["example"]
    for field in ("allowed", "reference"):
        if field in sample:
            options = sample[field]
            brief = str(options) if len(options) <= 5 else f"{len(options)} results including {options[0]} and {options[-1]}"
            print(f"Example {sample['inputs']} / {field}  {brief}")
    if report["equivalent"] is not None:
        print("Same permitted results on all input pairs." if report["equivalent"]
              else "The two rules differ.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("file", type=Path)
    parser.add_argument("--function", required=True, help="top-level function name")
    parser.add_argument("--baseline", type=Path, help="reference .rt file with the same function")
    parser.add_argument("--example", nargs=2, type=int, metavar=("X", "Y"), default=(3, 5))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--require-equivalent", action="store_true", help="exit 1 on a difference")
    args = parser.parse_args(argv)
    if args.require_equivalent and args.baseline is None:
        parser.error("--require-equivalent needs --baseline")
    try:
        report = review(args.file, args.function, args.baseline, args.example)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        describe(report)
    return int(args.require_equivalent and report["equivalent"] is False)


if __name__ == "__main__":
    sys.exit(main())

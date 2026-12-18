#!/usr/bin/env python3
"""Print a blind review packet or score eight decisions and their examples."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from discovery import rattle
from discovery.model import pairs
from review_study import prompt
from spec_probe import BYTE, parse

ROOT = Path(__file__).resolve().parent / "evaluation/blind"
STUDY = "spec-probe-blind-v1"
CASES = "7bac0a445ba8d1b5c14ab3ec7faafbc3630e47155579a83f1191afe1394ae502"
KEY = "9bccee31410ab8ae8f06f5c4fd00ca947e85d045d689714cf2697780b68f7f60"
ASSISTED_A = {1, 4, 6, 7}
GROUPS = ("plain", "assisted")
INSTRUCTIONS = """Review eight rules. Inputs x and y and result z are whole numbers from 0 through 255.
Keep a rule only if it allows exactly the choices in the brief for every input pair.
Some items include a generated question. It can illustrate a correct or incorrect case.
Return eight lines in order, each 'keep' or 'change x y z' using three numbers.
For a change, give a result z that exactly one of the rule and brief permits at (x, y).
Use 'change ?' if unsure of an example. Give no other text."""


def frozen(name, digest):
    data = (ROOT / name).read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Changed study file {name}")
    return data


def items(form):
    if form not in ("A", "B"):
        raise ValueError("Choose form A or B")
    for i, row in enumerate(json.loads(frozen("cases.json", CASES)), 1):
        assisted = (i in ASSISTED_A) == (form == "A")
        yield i, row, "assisted" if assisted else "plain"


def packet(form):
    questions = []
    for i, row, group in items(form):
        text = f"{i}. {row['brief']}\nRule — {row['rule']}"
        if group == "assisted":
            text += "\n" + prompt(row["source"].encode())
        questions.append(text)
    return questions


def response(text):
    parts = text.lower().split()
    if parts == ["keep"] or parts == ["change", "?"]:
        return parts[0], None
    if len(parts) == 4 and parts[0] == "change" and all(
            v.isdecimal() and len(v) <= 3 and int(v) in BYTE for v in parts[1:]):
        return "change", tuple(map(int, parts[1:]))
    raise ValueError("Use keep, change x y z with three numbers from 0 to 255, or change ?")


def score(form, lines):
    answers = [response(line) for line in lines]
    rows = list(items(form))
    if len(answers) != len(rows):
        raise ValueError("Expected eight responses in packet order")
    frozen("key.py", KEY)
    from evaluation.blind.key import intended

    result = {group: dict(total=0, correct=0, missed_changes=0, unnecessary_changes=0,
                          valid_examples=0) for group in GROUPS}
    for (_, row, group), (decision, example) in zip(rows, answers):
        item = row["id"]
        allowed = parse(rattle.read(row["source"].encode()).clause)

        def difference(x, y):
            return allowed(x, y) ^ intended(item, x, y)

        change = any(difference(x, y) for x, y in pairs())
        counts = result[group]
        counts["total"] += 1
        counts["correct"] += change == (decision == "change")
        counts["missed_changes"] += change and decision == "keep"
        counts["unnecessary_changes"] += not change and decision == "change"
        if example is not None:
            x, y, z = example
            counts["valid_examples"] += bool(difference(x, y) & (1 << z))
    return dict(study=STUDY, form=form, **result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("form", choices=["A", "B"], help="print this packet by default")
    parser.add_argument("--score", action="store_true", help="read one answer per line on stdin")
    args = parser.parse_args(argv)
    try:
        if args.score:
            print(json.dumps(score(args.form, sys.stdin), indent=2))
        else:
            print(INSTRUCTIONS, *packet(args.form), sep="\n\n")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

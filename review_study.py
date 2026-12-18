#!/usr/bin/env python3
"""Prepare answer-blind review packets, then score private decisions locally."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from discover import discover
from discovery import questions, rattle
from spec_probe import parse, values

ROOT = Path(__file__).resolve().parent / "evaluation/review"
# Fixed order and complementary assignments. Every item appears in both conditions.
ORDER = "bafcehdg"
ASSISTED_A = "bfhg"
INSTRUCTIONS = ("Does each written rule need to change to match its brief? "
                "Consider every result it allows, including deliberate choices. "
                "Inputs and outputs are whole numbers from 0 through 255. "
                "Answer 'keep' or 'change' per item. Explain the key case if you can.")


def prompt(source):
    """Generate one neutral question from the source, without access to prose or labels."""
    fn = rattle.read(source)
    candidate, report = discover(source)
    questions.enrich(fn, candidate, report, [])
    allowed = parse(fn.clause)
    row = report["review"][0]
    if row["kind"] == "confirm":
        example = (report["boundaries"] or row["samples"])[0]
    else:
        example = row
    x, y = example["inputs"]
    outputs = values(allowed(x, y))
    if not outputs:
        detail = "no output"
    elif len(outputs) == 1:
        detail = f"only {outputs[0]}"
    elif len(outputs) <= 4:
        detail = " or ".join(map(str, outputs))
    else:
        detail = f"{len(outputs)} answers including {outputs[0]} and {outputs[-1]}"
    return f"At ({x}, {y}) the rule allows {detail}. Is that the right set?"


def assisted(form, item):
    return (item in ASSISTED_A) == (form == "A")


def load(name, expected):
    data = (ROOT / name).read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Changed study file {name}")
    return json.loads(data)


def cases():
    records = load("cases.json", "6cc783feda46b606de1d75f3a9f6535443980cc523948774525b2347a14b0f63")
    return {row["id"]: row for row in records}


def questions_for(form, order=ORDER):
    data = cases()
    for i, label in enumerate(order, 1):
        case = data[label]
        text = f"{i}. {case['brief']}\nRule — {case['rule']}"
        if assisted(form, label):
            text += "\n" + prompt(case["source"].encode())
        yield text


def decisions(form, answers, order=ORDER):
    if form not in ("A", "B") or len(answers) != len(order) or any(
            s not in ("keep", "change") for s in answers):
        raise ValueError(f"Expected form A or B and {len(order)} decisions of keep or change")
    key = load("key.json", "e9878bbee966d86685dd16ec6745ac45c2fceae90348304391ad7ad3933832f6")
    for label, answer in zip(order, answers):
        yield dict(item=label, assisted=assisted(form, label), answer=answer,
                   correct=(answer == "change") == key[label]["change"],
                   reason=key[label]["reason"], witness=key[label]["witness"])


def summarize(rows):
    if not rows:
        raise ValueError("No decisions to score")
    summary = {}
    for flag, group in ((False, "plain"), (True, "assisted")):
        subset = [r for r in rows if r["assisted"] == flag]
        summary[group] = {
            "correct": sum(r["correct"] for r in subset),
            "total": len(subset),
            "missed_changes": sum(not r["correct"] and r["answer"] == "keep" for r in subset),
            "unnecessary_changes": sum(not r["correct"] and r["answer"] == "change" for r in subset),
        }
    return summary


def interactive(form):
    """Collect the whole packet before revealing feedback. Never write answers to disk."""
    print(INSTRUCTIONS)
    answers = []
    for item in questions_for(form):
        print("\n" + item)
        while True:
            answer = input("keep / change / quit > ").strip().lower()
            if answer == "quit":
                return None
            if answer in ("keep", "change"):
                answers.append(answer)
                break
    return answers


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("form", choices=["A", "B"])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--interactive", action="store_true",
                      help="review privately in the terminal, with feedback at the end")
    mode.add_argument("--score", nargs=8, choices=["keep", "change"],
                        help="after review, score eight decisions in their original order")
    args = parser.parse_args()
    if args.interactive:
        try:
            args.score = interactive(args.form)
        except (KeyboardInterrupt, EOFError):
            return
        if args.score is None:
            return
    if args.score:
        rows = list(decisions(args.form, args.score))
        if args.interactive:
            print()
            for group, scores in summarize(rows).items():
                print(f"{group.title()}   {scores['correct']} of {scores['total']} correct")
            for i, row in enumerate(rows, 1):
                status = "Correct" if row["correct"] else "Reconsider"
                x, y, z = row["witness"]
                print(f"\n{i}. {status}   Inputs ({x}, {y}), candidate result {z}")
                print(row["reason"])
        else:
            print(json.dumps(dict(scores=summarize(rows), items=rows), indent=2, ensure_ascii=False))
    else:
        print(INSTRUCTIONS, *questions_for(args.form), sep="\n\n")


if __name__ == "__main__":
    main()

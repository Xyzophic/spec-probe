# Spec Probe | Week one

Twenty small specification review exercises run through the original Python prototype. Every case contains a proposed rule, a reference policy, a question for a human reviewer, a concrete example and precomputed expectations. The reference policies and review questions were written in advance for these synthetic scenarios. A team could reasonably choose a different policy.

## Run locally

From the repository root, use Python 3.10 or later. The main benchmark and the original tests need only Python's standard library. No network, account, AI service or Rattle installation is needed.

```sh
python3 spec_probe.py --test
python3 run_suite.py
```

The runner writes to `rerun/` by default, keeping the supplied results intact. It exits with a failure if any case disagrees with the expected counts or selected output sets, if a baseline admits no output, or if a control fails. A passing test confirms that the proposed rule produced its expected discrepancy. It does not certify a proposed rule for use.

### Optional second check

To reproduce the independent evaluation, use an environment with NumPy installed. The supplied run used NumPy 2.3.5 on Python 3.12.16.

```sh
python3 run_suite.py --cross-check --out rerun-independent
```

The independent checker parses each rule separately, evaluates it on a Boolean grid of all 16,777,216 input/output triples and compares both output sets for every input with the original engine. It also checks the five counts, the first witnesses and the curated example. The two additional controls run through the original engine.

### Inspect case 19

The intended retry policy uses the first positive setting, defaulting to three when both values are zero. The draft always returns a unique answer, yet the two rules disagree at exactly one input pair.

```sh
python3 - <<'PY'
import json
from pathlib import Path
import spec_probe

cases = json.loads(Path('examples.json').read_text(encoding='utf-8'))
case = next(c for c in cases if c['id'] == '19')
print(case['question'])
for field in ('rule', 'baseline'):
    print(field, case[field])
    evaluate = spec_probe.parse(case[field])
    print('Outputs for (0, 0)', spec_probe.values(evaluate(0, 0)))
PY
```

## Files

- `spec_probe.py` is an unchanged copy of the original engine. Its header documents the narrow Rattle-style grammar.
- `examples.json` holds all 20 problems, the selected policy for each, test inputs, human review questions, expected counts and expected output ranges. Each range includes both endpoints. An empty list means no possible result.
- `run_suite.py` calls the engine's parse and review functions, checks expectations and computes the number of input pairs with any difference. It also runs two controls.
- `oracle.py` provides the optional NumPy cross-check.
- `results/summary.csv` contains one row per example, with the rules, selected input and outputs, human question, and measured counts.
- `results/results.json` contains full engine reports, exact output lists for the selected examples, first witnesses, controls, environment versions and input file hashes. Pair the two JSON files by case ID.
- [`docs/Week-One-Results.pdf`](Week-One-Results.pdf) is the readable review guide.

## How to read the results

Both inputs and the output range from 0 to 255 inclusive. Every case covers all 65,536 ordered input pairs. A flag is false at zero and true for all positive values. All pairs have equal weight, so coverage counts are not estimates of real-world frequency or risk.

1. `single`, `multiple` and `impossible` partition the input pairs by the number of results a proposed rule permits. They mean one, at least two and zero.
2. `newly_allowed` counts pairs admitting at least one extra result relative to the reference. `newly_excluded` counts pairs that have lost at least one reference result. The two can overlap. `different_pairs` counts the union once.
3. The summary label gives priority to impossibility, then multiplicity, then a unique result different from the reference. Cases 12 and 15 exhibit both impossibility and multiplicity on different inputs.
4. The human-selected example illustrates the issue. The engine also finds the first example in ascending input order for each category. An impossible input has no output witnesses, so the input pair itself is the evidence.
5. Case 16 uses 256 as a mathematical constant in a condition on a byte. A byte cannot equal that constant. This is a finite-model exercise, with no claim about native compiler behavior.

## Scope and controls

The first eight proposals allow extra choices without making any input impossible. The next eight have at least one impossible input. The last four produce a unique result everywhere, yet diverge from their reference. The controls are separate from the 20 exercises. One checks that equivalent formulations of maximum have no behavior difference. The other permits either input deliberately. Both versions of that rule have 65,280 multi-output pairs and zero differences.

Questions and policies were written for this suite. The parser operates on formal rules and cannot infer human intent from prose. A unique result can be wrong, and multiple results can be intentional. This experiment establishes agreement on an enumerated model only. It does not execute Rattle, check AnTT proofs, model side effects, or validate production software.

The underlying prototype was inspired by the [Rattle guide](https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md#contracts). These 20 cases are original teaching examples. They do not describe defects in Rattle.

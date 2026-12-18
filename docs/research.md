# Spec Probe 0.1.0 · Eight weeks of experiments

**When a program passes its checks, what behavior could still surprise a caller?** We studied three different gaps. Two implementations can satisfy the same rule and disagree. A code change can satisfy both versions of a rule yet exceed what was requested. A rule can change the set of future legal answers while the code stays exactly the same.

Spec Probe turns these gaps into concrete inputs and outputs. It can then enforce an example or a requested change. Its most useful results so far come from checking explicit decisions. Whether generated questions improve AI review remains open.

## A revealing example

A function converts a byte count to the number of 4 KiB pages required. The existing implementation rounds up. The proposal adds 4,095 with saturation at the largest unsigned 64-bit value, then divides by 4,096.

For 18,446,744,073,709,547,521 bytes, the existing function returns 4,503,599,627,370,496 pages. The proposal returns one fewer. Both answers obey a weak rule that permits rounding either way. An explicit promise to preserve the old result rejects the change.

In this constructed comparison, 512 seeded inputs missed the error. All 4,095 sizes above the last representable multiple of 4,096 expose it. The solver found a witness from the formulas. The Rust harness checked every size in that short interval. This is an example of a faulty rewrite we introduced for testing.

```sh
python3 -m pip install -r requirements-symbolic.txt
python3 symbolic.py evaluation/wide/cases/pages.json
```

The command deliberately exits 1. Look for `change_violation` alongside unsatisfiable `before_violation` and `after_violation` queries.

## Evidence by milestone

| Week | Experiment | What we observed |
| --- | --- | --- |
| 1 | [Compare draft and reference rules](benchmark.md) | All 20 exercises matched their keys across 1,310,720 case and input combinations. Four drafts gave unique answers everywhere yet disagreed with their references. |
| 2 | [Connect a Rattle function to machine semantics](../native/README.md) | Both AnTT kernels accepted the max proof and the recorded suite of 47 named claims, including 40 selected example ranges. Swapping the branches broke the check. |
| 3 | [Infer behavior from observations](discovery.md) | All 12 synthetic functions matched the expected output hashes and 48 counts. The alarm case satisfies its own contract everywhere and still disagrees with the brief on all 256 ties. |
| 4 | [Compare compiled Rust and portable byte tables](portable.md) | Nine functions reproduced the expected output hashes. Two averages satisfy the interval rule and disagree on 32,768 of 65,536 pairs. An explicit discount request exposes 244 unintended changes in a separate demo. |
| 5 | [Search models up to 64 bits](symbolic.md) | A new solver backend checks each version, their relation and optional changes in legal outputs. Sixteen pairs of byte rules were cross-checked against direct enumeration. |
| 6 | [Run wider Rust comparisons](../evaluation/wide/README.md) and [replay historical tests](../evaluation/history/README.md) | Five proposed changes passed and three failed as expected. All 10,042 compiled Rust output pairs agreed with the models. Five historical expectations were reproduced by small reconstructions. |
| 7 | [Score blind AI reviews](../evaluation/blind/README.md) and [test fresh cases](../evaluation/coverage/README.md) | Decisions were perfect with and without hints. On fresh cases, examples exposed four of six defective contracts. Extra tie probes added no hits. |
| 8 | [Package the local CLI](install.md) | Version 0.1.0 bundles four commands. The repository includes the test sets, answer keys, runner code and research record under MIT. |

## How much does a check establish?

**Full enumeration.** The byte tools compare every pair of two unsigned bytes. The same table format works for any language that can emit exactly 65,536 bytes in the required order. An observation records one result per input. Repeated calls, side effects and nondeterminism are outside that observation.

**Machine-checked claims.** For the native examples, a successful proof exhibits a possible execution of the pinned Rattle reference machine with the predicted result and no external events for each byte pair. The translation of clauses remains trusted. The evidence does not cover all possible executions or the production compiler. The 40 range theorems for the original exercises each cover every result at a single selected input. The release check reran the max and register proofs and verified that the other recorded discovery inputs still match.

**Solver results.** The optional Z3 path checks supplied mathematical models. Satisfiable witnesses must replay in a Python evaluator. We rely on Z3 for unsatisfiability. Both paths share the expression parser. Timeouts and empty domains cannot pass. The wide benchmark ran 48 queries, with 22 satisfiable and 26 unsatisfiable. The compiled comparisons covered 5,924 boundary rows, 4,096 seeded rows and 22 witness rows, including possible duplicates. No equivalence between arbitrary Rust source and a model is inferred.

**Historical tests.** We chose five public regression tests whose arithmetic fit the model language and reconstructed the relevant behavior after reading the fixes. For each, a broad rule accepted both answers and a refinement rejected the old answer while accepting the fix. All 60 query outcomes matched the expected pattern. This is a consistency check on selected examples. We did not run the upstream projects or predict their fixes in advance.

## Did examples improve review?

For the second blind exercise, two fresh sessions of the same AI model reviewed complementary forms of eight new synthetic items. The generator saw the Rattle source alone. An independent AI session translated the briefs into intended output sets. A correct change example had to identify a result allowed by exactly one of the intended and written rules. No people were recruited.

| Condition | Correct decisions | Valid counterexamples for defective rules |
| --- | ---: | ---: |
| Brief and rule | 8 / 8 | 4 / 4 |
| Brief, rule and generated question | 8 / 8 | 4 / 4 |

There was no measured lift. The small sample, shared model and perfect baseline leave little room to learn about effectiveness. We therefore measured a narrower property separately. If someone checked each proposed input perfectly, would that input expose a difference?

On those eight items the first question exposed two of four faulty rules. Adding equal-input examples after inspecting the misses brought this to four of four at a cost of 56 extra examples. That result was exploratory.

We froze the selector and obtained a [new set](../evaluation/coverage/cases.json) written in a separate session without access to the selector or earlier cases. The first question exposed four of six defects. The combined set also exposed four, using 84 case and input combinations in place of eight. Both misses required unequal arguments. Extra examples can cost attention without improving coverage. Tie probes remain opt-in.

A useful next experiment would keep the review budget fixed and compare ways of choosing unequal inputs, including reversed arguments and values on opposite sides of a threshold. It would need fresh cases and a baseline with room to improve.

## Reproduce

Run from the repository root. The standard-library checks below work without an account or model service. Tests involving unavailable optional dependencies are skipped.

```sh
python3 spec_probe.py --test
python3 -m unittest discover -s tests
python3 run_suite.py
python3 run_discovery.py
python3 run_portable.py
python3 run_wide.py --replay
python3 run_history.py
python3 run_coverage.py
```

With NumPy and [the optional solver](symbolic.md) installed, rerun the independent grid check and solve all 108 wide and historical queries.

```sh
python3 run_suite.py --cross-check
python3 run_wide.py
python3 run_history.py --solve
```

For compiled checks, follow the [Rust setup](portable.md), [wide harness instructions](../evaluation/wide/README.md) and [pinned AnTT build](../native/README.md). Only use trusted code and tools. These commands compile or run local code with your privileges.

```sh
python3 run_portable.py --live "$RATTLE"
python3 run_wide.py --live
python3 prove.py --checkout "$RATTLE"
python3 discover.py evaluation/portable/register.rt --native "$RATTLE"
python3 run_discovery.py --native "$RATTLE"
```

The final command rebuilds proofs for all 12 discovery cases. The ordinary offline run checks saved inputs and reports without rerunning AnTT.

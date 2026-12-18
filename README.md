# Spec Probe

**What can a program get away with while still obeying its specification?**

A rule for `max(3, 5)` might require the answer to be at least as large as both inputs. With an unsigned byte as the return type, even 255 qualifies. Spec Probe shows the extra choices and asks whether you want to allow them.

This independent experiment turns small [Rattle](https://github.com/anthropics/rattle) functions into questions for their authors. It infers a rule describing the current behavior, compares it with the written contract and asks about disagreements and boundaries. A reviewer supplies the intended answers. An optional native check links the prediction to Rattle’s reference machine.

## Try discovery

Run from the repository root with Python 3.10 or newer. The examples work offline with the standard library.

```sh
python3 discover.py evaluation/cases/case04.rt
python3 discover.py evaluation/cases/case07.rt
```

The [first example](evaluation/cases/case04.rt) uses a backup code one step too early. At `(254, 0)` the body returns 0 and the rule requires 254. The [second example](evaluation/cases/case07.rt) is subtler. The code and contract agree everywhere, yet the alarm stays silent when the level equals the limit. Should it sound?

If yes, record one example to challenge both the code and the contract. This command deliberately exits with status 1.

```sh
python3 discover.py evaluation/cases/case07.rt --expect 40 40 1
```

A real [Rattle test function](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/prover/linked/helps/src/lib.rt) illustrates a different choice. `at_most(1, 2)` returns 1. Its rule allows 0, 1 or 2. All three correspond to simple strategies that satisfy the rule for every byte pair. An author may want that flexibility.

[Discovery results and reproduction](docs/discovery.md) · [12 cases](evaluation/cases) · [Upstream result](results/upstream-discovery.json)

## Compare two contracts

```sh
python3 rattle_probe.py demo/loose.rt --function max --baseline demo/exact.rt --example 3 5
```

Both files contain the same implementation. The draft permits 251 possible results at (3, 5). The reference permits only 5. Across all 65,536 input pairs, the draft admits extra results on 65,025 pairs.

- Omit `--baseline` to look for conflicting requirements or multiple possible answers in one file.
- Add `--json` for exact output sets and the first examples of each kind of difference.
- Add `--require-equivalent` with a baseline to exit with code 1 if the two permitted result sets differ anywhere. Invalid or unsupported inputs exit with code 2.

Some rules intentionally leave more than one answer open. A rule with a unique answer can still disagree with human intent. The reviewer decides what the rule should mean.

## What the native check establishes for max

For `max(3, 5)`, the loose rule permits 255. The repaired rule requires the result to be one of the inputs as well as an upper bound. AnTT proves that this repair characterizes the mathematical maximum. It also proves that the loose contract admits an incorrect byte exactly when **both inputs are below 255**. That explains the 255 × 255 ambiguous pairs.

The [machine proof](native/Execution.antt) connects the original Rattle file to its intermediate representation (MIR). For each of the 65,536 byte pairs, it exhibits an execution that returns the exact maximum with no external events. Other executions remain outside this claim. The runner also checks that swapping the two return branches breaks the proof.

After [building AnTT](native/README.md) from the pinned Rattle checkout, run

```sh
python3 prove.py --checkout "$RATTLE"
```

[Proof scope and reproduction](native/README.md) · [Recorded results](results/native.json) · [Rattle reader](docs/rattle.md)

## Reproduce the benchmarks

```sh
python3 spec_probe.py --test
python3 -m unittest discover -s tests
python3 run_suite.py
python3 run_discovery.py
```

The 12 discovery cases check behavior inferred from code against independently prepared output hashes and counts. The separate 20 exercises include conflicting rules, missing constraints and changes to existing behavior. Each has a reference policy and a human review question written in advance. A separate NumPy implementation can cross-check the finite model with `python3 run_suite.py --cross-check`.

[Benchmark guide](docs/benchmark.md) · [Case report](docs/Week-One-Results.pdf) · [All 20 cases](examples.json) · [Results](results/summary.csv)

## Current limits

Both commands model two unsigned byte parameters and one unsigned byte result. `rattle_probe.py` compares clauses on explicitly total functions. `discover.py` reads one small function with optional `ensures` and up to two nested conditionals. It can propose a rule even when none is written. The finite model cannot establish termination, effects or human intent.

With [AnTT built](native/README.md), add `--native "$RATTLE"` to a discovery command. Both kernels check a possible reference machine execution returning the prediction for each input. This leaves other executions and the production compiler outside the claim. For the original 20 exercises the native check covers all allowed results at one selected input per draft and reference. The full counts come from the Python model.

## Contributing an example

A useful report contains a short rule, a specific pair of inputs, the results you would allow and the decision a reviewer should make. Synthetic cases are welcome. Please leave private code and data out of public reports.

We especially welcome real examples where more than one answer should stay valid. Those examples help distinguish a missing constraint from deliberate flexibility.

## License

[MIT](LICENSE).

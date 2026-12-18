# Spec Probe

**What can a program get away with while still obeying its specification?**

A rule for `max(3, 5)` might require the answer to be at least as large as both inputs. With an unsigned byte as the return type, even 255 qualifies. Spec Probe shows the extra choices and asks whether you want to allow them.

This is an independent experiment in specification review. The first reader supports a narrow subset of [Rattle](https://github.com/anthropics/rattle). A model written in Python computes the set of allowed results for every input. A separate native proof connects the [exact max demo](demo/exact.rt) to Rattle’s reference compiler and machine semantics.

## Try the example

Use Python 3.10 or newer from the repository root. The demo runs offline with the standard library.

```sh
python3 rattle_probe.py demo/loose.rt --function max --baseline demo/exact.rt --example 3 5
```

Both files contain the same implementation. The draft permits 251 possible results at (3, 5). The reference permits only 5. Across all 65,536 input pairs, the draft admits extra results on 65,025 pairs.

- Omit `--baseline` to look for conflicting requirements or multiple possible answers in one file.
- Add `--json` for exact output sets and the first examples of each kind of difference.
- Add `--require-equivalent` with a baseline to exit with code 1 if the two permitted result sets differ anywhere. Invalid or unsupported inputs exit with code 2.

Some rules intentionally leave more than one answer open. A rule with a unique answer can still disagree with human intent. The reviewer decides what the rule should mean.

## What the native proof establishes

For `max(3, 5)`, the loose rule permits 255. The repaired rule requires the result to be one of the inputs as well as an upper bound. AnTT proves that this repair characterizes the mathematical maximum. It also proves that the loose contract admits an incorrect byte exactly when **both inputs are below 255**. That explains the 255 × 255 ambiguous pairs.

The [machine proof](native/Machine.antt) connects the original Rattle file to its intermediate representation (MIR). For each of the 65,536 byte pairs, it exhibits an execution that returns the exact maximum with no external events. Other executions remain outside this claim. The runner also checks that swapping the two return branches breaks the proof.

After [building AnTT](native/README.md) from the pinned Rattle checkout, run

```sh
python3 prove.py --checkout "$RATTLE"
```

[Proof scope and reproduction](native/README.md) · [Recorded results](results/native.json) · [Rattle reader](docs/rattle.md)

## Reproduce the benchmark

```sh
python3 spec_probe.py --test
python3 -m unittest discover -s tests
python3 run_suite.py
```

The 20 exercises include conflicting rules, missing constraints and changes to existing behavior. Each has a reference policy and a human review question written in advance. A separate NumPy implementation can cross-check the finite model with `python3 run_suite.py --cross-check`.

[Benchmark guide](docs/benchmark.md) · [Case report](docs/Week-One-Results.pdf) · [All 20 cases](examples.json) · [Results](results/summary.csv)

## Current limits

Only explicitly total, top-level functions with two unsigned byte parameters, one unsigned byte result, and one supported postcondition are in scope. The model considers only the permitted output on each input pair. It cannot establish implementation correctness, termination, side effects, or whether the reference captures your intent.

The native check is specific to the maximum demo. For each benchmark exercise it also proves the complete set of allowed byte results for the draft and reference at the selected input pair. The full benchmark counts still come from the Python model. The native check uses Rattle’s reference front end and AnTT. It leaves the production compiler, linked executable and universal termination or safety guarantees outside its scope.

## Contributing an example

A useful report contains a short rule, a specific pair of inputs, the results you would allow and the decision a reviewer should make. Synthetic cases are welcome. Please leave private code and data out of public reports.

A useful next test is a real rule where the stakeholder intended more than one valid result. That helps distinguish a missing constraint from deliberate flexibility.

## License

[MIT](LICENSE).

# Spec Probe

**What can a program get away with while still obeying its specification?**

A rule for `max(3, 5)` might require the answer to be at least as large as both inputs. With an unsigned byte as the return type, even 255 qualifies. Spec Probe shows the extra choices and asks whether you want to allow them.

This is an independent experiment in specification review. The first reader supports a narrow subset of [Rattle](https://github.com/anthropics/rattle). A model written in Python computes the set of allowed results for every input. The reader never executes the function body or checks a native proof.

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

The [Rattle integration notes](docs/rattle.md) explain how to reproduce the comparison against Anthropic's source. The optional native build command checks an upstream library in a separate, trusted checkout. It gives no proof for the 20 exercises.

## Contributing an example

A useful report contains a short rule, a specific pair of inputs, the results you would allow and the decision a reviewer should make. Synthetic cases are welcome. Please leave private code and data out of public reports.

The next milestone is a small, independently reproducible AnTT proof for one project-owned example. A second language reader can then test how much of the analysis transfers.

## License

[MIT](LICENSE).

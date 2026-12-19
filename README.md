# Spec Probe

**Catch changes that pass the written rules but break the intended behavior.**

[**Try the playground**](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/) · [Install 0.1.0](docs/install.md) · [Eight-week report](docs/research.md) · [Release notes](CHANGELOG.md)

**[Three tests pass. Can you find the one failing pair out of 65,536?](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry)**

A service uses its local retry limit if positive, otherwise the global limit. The requirement says to use three retries when both limits are zero. Choose **Guess first** to predict the missing case, or **Check all 65,536 pairs** to see it. The checker runs in your browser without an account or installation.

Spec Probe finds concrete questions like this for reviewers. It works with small [Rattle](https://github.com/anthropics/rattle) functions, trusted standalone Rust functions and raw output tables from other languages. Its optional Z3 checker compares handwritten integer models up to 64 bits. Reviewers can turn a decision into a repeatable check.

**Spec Probe is fully open source under [MIT](LICENSE).** We develop the whole project in public, including the engine, adapters, integrations, tests and research results. All checks run locally without an account, paid tier or hosted service. The public playground also offers an [optional first-check count](playground/hosted/README.md) after a comparison. Your source code and review decisions can stay on your machine.

## Choose a way to try it

| Goal | Start here |
| --- | --- |
| Try five examples or edit two rules in the browser | [Playground guide](playground/README.md) · [Custom editor](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#custom) |
| Run a five-minute code review exercise | [Printable challenge with QR code](docs/retry-challenge.pdf) · [Facilitator notes](playground/README.md#use-it-in-a-code-review-or-class) |
| Ask a coding agent to review a change | [Codex and Claude Code](integrations/agents/README.md) |
| Call the checker as a local tool from an MCP client | [MCP server](integrations/mcp/README.md) |
| Check a pull request | [GitHub Action](integrations/github/README.md) |
| Share a small case that surprised you | [Submit a challenge](https://github.com/Xyzophic/spec-probe/issues/new?template=challenge.md) |

The integrations are available in this checkout. The 0.1.0 wheel contains the CLI. The browser version checks discrete rules over two bytes. The larger-domain solver runs separately on your machine.

## Try the CLI in a minute

From the repository root, use Python 3.10+ to try an example with no dependencies.

```sh
python3 cli.py discover evaluation/cases/case07.rt
```

The alarm sounds above a limit. Its code and rule agree on all 65,536 input pairs. At exactly the limit, should it sound? Add `--expect 40 40 1` to make that decision executable. The check now exits 1 because both the code and the rule disagree with it.

| What you have | Command | What it checks |
| --- | --- | --- |
| A small Rattle function | [discover](docs/discovery.md) | Infer behavior and ask about boundary cases |
| A draft and an earlier Rattle rule | [compare](docs/rattle.md) | Find added or removed legal results |
| Two Rust functions or byte tables | [scan](docs/portable.md) | Compare all byte pairs against a rule or requested change |
| Integer models of a change | [symbolic](docs/symbolic.md) | Search for violations, ambiguity and changes in guarantees with Z3 |

Use `python3 cli.py COMMAND` directly or [install](docs/install.md) the `spec-probe` command. The original standalone scripts below remain available.

## Check a larger domain

```sh
python3 -m pip install -r requirements-symbolic.txt
python3 cli.py symbolic demo/symbolic/guarantee.json --require-stable-contract
```

This example deliberately exits 1. The code still computes the smaller of a value and a cap. The new rule allows **any** value up to the cap. For a value and cap of 1 it now allows 0. An ordinary comparison of program outputs would see no change.

[Model format and exit codes](docs/symbolic.md) · [Eight comparisons with compiled Rust](evaluation/wide/README.md) · [Five historical regressions](evaluation/history/README.md)

## Check the scope of a change

In a [synthetic discount example](demo/discount.rs), a team wants to add five percentage points for orders with at least 20 seats and a term of at least 12 months. Everyone else should keep the same discount. The proposal also changes orders for 19 seats, even though no discount exceeds the 20-point ceiling.

Use Python 3.10+ and Rust to run this example from the repository root. The command compiles and runs the file with your privileges. Use trusted code and tools only.

```sh
python3 scan.py demo/discount.rs --rustc rustc --function before --against proposed \
  --rule 'ensures { result ≤ 20 }' --require-conformance \
  --require-change demo/discount-change.json
```

It exits 1 and shows the first of **244 unintended changes**. At 19 seats for 12 months, the discount goes from 5 to 10 instead of staying at 5. Replace `proposed` with `corrected` to see the check pass. The [change request](demo/discount-change.json) stays the same for both runs.

[How to specify a change](docs/portable.md#check-a-requested-change) · [Regression tests](tests/test_change.py)

## Compare two Rust implementations

This example compiles and runs the [bundled functions](evaluation/portable/rounding.rs). Use `--rustc` only with trusted files and tools. Both run with your privileges.

```sh
python3 scan.py evaluation/portable/rounding.rs --rustc rustc \
  --function lower --against upper \
  --rule 'ensures { ((x ≤ result) × (result ≤ y)) ⊎ ((y ≤ result) × (result ≤ x)) }'
```

Both implementations satisfy this rule on all 65,536 input pairs. They differ on the 32,768 pairs with an odd sum. Add `--expect 254 255 254` to require rounding down on that example. The comparison now exits 1 because the second implementation rounds up.

[Week 4 results and reproduction](docs/portable.md) · [Nine upstream examples](results/portable.json) · [Blind review pilot](docs/review.md)

## Try Rattle discovery

Run from the repository root with Python 3.10 or newer. The following examples work offline with the standard library.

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
python3 run_portable.py
python3 run_wide.py --replay
python3 run_history.py
python3 run_coverage.py
```

The portable replay checks saved expressions against output hashes. The 12 discovery cases check behavior inferred from code against independently prepared output hashes and counts. The separate 20 exercises include conflicting rules, missing constraints and changes to existing behavior. Each has a reference policy and a human review question written in advance. A separate NumPy implementation can cross-check the finite model with `python3 run_suite.py --cross-check`.

[Benchmark guide](docs/benchmark.md) · [Case report](docs/Week-One-Results.pdf) · [All 20 cases](examples.json) · [Results](results/summary.csv)

The [blind AI reviews](evaluation/blind/README.md) and [fresh coverage cases](evaluation/coverage/README.md) measure different things. Both AI sessions made every decision correctly, with and without hints. On the fresh set, the first generated example exposed four of six faulty rules. Two remained hidden even with extra tie checks.

## Current limits

The Rattle and portable input domain is two unsigned bytes, with one output byte. Rust Boolean results are encoded as 0 or 1. `scan.py` observes each input once and assumes deterministic, independent calls. `rattle_probe.py` compares clauses on explicitly total functions. `discover.py` reads one small function with optional `ensures` and up to two nested conditionals. It can propose a rule even when none is written. The finite model cannot establish termination, effects or human intent.

The separate symbolic checker handles one to six unsigned inputs of 8, 16, 32 or 64 bits. The solver reasons about supplied formulas. The connection to compiled code is sampled in the wide benchmarks. A pass cannot certify an arbitrary codebase or establish that the rule captures intent.

With [AnTT built](native/README.md), add `--native "$RATTLE"` to a `discover.py` command. Both kernels check a possible reference machine execution returning the prediction for each input. This leaves other executions and the production compiler outside the claim. For the original 20 exercises the native check covers all allowed results at one selected input per draft and reference. The full counts come from the Python model.

## Contributing an example

A useful report contains a short rule, a specific pair of inputs, the results you would allow and the decision a reviewer should make. Synthetic cases are welcome. Please leave private code and data out of public reports.

We especially welcome real examples where more than one answer should stay valid. Those examples help distinguish a missing constraint from deliberate flexibility.

## License

[MIT](LICENSE). The browser fonts include their own [Inter](playground/fonts/inter-OFL.txt), [DM Mono](playground/fonts/dm-mono-OFL.txt) and [Lora](playground/fonts/lora-OFL.txt) licenses.

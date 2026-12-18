# Reproducing the native checks

Run these commands from the Spec Probe root on x86-64 Linux. Use a trusted Rattle checkout and a C compiler with rustup. The first build fetches Rust and Cargo dependencies. The check runs locally.

```sh
RATTLE="$PWD/../rattle"
git clone https://github.com/anthropics/rattle.git "$RATTLE"
git -C "$RATTLE" checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
(
    cd "$RATTLE/antt"
    rustup toolchain install nightly-2026-08-15 --profile minimal
    export RUSTUP_TOOLCHAIN=nightly-2026-08-15
    export CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16
    export CARGO_PROFILE_RELEASE_OPT_LEVEL=2
    cargo build --locked --release -j 5 -p antt -p antt-core
)
python3 prove.py --checkout "$RATTLE"
```

The build settings reduce peak memory and leave the upstream overflow checks enabled. The runner checks selected source fingerprints to catch version mismatches. Use a clean checkout and binaries built from that checkout. The fingerprints cannot authenticate an arbitrary binary.

## Check an inferred rule

After building AnTT above, use the same checkout to check a [discovery case](../docs/discovery.md). The second command runs all 12 cases sequentially and can take tens of minutes.

```sh
python3 discover.py evaluation/cases/case07.rt --native "$RATTLE"
python3 run_discovery.py --native "$RATTLE"
```

[The generator](../discovery/prediction.py) expresses the fitted tree as `predict` and proves that the inferred postcondition characterizes that function. It proves conformance for compatible written clauses. When a clause conflicts with the behavior, the generator proves specific counterexamples instead. With no clause there is no conformance claim. The reader’s interpretation of the clause and the Python translation into AnTT remain trusted.

[The runner](prediction_check.py) uses `antt nf` to obtain a candidate MIR witness in a separate cache. [Lower.antt](Lower.antt) supplies the upstream reference compiler invocation. A fresh reduction proof requires the original bytes to compile to exactly that witness at item 2. [Execution.antt](Execution.antt) checks the predicted result against the machine, under the same existential interpretation as the max example below. Both kernels recheck the fresh proof objects. A second run deliberately changes each predicted byte to a different one, keeping source and MIR fixed. It must fail with a type mismatch in batch zero.

[Recorded case checks](../results/discovery-native.json) · [Upstream check](../results/upstream-discovery.json)

## What a pass means for the maximum demo

The [recorded run](../results/native.json) covers one Rattle function and 20 specification exercises. To compare your run, pass `--report rerun-native.json` to the command above and use `diff -u results/native.json rerun-native.json`. The JSON records the input fingerprints, generated module hashes and names and statement hashes reported by the kernels. It is a record of the run. Recheck the source to verify it.

### From a rule to a concrete behavior

1. [Contracts](contracts.py) takes the two `ensures` clauses from the demo files. It checks the small expression grammar and copies their propositions into AnTT. The Python reader and this translation are trusted for the connection between the text and the intended predicates.
2. [Max.antt](Max.antt) proves that 255 is allowed by the loose clause for (3, 5) and forbidden by the exact clause. The theorem `repair` establishes both directions of the equivalence between the exact clause and mathematical maximum. The theorem `gap` characterizes every input pair for which an incorrect byte is allowed.
3. [Extract.antt](Extract.antt) uses Rattle’s grammar to parse the exact file. The `source_contract` theorem in [Source.antt](Source.antt) checks the conditional under a small interpreter for comparisons and selections of the two arguments. Unknown forms fail closed. The parser receives every byte, including comments and the UTF-8 clause.
4. A separate theorem, `lowered`, uses [Lower.antt](Lower.antt) to apply the upstream [reference front end](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/reference) to the same bytes. It proves by reduction that compilation yields precisely [this MIR function](Mir.antt) at item 2. An empty core crate reserves the first ID. This function needs no library calls. A different but equivalent implementation may require a new MIR witness.
5. [Execution.antt](Execution.antt) invokes item 2 under the upstream x86-64 [machine model](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/logic/semantics/machine). It checks 64 groups of four left inputs and all 256 right inputs. `from_batches` proves coverage for arbitrary bytes. The upstream `by_running` theorem turns each computed result into a formal execution witness. The final theorem [`verified_example`](Machine.antt) ties the source, MIR, result, byte bound, exact clause and empty trace together.

**The machine claim is existential for each input.** Rattle’s `MayEnd` states that there is an initial state and a sequence of steps reaching the specified outcome. The witness uses a particular schedule and successful stack allocations. It cannot rule out other behaviors, resource failure or nontermination on other runs. This project has no production Rattle compiler verdict for the crate, executable or `#[total]` attribute.

### The 20 specification exercises

[examples.py](examples.py) emits two theorems per case from [examples.json](../examples.json). At the selected pair of inputs, each theorem proves an equivalence for every possible byte result. An empty expected set becomes false. Disjoint ranges stay distinct. For the one helper `specs.larger`, the benchmark uses mathematical maximum. A pass establishes the stated sets for these examples. It does not prove implementations for all 20 policies or validate the human choice of policy.

## How the maximum demo is checked

[prove.py](../prove.py) creates a new temporary project and empty cache for each run. It uses `antt check` on the whole source directory, then `antt-core --kernel both` on the resulting objects. Both kernels recheck the terms. They share dependencies and native extensions for natural numbers, characters and strings. No holes or additional axioms are enabled. See [AnTT’s trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/README.md#trusted-base).

Finally, the runner swaps the return branches in the temporary copy. For (2, 0), this version returns 0 and violates the left bound. The runner requires the source proof to fail with `NoProofFound` and the MIR equality to fail with `TypeMismatch`. A missing tool, syntax error or interrupted check cannot count as a successful negative control. The original file stays untouched.

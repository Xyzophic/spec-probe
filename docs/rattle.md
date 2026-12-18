# Rattle integration

## Choose a reader

Use [discovery](discovery.md) to infer a rule from one small function, question a boundary or replay an example. It accepts an optional postcondition and checks the body. Use the comparison command below to compare written clauses against each other, including the pinned maximum helper. That command skips bodies.

## What has been tested

Spec Probe read the top-level `max` declaration in the [upstream library](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/programs/separate/a/src/lib.rt) at revision `3237c1496bb7566637d2bacf51c67d8c984d4e56`. It checks the identity of the [helper file](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/programs/separate/a/specs/Lib.antt) before modeling the known helper as mathematical maximum. Any byte change to that file, including line endings, stops the comparison.

For the 65,536 byte input pairs, [the exact demo](../demo/exact.rt) agrees with this reference throughout. [The loose demo](../demo/loose.rt) allows extra outcomes for 65,025 pairs. The [recorded comparison](../results/rattle-comparison.json) includes the source fingerprints and the observed counts. These are finite checks of return values only. They do not evaluate AnTT definitions or prove the bodies of either example.

## Reproduce the source comparison

From Spec Probe's root, set the first line to a local checkout of the upstream repository at the revision above. Keep the upstream directory structure intact.

```sh
RATTLE=/path/to/anthropics/rattle
SOURCE="$RATTLE/rattle/tests/programs/separate/a/src/lib.rt"
python3 rattle_probe.py demo/exact.rt --function max --baseline "$SOURCE" --require-equivalent
python3 rattle_probe.py demo/loose.rt --function max --baseline "$SOURCE"
```

The comparison reader accepts a single top-level function of the chosen name with an explicit `#[total]`, optional `#[inline]`, optional `pub`, two named `u8` arguments, a `u8` result and one `ensures` clause. Argument names are mapped to x and y by position. See [the engine](../spec_probe.py) for the expression grammar. A file can include other functions. Nested block comments and line comments are stripped before scanning.

Use simple source files. The reader does not implement the full Rattle grammar, name resolution, macro expansion, build configuration or type checking. It rejects quoted strings and lifetimes anywhere in a file, preconditions on the chosen function, extra contracts and unknown helpers. Only the pinned `specs.larger x y` is modeled. The scanner is suitable for demonstrations with reviewed inputs. Use the upstream compiler to establish that a source file is valid.

## Native check of Spec Probe’s own max

The [native proof runner](../prove.py) checks the original bytes of [exact.rt](../demo/exact.rt) with the upstream reference front end. It verifies the postcondition and a successful execution for every input pair. See [native proof details](../native/README.md) for the exact claim, version and reproduction commands. The finite reader remains independent. Its JSON field `native_proof_checked` describes that invocation alone.

## Optional Bazel build of the upstream example

Rattle is a research preview. Read its [setup instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) and [trust model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) before use. A native build requires a trusted checkout, suitable x86-64 Linux hardware, Bazelisk installed as bazel, and a bootstrapped compiler. The setup can download dependencies and execute checkout code.

```sh
python3 native_check.py --checkout "$RATTLE"
python3 native_check.py --checkout "$RATTLE" --build
```

Preflight checks selected paths and Bazel availability only. It does not certify readiness or pin the entire checkout. The second command explicitly invokes the upstream library build, equivalent to running `bazel build //tests/programs/separate/a:a` from the checkout's `rattle/` subdirectory. The command reports unavailable prerequisites with exit code 2 and build failures with code 1.

The Bazel wrapper has offline tests with a simulated build process. The recorded native proof uses `prove.py` and a separate AnTT project. The upstream Bazel target has no role in that verdict.

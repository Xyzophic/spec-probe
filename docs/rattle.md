# Rattle integration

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

The reader accepts a single top-level function of the chosen name with an explicit `#[total]`, optional `#[inline]`, optional `pub`, two named `u8` arguments, a `u8` result and one `ensures` clause. Argument names are mapped to x and y by position. See [the engine](../spec_probe.py) for the expression grammar. A file can include other functions. Nested block comments and line comments are stripped before scanning.

Use simple source files. The reader does not implement the full Rattle grammar, name resolution, macro expansion, build configuration or type checking. It rejects quoted strings and lifetimes anywhere in a file, preconditions on the chosen function, extra contracts and unknown helpers. Only the pinned `specs.larger x y` is modeled. The scanner is suitable for demonstrations with reviewed inputs. Use the upstream compiler to establish that a source file is valid.

## Optional native preflight and build

Rattle is a research preview. Read its [setup instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) and [trust model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) before use. A native build requires a trusted checkout, suitable x86-64 Linux hardware, Bazelisk installed as bazel, and a bootstrapped compiler. The setup can download dependencies and execute checkout code.

```sh
python3 native_check.py --checkout "$RATTLE"
python3 native_check.py --checkout "$RATTLE" --build
```

Preflight checks selected paths and Bazel availability only. It does not certify readiness or pin the entire checkout. The second command explicitly invokes the upstream library build, equivalent to running `bazel build //tests/programs/separate/a:a` from the checkout's `rattle/` subdirectory. The command reports unavailable prerequisites with exit code 2 and build failures with code 1.

The native runner was tested with temporary files and a simulated build process. No native compiler or AnTT proof ran during the recorded finite comparison. Even a successful upstream build would cover the upstream target, not the independent examples here.

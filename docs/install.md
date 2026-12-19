# Install Spec Probe 0.1.0

The [repository](https://github.com/Xyzophic/spec-probe) includes the demos, benchmarks, tests and research results. The wheel installs the four review commands and the proof templates used by `discover --native`. Use a checkout to run the examples below. The standalone scripts work directly with Python 3.10 or newer.

Want to see a counterexample first? [Try the retry challenge](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry) in your browser. No setup required.

## Install the prebuilt wheel

The [0.1.0 release branch](https://github.com/Xyzophic/spec-probe/tree/releases/v0.1.0/dist) contains the wheel and its SHA-256 checksum. With a Python virtual environment active, run

```sh
python -m pip install "https://raw.githubusercontent.com/Xyzophic/spec-probe/refs/heads/releases/v0.1.0/dist/spec_probe-0.1.0-py3-none-any.whl#sha256=50950a11341234a644cd167d5f46daf828bb4b2e3f9bf0d1a3dbdb94fc45da74"
spec-probe --version
```

For the optional solver, also install `z3-solver==4.13.3.0`. The [source snapshot](https://github.com/Xyzophic/spec-probe/archive/refs/heads/releases/v0.1.0.zip) includes both the example inputs and the wheel. This version is distributed through the project repository.

## Install from a checkout

Run these commands in the repository root on macOS or Linux. On Windows, activate with `.venv\Scripts\Activate.ps1` in PowerShell.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ".[symbolic]"
spec-probe --version
spec-probe discover evaluation/cases/case04.rt
spec-probe symbolic demo/symbolic/rounding.json
```

The first example reports a disagreement at input (254, 0). The second shows where two ways of rounding an average give different answers. Both answers are legal under the proposed rule.

Install with `python -m pip install .` to omit the optional Z3 solver. Installation can download build tooling and the requested extra. All checks run locally.

| Command | Standalone equivalent | Input |
| --- | --- | --- |
| `spec-probe scan` | `python3 scan.py` | A raw byte table or trusted Rust functions |
| `spec-probe discover` | `python3 discover.py` | One small Rattle function |
| `spec-probe compare` | `python3 rattle_probe.py` | One or two Rattle contracts |
| `spec-probe symbolic` | `python3 symbolic.py` | A bounded integer model, with Z3 installed |

Use `spec-probe COMMAND --help` to see a command's options. The examples and command flags in the [main guide](../README.md) also work with the installed commands. For instance, from the repository root run

```sh
spec-probe compare demo/loose.rt --function max --baseline demo/exact.rt --example 3 5
```

`scan --rustc` compiles and runs code with your privileges. Use trusted files and tools only. Native checks require a separate [Rattle checkout and AnTT build](../native/README.md). The wheel contains no Rust compiler or AnTT binary.

## Build and install offline

With pip and setuptools 77 or newer already available, build a wheel from a clean source directory and install the base commands offline.

```sh
python -m pip wheel --no-index --no-build-isolation --no-deps . --wheel-dir dist
python -m pip install --no-index --no-deps dist/spec_probe-0.1.0-py3-none-any.whl
spec-probe --version
```

To include symbolic checks offline, provide a compatible wheel for `z3-solver==4.13.3.0` in `dist/` as well, then run `python -m pip install --no-index --find-links dist "spec-probe[symbolic]==0.1.0"`.

## Reproduce the wheel

The 0.1.0 Linux build used Python 3.12.16, pip 26.3, setuptools 84.2.1 and wheel 0.48.0. We built it twice in separate clean source directories with a fixed timestamp. Both produced the SHA-256 above. Different build tools may emit different metadata.

```sh
export SOURCE_DATE_EPOCH=1797552000
python -m pip wheel --no-index --no-build-isolation --no-deps . --wheel-dir rebuilt
python -m pip hash rebuilt/spec_probe-0.1.0-py3-none-any.whl
```

# Spec Probe release notes

## 0.1.0 · December 18, 2026

First packaged research release. [Install locally](docs/install.md) or run the Python scripts from a checkout.

- Discover candidate rules for small Rattle functions. Check example decisions and optionally inspect ties near constants.
- Compare permitted outputs between two Rattle contracts. Replay selected native proofs with a separate AnTT installation.
- Review Rust functions and byte tables from other languages. Enforce conformance and the exact scope of a requested change.
- Check 8-, 16-, 32- and 64-bit models with optional Z3. Inspect witnesses, export SMT-LIB queries and reject changes to a guarantee.
- Reproduce the [eight-week experiments](docs/research.md), including blind AI reviews, historical test reconstructions and compiled Rust comparisons.

The package is an MIT-licensed research preview. A passing check covers its specified domain and assumptions. Review the [evidence and limitations](docs/research.md#how-much-does-a-check-establish) before relying on a result.

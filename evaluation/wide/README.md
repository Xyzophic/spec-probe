# Checking 32-bit and 64-bit changes against Rust

Rounding a byte count up to 4 KiB pages usually works by adding 4,095 and dividing by 4,096. What happens if the addition saturates? For `size = 2**64 - 4095`, the [Rust shortcut](src/main.rs) returns 4,503,599,627,370,495 pages. The existing library call returns one more. Both satisfy a review rule that allows rounding either way. The proposed rewrite also promises to preserve every output, which it fails to do.

The [page model](cases/pages.json) gives the reason. The last representable multiple of 4,096 is `2**64 - 4096`. Every larger size needs a final partial page. Saturation keeps the numerator below `2**64`, so the shortcut loses that page. All 512 seeded inputs missed the error. A targeted check found it on all 4,095 affected sizes.

## What changed

These are eight review scenarios we built around real library calls. We wrote the candidate combinations, models, contracts and [expected outcomes](key.json) for the benchmark. The scenarios do not describe upstream bugs or historical patches.

| Model | Rust comparison | Expected decision | Fixed inputs with different outputs |
| --- | --- | --- | ---: |
| [mean](cases/mean.json) | `num_integer::average_floor` and `average_ceil` on `u32` | Approve a one-unit increase on odd sums only | 289 / 561 |
| [midpoint](cases/midpoint.json) | `num_integer::average_floor` and `u64::midpoint` | Preserve the floor even if the sum exceeds 64 bits | 0 / 561 |
| [elapsed](cases/elapsed.json) | `Duration::as_millis` and recombination of seconds and subsecond milliseconds | Preserve whole milliseconds from a `u64` nanosecond count | 0 / 525 |
| [pages](cases/pages.json) | `num_integer::div_ceil` and saturating addition before division | Reject loss of the final page | 4,095 / 4,617 |
| [deadline](cases/deadline.json) | Clamp a delay before saturating addition or wrap first and clamp the timestamp | Reject a timestamp earlier than the current time | 406 / 855 |
| [range](cases/range.json) | Clip an ordered half-open interval at a cap and compare saturating subtraction with `abs_diff` | Reject positive lengths for intervals beyond the cap | 219 / 708 |
| [allocation](cases/allocation.json) | Add a header and align to 64 bytes using checked narrow arithmetic or a wider intermediate | Keep the same `u32::MAX` overflow sentinel | 0 / 681 |
| [quota](cases/quota.json) | Subtract the free allowance, compare `num_integer::div_rem` with `u32::div_ceil` and cap billed blocks | Approve charging for a partial KiB only below the cap | 487 / 1,512 |

The last column counts unequal Rust outputs, including approved changes and contract violations. These deliberately selected samples cannot estimate production frequency. The solver's `difference` query has a narrower meaning. It asks whether the two models can disagree while both outputs satisfy their rules. For example, every changed deadline violates the rule, so `difference` is unsatisfiable there.

## Reproduce the checks

Run the following commands from the repository root with Python 3.10 or newer.

```sh
python3 run_wide.py --replay
```

The standard-library replay verifies fingerprints, regenerates all fixed input and output hashes from the models, checks saved outcomes against the key and evaluates every saved witness concretely. Unsatisfiable results in this mode are recorded claims. For a fresh solve of all 48 queries, use an environment with Z3 installed.

```sh
python3 -m pip install z3-solver==4.13.3.0
python3 run_wide.py
```

To repeat the Rust comparison, use a trusted Rust toolchain and dependency cache. The initial fetch may use the network. Skip the fetch if all locked crates are cached.

```sh
cargo fetch --locked --manifest-path evaluation/wide/Cargo.toml
python3 run_wide.py --live
```

Live mode stages only the fingerprinted [manifest](Cargo.toml), [lockfile](Cargo.lock) and [Rust harness](src/main.rs) in a temporary directory. Cargo runs with `--locked --offline` and your privileges. The runner accepts no external source file. It checks both Rust results for every fixed input and every fresh satisfiable witness, including domain and ambiguity witnesses. For ambiguity the additional pair of legal options belongs to the contract and need not match the two implementations.

Append `--json` to any command for individual queries, witnesses and sample counts. A successful benchmark run includes three expected model failures. A missing query, an unknown result, an unexpected grade, a witness that fails concrete replay or any Rust disagreement fails the benchmark.

## What the evidence covers

The [recorded run](observations.json) used Z3 4.13.3 and Rust nightly 2026-08-15 on x86-64 Linux. The locked crate was [num-integer 0.1.47](https://github.com/rust-num/num-integer/blob/765fd9b3eb9397471d41b9f613e530f6d9d6383f/src/average.rs) with [integer division helpers](https://github.com/rust-num/num-integer/blob/765fd9b3eb9397471d41b9f613e530f6d9d6383f/src/lib.rs). The standard library supplied [unsigned integer methods](https://github.com/rust-lang/rust/blob/d453bdd8f092d099bc336f0bda4163f809ad18e0/library/core/src/num/uint_macros.rs) and [Duration](https://github.com/rust-lang/rust/blob/d453bdd8f092d099bc336f0bda4163f809ad18e0/library/core/src/time.rs).

The [runner](../../run_wide.py) sent 5,924 boundary rows, 4,096 seeded rows and 22 witness rows to the compiled harness. All 10,042 output pairs agreed with the concrete models. Witness rows may repeat inputs. The 22 satisfiable queries include eight domain checks. The other 26 queries returned unsatisfiable.

For each model the fixed corpus starts with the Cartesian product of sorted boundary values. The seeded sample uses consecutive SHA-256 digests of `spec-probe-wide-v1/NAME/COUNTER`, starting at zero. Each input consumes one little-endian 64-bit word masked to its declared width. The range case drops rows with reversed endpoints. Each case retains 512 seeded rows. Input hashes cover ASCII lines with the name followed by the arguments in model order. Output hashes cover the corresponding decimal result pairs. Fields use single spaces and rows end with LF. Witnesses stay outside those hashes so different valid solver choices can pass.

The solver establishes properties of the handwritten integer models. The compiled checks test that translation on the listed inputs. Behavior on other Rust inputs, effects and caller intent remain outside the evidence.

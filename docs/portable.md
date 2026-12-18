# Week 4 · Comparing implementations across languages

**Which way should an average round?** We passed the same proposed rule to two functions in Rust’s [num-integer 0.1.47](https://github.com/rust-num/num-integer/blob/765fd9b3eb9397471d41b9f613e530f6d9d6383f/src/average.rs). Both keep the answer between the two inputs, inclusive. They disagree on 32,768 of 65,536 input pairs, exactly when the sum is odd. For inputs 254 and 255, the functions give 254 and 255 respectively.

A caller who needs rounding down could require the first answer. A caller who only needs a point in the interval might keep both. The interval rule is our review example. The upstream library explicitly offers both operations.

[Recorded results](../results/portable.json) · [Source fingerprints](../evaluation/portable/upstream.json) · [Blind review pilot](review.md)

## Try a comparison

Run from the repository root with Python 3.10+ and Rust on your path. This example uses two [standalone implementations](../evaluation/portable/rounding.rs) written for the demo. The full evaluation below calls the actual crate.

```sh
python3 scan.py evaluation/portable/rounding.rs --rustc rustc \
  --function lower --against upper \
  --rule 'ensures { ((x ≤ result) × (result ≤ y)) ⊎ ((y ≤ result) × (result ≤ x)) }'
```

- Add `--expect 254 255 254` to require that answer from every implementation. The comparison will exit 1 when the second function returns 255. Repeat the flag for more examples. A single example constrains only that pair.
- Add `--require-conformance` with a rule to exit 1 if either function violates it anywhere. The flag permits multiple legal answers.
- Use `--json` to inspect the fitted expressions, example outcomes and differences. `both_conform` checks all pairs, while a witness describes one pair where both answers are legal. Omitting the rule leaves every byte allowed.
- Invalid arguments or unavailable files exit 2. Compilation failures, panics and timeouts exit 1.

**Run only trusted code.** The [Rust adapter](../discovery/rust.py) compiles and runs the supplied file with your privileges. It uses a temporary project, Rust 2021, overflow checks and a 30-second timeout per command. These measures provide no sandbox. Supply a standalone, deterministic, side-effect-free function from two `u8` parameters to `u8` or `bool`. Boolean results become 0 and 1. The review model uses the full byte codomain, so provide `ensures { result ≤ 1 }` if you want to restrict it to Boolean results.

### Use another language

Write exactly 65,536 raw bytes in order. The byte at offset `256 * x + y` is the output for `(x, y)`. Omit headers and separators. The following commands generate one example using Python and review it without running any submitted source.

```sh
python3 - <<'PYTHON'
from pathlib import Path
Path("distance.bin").write_bytes(bytes(abs(x-y) for x in range(256) for y in range(256)))
PYTHON
python3 scan.py --table distance.bin --rule 'ensures { (result ≤ x) ⊎ (result ≤ y) }'
```

Add `--against other.bin` to compare another table in the same order. The scanner can check byte count. It relies on the producer to preserve input order, purity and the meaning of each byte.

## Check a requested change

A rule like `ensures { result ≤ 20 }` constrains each version separately. To specify exactly what should change from one version to the next, pass `--require-change FILE` with `--against`. The first function or table is the baseline. The second is the candidate.

The [discount request](../demo/discount-change.json) contains two inclusive input ranges and one signed difference.

```json
{
  "x": [20, 255],
  "y": [12, 255],
  "delta": 5
}
```

Inside both ranges the second result must equal the first plus five. Everywhere else the result must stay the same. Each endpoint must be an integer from 0 through 255. The difference must be a nonzero integer from −255 through 255. If the requested result would fall outside the byte range, the check reports it as impossible. Arithmetic never wraps or clamps.

Run the [Rust demo](../README.md#check-the-scope-of-a-change) or supply [two recorded tables](#use-another-language) with `python3 scan.py --table old.bin --against new.bin --require-change demo/discount-change.json`. With `--json`, the `change` object includes counts and a first example of each failure. An unexpected change, missing change, wrong amount or impossible output causes exit 1. Invalid requests exit 2. Separate output rules and reviewer examples still apply to both versions.

| Candidate in the synthetic demo | Required increases applied | Other pairs preserved | Failure | Exit |
| --- | ---: | ---: | --- | ---: |
| `proposed` | 57,584 | 7,708 | 244 unintended increases | 1 |
| `corrected` | 57,584 | 7,952 | None | 0 |
| `before` | 0 | 7,952 | 57,584 missing increases | 1 |

The [checker](../discovery/change.py) compares observed outputs on all 65,536 input pairs, even when discovery cannot fit a compact formula. These counts describe input combinations in a synthetic example. They say nothing about the number of customers affected. The reviewer still has to decide whether the request is right and whether the baseline is trustworthy.

## What we ran

We collected 589,824 observations across nine functions. The [runner](../run_portable.py) uses three functions from a locked Rust dependency, one isolated Rust function from AnTT and five Rust-compatible bodies from Rattle files. The last five were compiled as Rust with required constants extracted and Rattle contract lines omitted where present. The [manifest](../evaluation/portable/upstream.json) lists exact lines and hashes of whole files, assembled fragments and output tables.

| Function | Origin | Recovered behavior |
| --- | --- | --- |
| `average_floor` | num-integer | Round the arithmetic mean down |
| `average_ceil` | num-integer | Round the arithmetic mean up |
| `gcd` | num-integer | Greatest common divisor |
| [own_flags](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/kernels/proved/store/src/lib.rs#L173-L179) | AnTT store | Keep the low three bits and set bit 4 when the tag is 3 |
| [left_by](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/codegen/optimizing/passes/src/counts.rt#L317-L323) | Optimizer | Keep the test count when larger, otherwise subtract two with a floor of zero |
| [target](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/codegen/quick/src/emit.rt#L503-L513) | Register selection | Keep a home below 255, otherwise use 31 for class 16 and 0 for other classes |
| [division_width](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/third_party/fastdivide/compiler/backend/codegen/quick/src/fold/arithmetic.rt#L373-L382) | Fast division | Return 4 for even modes with width at most 4, otherwise 8 |
| [is_escape](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/syntax/src/antt_text.rt#L243-L247) | Lexer | Lookup containing 7 accepted pairs |
| [is_header](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/zlib/format/src/zlib.rt#L27-L31) | Zlib example | Lookup containing 32 accepted pairs |

The [learner](../discovery/portable.py) receives the observed table alone. It tests a small menu of arithmetic operations and fits shallow trees using comparisons, bit tests and masks. The vocabulary includes means and GCD. These cases informed its design, so seven formulas on nine examples is a development result. It cannot estimate success on unseen programs. The other two results enumerate accepted pairs without recovering the algorithms behind them.

Every fitted expression must reproduce every table entry. A sparse Boolean lookup can have at most 64 positive pairs. When no compact rule fits, `scan.py` reports observations only and still checks the supplied contract. Both the Rattle and table paths use the same [tree search](../discovery/model.py) and [contract comparison](../discovery/review.py). Review clauses in this evaluation are our hypotheses. They do not replace the contracts published by upstream projects.

## Reproduce and check the evidence

```sh
python3 run_portable.py
```

This offline replay regenerates tables from saved expressions, compares them with the captured hashes and repeats inference and review. It checks consistency of the records. To obtain fresh outputs, use a trusted checkout and trusted Rust toolchain. The recorded run used Rust nightly 2026-08-15 on x86-64 Linux. The initial Cargo fetch may access the network.

```sh
RATTLE="$PWD/../rattle"
git clone https://github.com/anthropics/rattle.git "$RATTLE"
git -C "$RATTLE" checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
cargo fetch --locked --manifest-path evaluation/portable/num/Cargo.toml
python3 run_portable.py --live "$RATTLE"
```

Live mode verifies source fingerprints before compiling the isolated fragments. The [crate harness](../evaluation/portable/num/src/main.rs) runs through Cargo with the lockfile in offline mode. Both modes compare the register table with a [standalone Rattle model](../evaluation/portable/register.rt) and check the inputs of its [recorded native proof](../results/register-native.json).

After [building AnTT](../native/README.md), run the native proof again with

```sh
python3 discover.py evaluation/portable/register.rt --native "$RATTLE" --json
```

Both AnTT kernels checked one possible reference execution of that model for each input pair, and the deliberately wrong prediction failed. The Rust fragment and model agree on all observed outputs. Neither the compiled Rust binary nor the original compiler module has a formal equivalence proof here. All other Rust results are observations from one ordered pass through each input space.

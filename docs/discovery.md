# Week 3 · Finding questions in small Rattle functions

**Can the code and its contract agree everywhere and still miss a requirement?** In the [alarm example](../evaluation/cases/case07.rt), yes. The alarm sounds above the limit. A separate brief says it should sound as soon as the level reaches the limit. All 256 ties are wrong by that criterion, even though the code satisfies the written contract on all 65,536 input pairs.

## Try a review

```sh
python3 discover.py evaluation/cases/case07.rt
```

> At the boundary, alarm(1, 1) returns 0. Should it return 1 instead? The current rule excludes 1.

The tool generates this question by changing which branch wins a tie. The reviewer supplies the answer. To check the decision against both the implementation and the contract, use an example.

```sh
python3 discover.py evaluation/cases/case07.rt --expect 40 40 1
```

This exits with status 1. The body returns 0 and the contract excludes 1. An `exact` result describes agreement between the body and the contract. It can coexist with a failed reviewer example.

For the opposite situation, try [window_pick](../evaluation/cases/case06.rt). Its implementation always returns the first endpoint. The brief deliberately allows any value in the interval. Replacing the contract with the inferred behavior would remove valid implementations. Spec Probe leaves the source untouched.

## A case from Rattle

The [upstream at_most test](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/prover/linked/helps/src/lib.rt) returns the smaller input. Its postcondition only requires the result to be no greater than the limit. For every positive limit, the contract leaves a choice. That happens on 65,280 of 65,536 input pairs.

| Strategy satisfying the written rule on every input | Result for `at_most(1, 2)` |
| --- | ---: |
| Always return zero | 0 |
| Return the smaller input, as the body does | 1 |
| Always return the limit | 2 |

Should callers be able to rely on a value below the limit passing through unchanged? The weaker guarantee might be intentional. This upstream example is a linking test. We have no independent statement of its author's intent.

With a [pinned checkout and built AnTT](../native/README.md), reproduce the [upstream result](../results/upstream-discovery.json) from the repository root.

```sh
SOURCE="$RATTLE/rattle/tests/prover/linked/helps/src/lib.rt"
python3 discover.py "$SOURCE" --native "$RATTLE" --json
```

## How discovery works

1. The [Rattle reader](../discovery/rattle.py) interprets a restricted expression for every pair of bytes. It produces a 65,536-byte table, ordered by first argument then second.
2. The [learner](../discovery/model.py) receives that table and the set of numeric literals used in the body. It has no access to the function's name, branch structure, contract, examples or answers. It fits an exact decision tree with at most two levels of comparisons, preferring fewer tests. Several equivalent trees may fit.
3. The [reviewer](../discovery/review.py) renders a candidate `ensures` clause. It parses that clause again and checks that the allowed set at every input consists of exactly the observed result. It separately computes the set permitted by the written clause. With no clause, all 256 byte values are possible in this model.
4. The reviewer searches for concrete conflicts and tests seven simple policies on **every** input. These are either argument, their minimum or maximum, and the constants 0, 1 and 255. The list is deliberately incomplete. A local alternative may exist even if no listed policy works everywhere.
5. [Boundary questions](../discovery/questions.py) try the other branch at reachable equalities that would change the result. These are prompts for a reviewer. A human can use `--expect X Y Z` repeatedly to test specific choices.

### Reading the results

- **Exact** means the rule permits precisely the observed result at every pair.
- **Flexible** means the body satisfies the rule and some inputs admit more than one result.
- **Unspecified** means the function has no postcondition.
- **Conflict** means some inputs admit no byte or the body gives an excluded answer.

Run with `--json` for a structured report. Discovery normally exits successfully even if it finds an issue. Add `--require-conformance` to exit 1 for a conflict. This option permits flexible or missing clauses. A failed reviewer example or native check also exits 1. Invalid input and unavailable prerequisites exit 2.

### Input limits

Supply one UTF-8 file of at most 4,096 bytes with one function of type `(u8, u8) -> u8`. Plain parameter names, optional `pub`, `#[total]`, `#[inline]` and one optional `ensures` are supported. Return an argument, a decimal byte or an `if`/`else` expression nested at most two levels. Comparisons use `<`, `<=`, `==`, `!=`, `>=` or `>` between arguments or bytes. Calls, arithmetic, state, preconditions, loops and helpers are outside this reader.

The clause uses the [finite grammar](../spec_probe.py) with parameter names, `result`, decimal naturals and the operators `<`, `≤`, `≡`, `×`, `⊎`. Put spaces around operators and parentheses around each operand of conjunction and disjunction. Comments inside the clause are unsupported. This reader does not validate full Rattle syntax. Native lowering can still reject a file the model accepts.

## Evaluation

A separate agent prepared [12 synthetic functions](../evaluation/cases) and an [answer file](../evaluation/oracle.json) within this grammar. We froze them and saved the [first predictions](../results/discovery.json) before opening the answers. The model matched **12 of 12 output hashes and all 48 counts** across 786,432 input pairs. These are small constructed tests of behavior recovery. The upstream example is reported separately.

| Case | Classification | Multiple outputs | No output | Body excluded when another answer exists |
| --- | --- | ---: | ---: | ---: |
| [01 Cooling mode](../evaluation/cases/case01.rt) | Exact | 0 | 0 | 0 |
| [02 Mix channel](../evaluation/cases/case02.rt) | Flexible | 65,280 | 0 | 0 |
| [03 Handover](../evaluation/cases/case03.rt) | Conflict | 0 | 256 | 0 |
| [04 Reverse code](../evaluation/cases/case04.rt) | Conflict | 0 | 0 | 255 |
| [05 Display band](../evaluation/cases/case05.rt) | Unspecified | 65,536 | 0 | 0 |
| [06 Window pick](../evaluation/cases/case06.rt) | Flexible | 65,280 | 0 | 0 |
| [07 Alarm](../evaluation/cases/case07.rt) | Exact | 0 | 0 | 0 |
| [08 Stamp](../evaluation/cases/case08.rt) | Flexible | 256 | 0 | 0 |
| [09 Palette](../evaluation/cases/case09.rt) | Conflict | 32,385 | 32,896 | 0 |
| [10 Door state](../evaluation/cases/case10.rt) | Exact | 0 | 0 | 0 |
| [11 Route marker](../evaluation/cases/case11.rt) | Conflict | 255 | 0 | 255 |
| [12 Idle color](../evaluation/cases/case12.rt) | Conflict | 254 | 1 | 0 |

Counts refer to input pairs. Multiple outputs include the fourth measured category, `unconstrained`, where all 256 values qualify. A pair permitting multiple answers can also exclude the body's choice. The counts need not add to 65,536.

The brief for each case describes intent. The score measures table hashes and input counts only. Boundary prompts and reviewer example checks were added after the first evaluation. The alarm illustrates their use, so it cannot serve as an independent test of how often those prompts reveal an intent mismatch.

### Reproduction

```sh
python3 run_discovery.py
python3 -m unittest discover -s tests
```

The [runner](../run_discovery.py) predicts all 12 before reading the answers. It compares the four counts and SHA-256 of the raw output bytes per case, reproduces the first report byte for byte and checks the recorded proof inputs. The default run is offline and uses Python 3.10+ only.

| Frozen item | SHA-256 |
| --- | --- |
| Case files concatenated in filename order | `a345e67dba70e4f78234050207a7b43b0b480e01e39e0820565d0183a411c195` |
| Answer file | `c1e0f899ab7bd02f3ef16089c9ef5db67f92d4ec2a2978cdb697e4b418967fd3` |
| First prediction report | `49422147ad3aba8907de5cf51b68196af9d14d2bc98f5bec55aca3e63ee256a4` |

### Native checks

```sh
python3 run_discovery.py --native "$RATTLE"
```

This repeats the [native checks](../native/README.md) behind the [recorded results](../results/discovery-native.json). Each case gets a fresh proof project. Both AnTT kernels check that the original bytes lower to the specific Rattle intermediate representation used by the proof. For each byte pair the reference machine has **at least one execution** returning the prediction with an empty event trace. A deliberately wrong prediction must fail in the first batch.

A successful native check can establish a **counterexample** to the written rule. For compatible clauses it proves the prediction satisfies the translated rule for all byte pairs. For conflicts it proves the indicated contradiction or mismatch at a specific pair. Ambiguity proofs likewise cover a specific pair. The aggregate counts and alternative policies come from Python. The clause translation remains trusted. The proof leaves other executions, resource failures, termination guarantees, the production compiler and human intent open.

## Ask about equal inputs

When two observations agree, a cap or an offline marker can change what a rule permits. Use `--probe-ties` to inspect these examples alongside the first question.

```sh
python3 discover.py evaluation/cases/case07.rt --probe-ties
```

The extra list includes equal inputs at 0, 1, 254 and 255. The remaining slots go to byte literals from the body and clause, then their immediate neighbors, with up to 12 pairs total. The command reports the observed result, the number of legal answers and up to three examples. The flag is informational. It needs no answer key or brief.

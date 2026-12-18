# Find a counterexample beyond byte-sized inputs

A proposal increases a discount for annual orders starting at 19 seats. The change request says 20. Both versions obey the 20-point cap. Checking the cap alone lets the mistake through.

Run from the repository root with Python 3.10+ using an environment with the optional solver installed.

```sh
python3 -m pip install -r requirements-symbolic.txt
python3 symbolic.py demo/symbolic/discount.json
```

The [example](../demo/symbolic/discount.json) exits 1. A counterexample has 19 seats and at least 12 months. The solver can choose different valid examples. Correct `seats >= 19` to `seats >= 20` in a copy of the proposal to make the check pass.

## Which decisions are still open?

```sh
python3 symbolic.py demo/symbolic/rounding.json
python3 symbolic.py demo/symbolic/guarantee.json --require-stable-contract
```

The [rounding change](../demo/symbolic/rounding.json) switches from rounding down to rounding up on odd sums. The result always stays between the two inputs. A pass means the change obeys the written rules. At 0 and 1 the rule permits either answer. Add `--require-unique` to reject that flexibility.

The [guarantee example](../demo/symbolic/guarantee.json) leaves the code unchanged. Previously, a capped value of 1 with a cap of 1 had to return 1. The weaker rule also allows 0. The stability check rejects the new possibility with exit 1. It compares old and new allowed outputs on the **same input domain**. Keep a trusted copy of the old rule and preconditions outside the proposal if enforcing this in CI. A model author can otherwise edit the very condition being checked.

## Write a model

```json
{
  "name": "Increment at the limit",
  "bits": 64,
  "inputs": ["x"],
  "before": "saturate(x + 1)",
  "after": "wrap(x + 1)",
  "ensures": "result >= x",
  "change": "before == after"
}
```

Only one input out of 2⁶⁴ distinguishes these two versions. At 18,446,744,073,709,551,615 the proposal returns 0.

- Use one to six lowercase input names. Inputs and the final output are unsigned integers of the same width, 8, 16, 32 or 64 bits.
- Optional `requires` limits the inputs to both versions. It defaults to `True`.
- `before` and `after` compute integer results. Intermediates are mathematical integers. Write `wrap(value)` for reduction modulo 2 to the declared width, or `saturate(value)` to clamp to the unsigned range.
- `ensures` is a Boolean expression over the inputs and `result`. An optional `prior_ensures` checks the baseline against a different rule and enables the two output-set queries. Otherwise, both use `ensures`.
- `change` is a Boolean expression over inputs, `before` and `after`. Use `True` to impose no extra constraint on the change.

The checked expression subset accepts integer literals, unary minus, `+`, `-`, `*`, floor division `//`, remainder `%`, two-argument `min` and `max`, `abs`, `wrap`, `saturate`, comparisons, `True`, `False`, `and`, `or`, `not` and Python-style conditional expressions. Divisors must be positive integer literals. All branches are type-checked. Expressions are parsed into syntax trees and interpreted by a whitelist. Python code is never evaluated from the file.

The JSON file is limited to 32 KiB. Duplicate keys and unknown fields are rejected. Each expression allows up to 4,096 ASCII characters, 256 syntax nodes, 32 levels and 128-bit literals. Limit process resources separately for untrusted workloads. A solver timeout is per query and does not bound total CPU, memory or parsing time.

## Read the report

A satisfiable query (`sat`) supplies a witness that a separate Python evaluator replays. An unsatisfiable query (`unsat`) means Z3 ruled out such a witness for this model. An `unknown` result leaves the question open.

| Query | What a witness means |
| --- | --- |
| `domain` | An input meets the precondition |
| `before_violation`, `after_violation` | A result is out of range or violates its own rule |
| `change_violation` | The proposal violates the requested relation between results |
| `difference` | Both results satisfy their respective rules and disagree |
| `ambiguity` | The new rule allows two different results at one input |
| `added_output`, `removed_output` | A particular result became legal or ceased to be legal |

Exit 0 requires a nonempty domain, no violations and no unresolved queries. Differences, ambiguity and changes in the allowed output set are informational unless a corresponding rule or flag forbids them. Exit 1 indicates a concrete violation, even if other queries remain unresolved. Exit 2 indicates an input, dependency or tool error. Exit 3 indicates an empty domain or an inconclusive run with no confirmed violation. `--timeout-ms` accepts 1 to 120,000 per query and defaults to 5,000.

Use `--json` for the solver version, canonical model hash and individual outcomes. Use an integer-preserving parser for large values. Export the actual solver inputs to a new directory for inspection.

```sh
python3 symbolic.py demo/symbolic/rounding.json --json --smt2 rounding-queries
z3 rounding-queries/ambiguity.smt2
```

The export contains the logical query and `check-sat`. It omits the timeout and solver-specific witness. No independently checked proof of unsatisfiability is produced. The model can misrepresent the code, and the specification can misrepresent the goal. State, effects, exceptions and termination are outside this checker.

# Historical regression replay

This offline suite asks whether five small models reproduce a specific choice recorded in each of five upstream regression tests. Each commit predates 2021. We selected examples whose arithmetic fit the expression language after reading their fixes. The models, broad contracts, change rules and refinements are hand-written reconstructions. The historical tests supply the inputs and desired outcomes. This is a retrospective consistency check with no independent holdout, participant data or estimate of real-world detection rates.

Run from the repository root with Python 3.10 or newer.

```sh
python3 run_history.py
python3 -m unittest discover -s tests -p 'test_history.py'
```

The first command reads the [models](cases) and [test records](oracle.json) with the standard library. For each record it checks the reconstructed old output, the upstream expectation, and which outputs satisfy each contract at that input. It exits nonzero on a mismatch. It never downloads or executes the upstream projects.

With the optional `z3-solver` package installed, run either of these commands. The JSON form includes the solver version, query statuses, model hashes and concrete witnesses. Both modes support `--json`.

```sh
python3 run_history.py --solve
python3 run_history.py --solve --json
```

## What the tests say

The final column is the test expectation after the encoding below. The baseline column is calculated from the pre-fix logic. Each link opens the commit that changed the implementation and added or updated the test. The oracle records the original test file and test name.

| Upstream change | Historical input | Old model | Expected |
| --- | --- | ---: | ---: |
| [Commons Lang, 2008-11-05](https://github.com/apache/commons-lang/commit/a6a2d04877d91a4c7cfff889bb64e2627ca60994) | Dec 31, 2007 at 18:00, round to half-day | 12 | 24 |
| [Go time, 2017-03-31](https://github.com/golang/go/commit/105cc2bd6396f47bc613721fb6c1db66050e15ab) | 6917529027641081855 ns rounded to a multiple of 6917529027641081856 ns | 0 | 6917529027641081856 |
| [Go testing, 2013-06-02](https://github.com/golang/go/commit/a28609d66f74383ad23015aa810e3c76444057f5) | Round 101 down to a power of ten | 10 | 100 |
| [Guava, 2013-05-06](https://github.com/google/guava/commit/dc931f9621ab1865e67fbf026590b6371e4a19f3) | 65536 rows, 65536 columns, 131070 populated cells | 1 | 0 |
| [Moment.js, 2017-11-04](https://github.com/moment/moment/commit/6beb383a0ab0d4c8b3bb56d1393d810db79d486e) | Set the year of October 4, 2012 to 2017 | 20171031 | 20171004 |

## Model boundaries

- **Commons Lang** uses whole hours since midnight on December 31. The upstream helper checks that 18:00 rounds to January 1 at midnight, encoded as hour 24. We model a 24-hour day. Both half-days are equally close at a tie. The refinement picks the later one.
- **Go time** uses nonnegative durations below one positive quantum, both in signed 64-bit nanoseconds. The duration itself is the remainder. Doubling it can make a signed comparison see a negative number. The broad contract admits either adjacent multiple. The refinement chooses the nearest, with ties upward.
- **Go testing** covers 1 through 1099. In this range, the old repeated division stops after at most two steps and treats a residual 10 as a stopping point. A power of ten at most as large as the input satisfies the broad rule. The refinement requires the largest such power.
- **Guava** fixes the row count at 65536, allows 2 through 65536 columns and 65536 through 131072 occupied cells. The historical test populates the first row and first column except their shared corner. The old signed 32-bit area is nonpositive from 32768 columns through 65536, so even sparse inputs select dense storage. We encode dense as 1 and sparse as 0. The broad rule only constrains that encoding. The refinement requires strictly more than half the cells to be occupied for dense storage. The model stops at the layout choice, before any allocation.
- **Moment.js** fixes the month to October and both years to 1900 through 2099. In this interval 1900 is the only multiple of four that is not a leap year. The old logic moved an October date in a leap year to the end of October when setting the year. We encode the date as YYYYMMDD. The broad rule requires October in the target year. The refinement preserves the day.

## Reading the solver results

Each model has a broad contract and a restriction on how its outputs may change. The runner adds the oracle refinement to the broad contract for a second analysis. It checks six query results per model per contract, 60 in total. A satisfiable query must replay in Python. Unknown or unexpected results fail the run. Solver witnesses may differ from the historical examples.

| Query | Broad | Refined |
| --- | --- | --- |
| Domain contains an input | SAT | SAT |
| Old output violates the rule | UNSAT | SAT |
| Fixed output violates the rule | UNSAT | UNSAT |
| Change violates the stated restriction | UNSAT | UNSAT |
| Both outputs are permitted and different | SAT | UNSAT |
| Two distinct results are permitted at one input | SAT | UNSAT |

The refined analysis has overall status `fail` because the **old** model violates the refined rule. Finding this violation is an expected test success. The solver checks only the encoded domain and formulas. No result establishes equivalence to an upstream program, or that a reviewer would choose the same refinement.

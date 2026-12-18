# Blind model review

These eight synthetic briefs test whether a generated question helps a model find a rule error and give an example. They differ from the [earlier pilot](../../docs/review.md).

## Generate a packet

Run from the repository root with Python 3.10+ offline. Send each model session the printed packet alone. Use a fresh session for the other form. Keep the cases, tests, key and other responses out of view until both runs finish.

```sh
python3 blind_review.py A
python3 blind_review.py B
```

The forms keep the same order and swap which four items get a question. [Question generation](../../review_study.py) uses only Rattle source. Packet generation never opens the key. The model sees the questions, so only the answers are blinded.

## Score a response

Supply eight lines in packet order, each `keep`, `change x y z` with three integers from 0 through 255, or `change ?` to omit an example. Use the same form when scoring.

```sh
python3 blind_review.py A --score < answers-a.txt
python3 blind_review.py B --score < answers-b.txt
```

A separate AI agent wrote the intended output sets from the briefs alone. The [scorer](../../blind_review.py) verifies hashes of the cases and key. It compares the intended sets with the written Rattle clauses, independent of the function bodies. A proposed result earns credit if exactly one set permits it at the given input pair. A shared result or omitted example earns no example credit and leaves the decision score intact.

JSON reports correct decisions out of four, missed changes, unnecessary changes and valid examples out of two actual changes per condition. Each condition also includes two matching rules. Scores describe the tested packets and model sessions. The [tests](../../tests/test_blind_review.py) pin both packets and check the relations over every input pair.

## Recorded model runs

Two fresh sessions of the same model reviewed one form each. Each received the six instruction lines inline and a file containing just its eight items. The [recorded answers and scores](../../results/blind-review.json) include the packet hashes.

| Condition | Correct decisions | Valid examples | Missed changes | Unnecessary changes |
| --- | ---: | ---: | ---: | ---: |
| Plain | 8 of 8 | 4 of 4 | 0 | 0 |
| With a generated question | 8 of 8 | 4 of 4 | 0 | 0 |

The generated input exposed **2 of the 4 defective rules**. At the proposed inputs, the allowed and intended output sets differed for the archive at `(0, 201)` and the bids at `(20, 20)`. They agreed at `(1, 2)` for both the refill and channel rules. Both sessions found the refill error at `(31, 31)` and the channel error at `(1, 1)`.

Both conditions reached the maximum score. Eight synthetic items and two runs of one model give no evidence of an improvement. Replay the stored decisions and check the generated inputs against the key offline with `python3 -m unittest discover -s tests -p 'test_blind_review.py'`.

## Follow-up after looking at the misses

We added [equal-input probes](../../docs/discovery.md#ask-about-equal-inputs) after seeing the misses. At (31, 31), the refill rule permits leaving all 31 units even though taking the maximum of 30 would leave one unit. At (1, 1), the channel rule permits 0 even though both beacons are online at channel 1.

Together the original question and the extra probes covered all four defective rules on this set. This cost 56 additional distinct case and input combinations across eight items. The change was designed with these results in hand. The [coverage test](../../tests/test_tie_probes.py) measures whether an input reveals a difference in allowed outputs, independent of how a model might respond.

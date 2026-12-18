# Does an example help a reviewer catch a bad rule?

A reviewer gets a product brief and the written rule in plain English. The task is to decide whether the **rule itself** needs to change. A different implementation may be legal. The code may even be wrong while the rule is right.

## Try it privately

Use Python 3.10+ from the repository root. Choose one form before reading either the cases or the answer key.

```sh
python3 review_study.py A --interactive
```

Enter `keep` or `change` for each of eight items. Enter `quit` to stop. The program waits until the end to open the answer key and show feedback. It sends nothing and does not save responses.

For a group, assign fresh reviewers to A or B in equal numbers at random. Give each person one packet. Keep the key and other form out of view until everyone has finished. Reusing a reviewer on the same items would let memory influence the result.

## How the comparison works

Both forms contain the same briefs and rules in the same order. Each has four plain items and four with a question generated from the Rattle source. The two forms swap which items get a question. Both conditions in each form contain two rules that need a change and two that should stay as written.

The [packet generator](../review_study.py) selects a concrete impossible result, disagreement, choice or boundary. It uses the function and clause alone to choose the example. The plain-language descriptions are written in advance. Reviewers can see whether an item includes a question, so the blinding covers the answer key only.

To prepare a text packet, use `python3 review_study.py B`. The `--score` option accepts eight decisions in packet order and returns JSON. Use the interactive mode to keep answers out of shell history. The scorer counts both missed changes and unnecessary changes.

## Pilot result

Two isolated sessions of the same AI model reviewed one packet each. A separate agent prepared and froze the [cases](../evaluation/review/cases.json) and [answer key](../evaluation/review/key.json) before the reviews. Each reviewer saw its packet alone. The [recorded pilot](../results/review-pilot.json) includes file hashes, packet hashes, decisions and scores. The tests reproduce the packets and score the recorded decisions offline.

| Condition | Correct | Missed changes | Unnecessary changes |
| --- | ---: | ---: | ---: |
| Plain | 8 of 8 | 0 | 0 |
| With a generated question | 8 of 8 | 0 | 0 |

**Human reviewers so far — zero.** Both simulated reviewers reached the maximum score in both conditions. The pilot checks packet generation and scoring. It gives no estimate of an improvement for people. The two model runs provide very little independent evidence.

A useful next experiment would use new, harder cases from maintainers, with expected decisions fixed before the questions are generated. Ask each reviewer to supply a concrete example that demonstrates the error, and measure time as well as correct decisions. Keep deliberate flexibility in the test set to measure the cost of unnecessary changes.

# Which mistakes do the questions actually expose?

The blind review [misses](../blind/README.md#follow-up-after-looking-at-the-misses) suggested checking equal inputs near constants. We froze the first-question selector and tie checks before inspecting a second set of eight cases. A fresh AI session wrote the [new briefs, functions and intended rules](cases.json) from the reader grammar and parser, without access to the question generator, earlier cases or evaluation results. Six contracts were deliberately wrong and two were controls. No reviewer or answer-generating model participated in scoring.

**The first prompt exposed four of six defective rules. Adding the tie checks exposed the same four.** Across the eight cases the extra checks raised the number of distinct case and input combinations from 8 to 84. The improvement on the original set did not carry over.

| Case | Input pairs with different legal outputs | Inputs proposed | First question exposed a difference | With ties |
| --- | ---: | ---: | --- | --- |
| Kite status | 193 | 13 | Yes | Yes |
| Fade shade | 32,385 | 8 | No | No |
| Pump setting | 0 | 13 | Control | Control |
| Rail dispatch | 255 | 7 | Yes | Yes |
| Radio route | 1 | 10 | Yes | Yes |
| Museum entry | 11,990 | 8 | No | No |
| Shelf price | 0 | 12 | Control | Control |
| Organ note | 47,940 | 13 | Yes | Yes |

The radio fallback is wrong only at (181, 181). The first question finds it. Both misses require unequal arguments. A descending fade from 3 to 1 should permit 2. The written rule permits just 3 and 1. Museum tickets 146 and 147 are both in the west wing. The intended rule permits either ticket, while the written rule permits only 146. At equal inputs those differences disappear.

## Reproduce offline

```sh
python3 run_coverage.py
python3 run_coverage.py --json
```

The [runner](../../run_coverage.py) selects the first prompt and at most 12 additional tie examples using source alone, removing duplicates within each case. It then compares the complete written and intended output sets at all 65,536 pairs per case. A hit means at least one proposed input has different sets. This metric measures whether an input could expose an error. It does not measure whether a reviewer notices it or whether every differing result appears in the short display.

For comparison, uniform sampling without replacement with the same per-case budgets would expose **2.8618 rules in expectation**. For a case with D differing pairs and k draws, its hit probability is one minus the ratio of the number of k-element subsets of the 65,536 − D matching pairs to the number of k-element subsets of all 65,536 pairs. We sum those probabilities. This is a mathematical baseline, with no random trial or claim of statistical significance.

The [saved results](../../results/coverage.json) include the frozen case hash, proposed inputs and exact hits. The [selector version](https://github.com/Xyzophic/spec-probe/commit/5e3a1977654a9b62c5cb65dad9f7388df158447e) is available for comparison. The sample is small, synthetic and limited to a narrow grammar. The same AI session supplied each brief and its intended formula. An independent reviewer has not validated that translation.

# Spec Probe in your browser

[Open the playground](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/) or open [index.html](index.html) from a downloaded checkout in a modern browser. The playground needs JavaScript with BigInt support. The checker runs locally without a build step, server or account. On the public site, visitors who finish a comparison can choose to [report a first check](hosted/README.md). The [progress page](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/progress) shows only the aggregate. Declining sends nothing.

## The challenge

Can you find the one input pair that breaks the [retry policy](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry) before running the check? The three sample tests pass. Choose **Guess first** to read both rules in plain language and predict a failing pair. You can also choose **Check all 65,536 pairs** directly. Use **Explore** to inspect an input, see the two sets of legal outputs or save a JSON report. **Try the intended rule** copies the intended rule over the draft and compares them again. **Restore previous draft** brings your earlier version back.

| Example | What to look for |
| --- | --- |
| [Withdrawal limit](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#withdrawal) | Can the machine pay more than the available balance? |
| [Free shipping](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#shipping) | Can two orders at the threshold get different treatment? |
| [Tied scores](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#scores) | Does every pair of scores have a legal result? |
| [Pass expiry](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#expiry) | What happens at the exact cutoff? |
| [Retry default](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry) | Is a positive default always used when needed? |

## Use it in a code review or class

1. Give everyone the [one-page exercise](../docs/retry-challenge.pdf) or [open the retry example](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry). Ask each person to write down one input pair and what the service should do.
2. Use **Guess first**, enter the prediction and run the checker. Choose **Explore** to look up a second pair. Which new test would catch this mistake?
3. Switch to [tied scores](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#scores). Can the proposed rule return any legal answer in a tie? How does that differ from returning the wrong answer?
4. Ask which assumption a reviewer still has to confirm if both rules agree on every input.

To send the original question to another group, use **Share challenge**. A printed copy works offline. Its QR code opens the same exercise online. The [handout source](../docs/handout/build.py) includes rebuilding and QR verification instructions.

## Bring a rule

In the [custom editor](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#custom), try these two expressions. The first allows any result at least as large as both inputs.

```text
(x <= result) && (y <= result)
```

The second requires the exact maximum.

```text
result == specs.larger x y
```

At (3, 5) the first rule permits 6 while the second requires 5. Choose **Syntax** for all supported operators. Both inputs and each result are whole numbers from 0 to 255. A match means the two rules describe identical sets within that domain. Both can still be wrong about the intended behavior.

The editor keeps drafts in memory while this tab stays open. Reloading resets them. **Share challenge** offers **Copy challenge** for a question and link, or **Copy link only**. Both point to the original example on the public site. They leave out your edits, guesses and results. Downloaded reports include your edited rules and the first mismatch, when present. Review the file before sharing it.

[Submit a challenge](https://github.com/Xyzophic/spec-probe/issues/new?template=challenge.md) if the tool misses a case. Use a synthetic example. GitHub issues are public.

## Reproduce the checks

The sample tests check whether both rules allow the supplied answer. A passing sample can leave additional, unintended answers open. [engine.js](engine.js) compares all 256 potential outputs as a bit set for each of the 65,536 input pairs. It interprets only the supported grammar. The five built-in examples are taken from [the original 20](../examples.json).

Run from the repository root with Python 3.10+ and Node.js 18+.

```sh
python3 -m unittest discover -s tests -p test_playground.py -v
```

The tests compare the browser engine with Python for all 20 examples, check complete mismatch maps on five cases and verify that the interactive samples pass while their chosen counterexamples expose real mismatches. Fonts are bundled locally under their respective [Inter](fonts/inter-OFL.txt), [DM Mono](fonts/dm-mono-OFL.txt) and [Lora](fonts/lora-OFL.txt) Open Font Licenses.

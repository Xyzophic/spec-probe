# Check a pull request with Spec Probe

Start with an alarm that should sound as soon as the measured level reaches the limit. The sample job checks every pair of bytes and fails when the implementation violates its written rule.

Want to see a counterexample first? [Try the retry challenge](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry) in your browser. No setup required.

## Try the action

1. Copy [alarm.rt](alarm.rt) to `contracts/alarm.rt` in the repository you want to check.
2. Copy [example.yml](example.yml) to `.github/workflows/spec-probe.yml` in that repository. Review both full commit pins before enabling the workflow.
3. Open a pull request. The supplied function passes. As a negative control, change `level < limit` in the function body to `level <= limit`, leaving the rule intact. All 256 equal-input cases now give the wrong answer. The job shows the first mismatch at (0, 0).

For local reproduction from a trusted Spec Probe checkout, pass the path to your copy of the function.

```sh
python3 discover.py integrations/github/alarm.rt --require-conformance
```

The action also requires an explicit `ensures` clause. Each invocation checks one file. Repeat the step or use a matrix of trusted paths to check several files.

## Inputs

| Name | Default | Meaning |
| --- | --- | --- |
| `path` | Required | One workspace-relative `.rt` or `.json` file |
| `require-unique` | `'false'` | Fail when the rule permits multiple answers at any reachable input |
| `require-stable-contract` | `'false'` | Require a JSON model with `prior_ensures` and reject any added or removed legal result |

The runner accepts regular files up to 4 KiB for Rattle and 32 KiB for JSON. Use simple relative paths with letters, digits, spaces, underscores, periods, hyphens and forward slashes. Paths with symlinks, parent traversal, a `.git` segment or more than 1,024 characters fail. A malformed input, missing tool, model violation, empty domain or inconclusive solver result also fails.

## Check a symbolic model

For [integer models](../../docs/symbolic.md) the runner needs the Z3 package in its Python environment. For example, copy [rounding.json](../../demo/symbolic/rounding.json) to `contracts/rounding.json`. Replace the Spec Probe step after checkout with these steps in the example workflow.

```yaml
      - name: Prepare the optional solver
        shell: bash
        run: |
          python3 -I -m venv "$RUNNER_TEMP/probe-env"
          "$RUNNER_TEMP/probe-env/bin/python" -I -m pip --isolated install --only-binary=:all: --no-deps z3-solver==4.13.3.0
          echo "$RUNNER_TEMP/probe-env/bin" >> "$GITHUB_PATH"
      - uses: Xyzophic/spec-probe@a8d265e1992ecfda70f16450b6bf2e4609cb11b1
        with:
          path: contracts/rounding.json
```

This example passes because the change to rounding direction is deliberate. Add `require-unique: 'true'` under `with` to reject the rule that leaves both answers legal. Installing Z3 can require network access. The Rattle check uses Python 3.10+ and its standard library.

## What the check trusts

The [composite action](../../action.yml) runs its own pinned Python code with isolated imports. It reads the PR file as input, uses a restricted parser and prints selected fields. It never compiles submitted code or invokes native proof tools. The example uses a GitHub-hosted Linux runner with a job timeout, read-only contents permission and no persisted checkout credentials.

Keep the checker separate from the PR checkout. Avoid `uses: ./` on a contributor's branch. Keep the job free of secrets and other untrusted steps. See [GitHub's secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use). Review workflow and contract changes independently. A contributor who changes the policies and model together can make a check pass while changing the intended behavior.

A pass establishes conformance to the supplied rules within the [byte model](../../docs/discovery.md) or the [integer model](../../docs/symbolic.md). Review the connection to the actual software separately.

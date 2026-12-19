# Use Spec Probe with Codex or Claude Code

The same [project instructions](spec-probe/SKILL.md) work in both clients. They guide an agent through a local CLI review and ask it to report a concrete input that distinguishes the rules. No agent server is required.

Want to see a counterexample first? [Try the retry challenge](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry) in your browser. No setup required.

## Set up one project

Start in a trusted checkout of [Spec Probe](https://github.com/Xyzophic/spec-probe) with Python 3.10+ on macOS or Linux. Review the instruction file before copying it. The commands below create a new, isolated environment and install the 0.1.0 wheel pinned by commit and SHA-256. If you already have the trusted command on PATH, set `SP_SOURCE="$PWD"` and skip the rest of this block.

```sh
SP_SOURCE="$PWD"
SP_ENV="$(mktemp -d)" && python3 -m venv "$SP_ENV" && . "$SP_ENV/bin/activate" &&
  "$SP_ENV/bin/python" -m pip install --no-deps "https://raw.githubusercontent.com/Xyzophic/spec-probe/f118509476c947efe00ec313a6429aa41425c414/dist/spec_probe-0.1.0-py3-none-any.whl#sha256=50950a11341234a644cd167d5f46daf828bb4b2e3f9bf0d1a3dbdb94fc45da74" &&
  spec-probe --version
```

For integer models, also install `python -m pip install z3-solver==4.13.3.0` in the active environment. The byte example below works without Z3.

In the same terminal, change to the root of the trusted project you want to review. Copy the instructions manually or use the [optional skills.sh setup](#optional-setup-with-skillssh).

### Manual setup

Select **one** location or repeat for both. These commands stop if an existing `spec-probe` directory would be replaced.

**Codex**

```sh
mkdir -p .agents/skills && mkdir .agents/skills/spec-probe &&
  cp "$SP_SOURCE/integrations/agents/spec-probe/SKILL.md" .agents/skills/spec-probe/
```

**Claude Code**

```sh
mkdir -p .claude/skills && mkdir .claude/skills/spec-probe &&
  cp "$SP_SOURCE/integrations/agents/spec-probe/SKILL.md" .claude/skills/spec-probe/
```

### Optional setup with skills.sh

With Node.js 22.20+ and `npx`, use the [skills CLI](https://github.com/vercel-labs/skills) to fetch the agent instructions. You'll still need the Python command from the first step. The [CLI collects install telemetry](https://skills.sh/docs/cli) by default. Set `export DISABLE_TELEMETRY=1` to opt out.

Check discovery without installing the skill. The list should include `spec-probe`.

```sh
npx skills@1.11.0 add Xyzophic/spec-probe --list
```

To install in the current project, use `codex` or replace it with `claude-code`. To use your reviewed checkout instead of the latest GitHub version, replace `Xyzophic/spec-probe` with `"$SP_SOURCE"` in both commands.

```sh
npx skills@1.11.0 add Xyzophic/spec-probe --skill spec-probe --project --agent codex
```

## Try a review

Start the agent in the target project with the environment active. If it uses a different PATH, give it the absolute executable path printed by `command -v spec-probe`. The temporary environment is suitable for a first trial. For a permanent environment, follow the [install guide](../../docs/install.md).

Create a new file named `alarm.rt` in a test project. This example is intentionally wrong at equality.

```rust
#[total]
pub fn alarm(level: u8, limit: u8) -> u8
    ensures { ((level ≤ limit) × (result ≡ 0)) ⊎ ((limit < level) × (result ≡ 1)) }
{
    if level <= limit { 0 } else { 1 }
}
```

In Codex, enter the following prompt.

```text
$spec-probe Review alarm.rt. The alarm must sound at or above the limit. Check (40, 40) and report what the code and the rule each say. Leave the files unchanged.
```

In Claude Code, use the same prompt starting with `/spec-probe`. To check the result directly, run

```sh
spec-probe discover alarm.rt --require-conformance --probe-ties --expect 40 40 1 --json
```

Expect **exit 1**. The body returns 0 and its rule excludes 1 at equality. They agree with each other everywhere, yet both contradict the requested example. In a copy, change the condition to `level < limit` and make the matching rule use `level < limit` for 0 and `limit ≤ level` for 1. The same check should exit 0.

For a calculation in another language, try this prompt with the optional solver.

```text
$spec-probe Check a 64-bit unsigned increment that changed from saturating to wrapping. The output must never decrease and the change must preserve every answer. Build a temporary model and show one counterexample.
```

The model differs at 18,446,744,073,709,551,615. The original keeps that value and the replacement returns 0. The result applies to the [modeled arithmetic](../../docs/symbolic.md). It leaves the translation from source code to the model open to review.

## Remove the integration

For a manual setup, remove only the copied `spec-probe/SKILL.md` in the project directories you chose and each now-empty `spec-probe` directory. For skills.sh, run `npx skills@1.11.0 remove spec-probe --agent codex` from the project, substituting `claude-code` if appropriate.

Remove the trial file if you created it. Run `deactivate` if you activated the trial environment. You can remove that temporary environment after confirming its location with `printf '%s\n' "$SP_ENV"`.

See the [Codex instructions](https://developers.openai.com/codex/skills/) and [Claude Code instructions](https://code.claude.com/docs/en/skills) for project discovery and invocation.

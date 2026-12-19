# Spec Probe for MCP clients

Ask Codex or Claude Code to check a small rule, Rattle function or proposed change. The client starts a local Python process and sends the text to check over standard input. This integration uses the [official Python SDK](https://pypi.org/project/mcp/1.29.0/).

Want to see a counterexample first? [Try the retry challenge](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry) in your browser. No setup required.

## Set up the server

Use a trusted checkout of this repository with Python 3.10 or newer. The server and tests live in the checkout. Run these commands from its root on macOS or Linux.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r integrations/mcp/requirements.txt
.venv/bin/python -m unittest discover -s tests -p test_mcp.py -v
PYTHON="$PWD/.venv/bin/python"
SERVER="$PWD/integrations/mcp/server.py"
```

The tests start an actual server, initialize a client session and call all three tools. Check that four tests ran with no skips. The installer uses the package index. The analysis runs locally once dependencies are installed.

### Codex

From the same shell, register the server and check the list.

```sh
codex mcp add spec-probe -- "$PYTHON" -I -B "$SERVER"
codex mcp list
```

See [Codex MCP configuration](https://developers.openai.com/codex/mcp/).

### Claude Code

From the same shell, change into the project where you want to use the server. Keep the two variables pointing at the trusted checkout. Register a local server for this project.

```sh
claude mcp add --transport stdio --scope local spec-probe -- "$PYTHON" -I -B "$SERVER"
claude mcp list
```

See [Claude Code MCP configuration](https://code.claude.com/docs/en/mcp).

For another stdio client, use the virtual environment's absolute Python path as the command. Supply `-I`, `-B` and the absolute path to `server.py` as separate arguments. Keep the checkout and virtual environment in place. On Windows the Python executable is under `.venv\Scripts\python.exe`.

## Try a first review

Start a new client session and ask the agent this question.

> Use Spec Probe's compare_rules tool. My baseline is `ensures { result ≡ specs.larger x y }`. My candidate is `ensures { (x ≤ result) × (y ≤ result) }`. What changes at [3, 5]? Give one newly legal answer and count the input pairs affected.

The baseline allows only 5. The candidate allows all 251 results from 5 through 255. Across the full byte domain, 65,025 input pairs gain at least one answer.

| Tool | Inline arguments | Meaning |
| --- | --- | --- |
| `compare_rules` | `candidate`, `baseline`, optional `example` pair | Compare legal results across all 65,536 pairs using the [byte rule grammar](../../docs/rattle.md). Each rule permits up to 1,000 characters. |
| `review_rattle` | `source`, optional `expect` array of up to 16 triples `[x, y, result]`, optional `probe_ties` | Review [one restricted function](../../docs/discovery.md) of up to 4,096 UTF-8 bytes. Check `expectations_met` separately from `status`. A function can match the written rule everywhere and still fail a requested example. |
| `check_model` | `model` object | Pass the fields of a [symbolic model](../../docs/symbolic.md) directly. Each expression allows up to 4,096 characters. Z3 gets 1,000 ms per query. `unknown` and `vacuous` leave the check unresolved. |

For example, give the agent this input for `check_model` and ask which value breaks the change request.

```json
{
  "model": {
    "name": "Increment at the limit",
    "bits": 64,
    "inputs": ["x"],
    "before": "x",
    "after": "wrap(x + 1)",
    "ensures": "result >= x",
    "change": "after >= before"
  }
}
```

At `18446744073709551615` the proposal returns 0. Witness integers outside the exact JSON safe-integer range are returned as decimal strings. A model result of `fail` is a successful tool call that found a violation. Invalid input is a tool error. Inspect the individual queries for ambiguity and changes in allowed outputs even on a passing model.

## Trust boundary

The tools accept inline data only. They offer no file access by caller-supplied path, compiler, native prover, shell or HTTP endpoint. They never execute a submitted program. Clients can send prompts and tool results to their own providers. Use only data you are comfortable sharing with your chosen client.

Inputs are bounded by the tool schemas and parsers. These bounds apply after MCP message decoding. Use a trusted local client and checkout. A solver timeout limits an individual query and gives no process-wide memory or runtime guarantee. Findings apply to the modeled domain and rules. Confirm the rules against the intended behavior before relying on any verdict.

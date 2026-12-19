#!/usr/bin/env python3
"""Serve bounded, read-only Spec Probe checks on MCP standard input and output."""
import asyncio
from pathlib import Path
import sys

try:
    from mcp import types
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
except ImportError:
    raise SystemExit("Install the local server dependencies with "
                     "python -m pip install -r integrations/mcp/requirements.txt") from None

# Clients may launch this file from the project they are reviewing.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from discover import discover
from discovery import questions, rattle, symbolic
from spec_probe import parse, review


app = Server(
    "spec-probe",
    version="0.1.0",
    instructions="Send inline models, rules or restricted Rattle functions. "
                 "Treat examples as questions about intent. Preserve the approved baseline.",
)
READ_ONLY = types.ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)


def record(properties, *required):
    return dict(type="object", properties=properties, required=list(required),
                additionalProperties=False)


def text(limit):
    return dict(type="string", minLength=1, maxLength=limit)


def byte_tuple(length):
    return dict(type="array", minItems=length, maxItems=length,
                items=dict(type="integer", minimum=0, maximum=255))


MODEL = record({
    "name": text(120),
    "inputs": dict(type="array", minItems=1, maxItems=6, uniqueItems=True, items=text(32)),
    "bits": dict(type="integer", enum=[8, 16, 32, 64]),
    **{key: text(4096) for key in ("requires", "before", "after", "ensures",
                                   "prior_ensures", "change")},
}, *sorted(symbolic.FIELDS))

TOOLS = [
    types.Tool(
        name="compare_rules", annotations=READ_ONLY,
        description="Compare candidate and baseline byte rules for all 65,536 input pairs. "
                    "Use ensures { result ≡ x } syntax with x, y and result. "
                    "Optional example [x,y] returns both full sets of legal outputs.",
        inputSchema=record({"candidate": text(1000), "baseline": text(1000),
                            "example": byte_tuple(2)}, "candidate", "baseline"),
    ),
    types.Tool(
        name="review_rattle", annotations=READ_ONLY,
        description="Infer and review one restricted Rattle function of two u8 arguments. "
                    "Pass inline source and optional expected [x,y,result] triples. "
                    "Set probe_ties to inspect additional equal inputs.",
        inputSchema=record({"source": text(4096), "probe_ties": dict(type="boolean"),
                            "expect": dict(type="array", maxItems=16, items=byte_tuple(3))},
                           "source"),
    ),
    types.Tool(
        name="check_model", annotations=READ_ONLY,
        description="Check a Spec Probe integer model using Z3. Pass before/after expressions, "
                    "an ensures rule over result and a change rule over before and after. "
                    "Example: inputs ['x'], before 'x', after 'wrap(x + 1)', "
                    "ensures 'result >= x', change 'after >= before'. "
                    "Optional prior_ensures enables reporting added and removed legal outputs. "
                    "Witness integers outside the safe JSON range are decimal strings.",
        inputSchema=record({"model": MODEL}, "model"),
    ),
]


def exact_numbers(value):
    """Preserve large integer witnesses for clients parsing JSON as binary64."""
    if type(value) is int and abs(value) >= 2**53:
        return str(value)
    if isinstance(value, dict):
        return {k: exact_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [exact_numbers(v) for v in value]
    return value


@app.list_tools()
async def list_tools():
    return TOOLS


@app.call_tool()
async def call_tool(name, arguments):
    # The SDK validates each input schema before dispatch, including unknown fields.
    if name == "compare_rules":
        pair = arguments.get("example", [3, 5])
        if any(type(n) is not int for n in pair):
            raise ValueError("Give two integer bytes for the example")
        report = review(parse(arguments["candidate"]), parse(arguments["baseline"]), pair)
        counts = report["counts"]
        report["equivalent"] = not (counts["newly_allowed"] or counts["newly_excluded"])
        report["scope"] = "Allowed byte results only. Equivalent rules can both be wrong."
        return report

    if name == "review_rattle":
        source = arguments["source"].encode("utf-8")
        examples = arguments.get("expect", [])
        questions.validate_examples(examples)
        candidate, report = discover(source)
        matched = questions.enrich(rattle.read(source), candidate, report, examples,
                                   probe_ties=arguments.get("probe_ties", False))
        report["expectations_met"] = matched if examples else None
        return report

    if name == "check_model":
        try:
            return exact_numbers(symbolic.analyze(arguments["model"], timeout_ms=1000))
        except ImportError:
            raise ValueError("Install requirements-symbolic.txt for check_model") from None

    raise ValueError("Unknown Spec Probe tool")


async def main():
    async with stdio_server() as (read, write):
        await app.run(read, write, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())

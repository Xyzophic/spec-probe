"""Exercise MCP over actual stdio with the optional SDK and an unrelated working directory."""
from datetime import timedelta
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "integrations/mcp/server.py"
try:
    HAS_SDK = version("mcp") == "1.29.0"
except PackageNotFoundError:
    HAS_SDK = False

if HAS_SDK:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client


@asynccontextmanager
async def client():
    with tempfile.TemporaryDirectory() as directory:
        # Test runners may stage optional packages outside the environment.
        env = {k: os.environ[k] for k in ("PYTHONPATH",) if k in os.environ}
        params = StdioServerParameters(command=sys.executable, args=["-B", str(SERVER)],
                                       cwd=directory, env=env)
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=30)) as session:
                hello = await session.initialize()
                yield session, hello


@unittest.skipUnless(HAS_SDK, "install integrations/mcp/requirements.txt to test the server")
class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_initialize_list_and_compare(self):
        async with client() as (session, hello):
            self.assertEqual(hello.serverInfo.name, "spec-probe")
            tools = (await session.list_tools()).tools
            self.assertEqual({tool.name for tool in tools},
                             {"compare_rules", "review_rattle", "check_model"})
            for tool in tools:
                self.assertTrue(tool.annotations.readOnlyHint)
                self.assertFalse(tool.annotations.openWorldHint)
                self.assertFalse(tool.inputSchema["additionalProperties"])
            result = await session.call_tool("compare_rules", {
                "candidate": "ensures { (x ≤ result) × (y ≤ result) }",
                "baseline": "ensures { result ≡ specs.larger x y }",
                "example": [3, 5],
            })
            self.assertFalse(result.isError)
            report = result.structuredContent
            self.assertEqual(report, json.loads(result.content[0].text))
            self.assertEqual(report["input_pairs"], 65536)
            self.assertEqual(report["counts"]["newly_allowed"], 65025)
            self.assertFalse(report["equivalent"])
            self.assertEqual(report["example"]["reference"], [5])
            self.assertEqual(report["example"]["allowed"], list(range(5, 256)))

    async def test_explicit_example_can_disagree_with_rule_and_code(self):
        source = (ROOT / "evaluation/cases/case07.rt").read_text(encoding="utf-8")
        async with client() as (session, _):
            result = await session.call_tool("review_rattle", {
                "source": source, "probe_ties": True, "expect": [[40, 40, 1]],
            })
            self.assertFalse(result.isError)
            report = result.structuredContent
            self.assertEqual(report["status"], "exact")
            self.assertFalse(report["expectations_met"])
            self.assertFalse(report["expectations"][0]["allowed_by_rule"])
            self.assertFalse(report["expectations"][0]["matches_body"])
            self.assertTrue(report["tie_probes"])

    async def test_bad_requests_rejected_then_valid_request_succeeds(self):
        rule = "ensures { result ≡ x }"
        args = {"candidate": rule, "baseline": rule}
        async with client() as (session, _):
            bad = [
                ("compare_rules", {**args, "example": [-1, 1]}),
                ("compare_rules", {**args, "example": [True, 1]}),
                ("compare_rules", {**args, "candidate": "X" * 1001}),
                ("compare_rules", {**args, "file": str(ROOT / "README.md")}),
                ("review_rattle", {"source": "A" * 4097}),
                ("review_rattle", {"source": str(ROOT / "evaluation/cases/case07.rt")}),
                ("review_rattle", {"source": "fn x() {}", "expect": [[1, 2, 3]] * 17}),
                ("check_model", {"model": {}}),
            ]
            for name, arguments in bad:
                result = await session.call_tool(name, arguments)
                self.assertTrue(result.isError, (name, arguments))
            result = await session.call_tool("compare_rules", args)
            self.assertTrue(result.structuredContent["equivalent"])

    @unittest.skipUnless(find_spec("z3"), "optional z3-solver")
    async def test_model_violation_and_lossless_witness(self):
        model = dict(name="At the limit", inputs=["x"], bits=64,
                     before="x", after="wrap(x + 1)", ensures="result >= x",
                     change="after >= before")
        async with client() as (session, _):
            bad = {**model, "before": "open('untrusted')"}
            result = await session.call_tool("check_model", {"model": bad})
            self.assertTrue(result.isError)
            result = await session.call_tool("check_model", {"model": model})
            self.assertFalse(result.isError)
            report = result.structuredContent
            self.assertEqual(report["status"], "fail")
            witness = report["queries"]["change_violation"]["witness"]
            self.assertEqual(witness["inputs"]["x"], str(2**64 - 1))
            self.assertEqual(witness["after"], 0)

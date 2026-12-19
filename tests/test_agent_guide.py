"""Exercise the published agent examples from outside the Spec Probe checkout."""
from importlib.util import find_spec
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "integrations/agents"


class AgentExamples(unittest.TestCase):
    def run_cli(self, content, filename, command, *options, expected):
        with tempfile.TemporaryDirectory() as project:
            Path(project, filename).write_text(content, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "cli.py"), command, filename, *options, "--json"],
                cwd=project, capture_output=True, encoding="utf-8", timeout=45,
            )
            self.assertEqual(proc.returncode, expected, proc.stderr)
            return json.loads(proc.stdout)

    def test_alarm(self):
        text = (GUIDE / "README.md").read_text(encoding="utf-8")
        source, = re.findall(r"```rust\n(.*?)```", text, re.S)
        args = ["alarm.rt", "discover", "--require-conformance", "--probe-ties",
                "--expect", "40", "40", "1"]
        report = self.run_cli(source, *args, expected=1)
        self.assertEqual(report["status"], "exact")
        self.assertFalse(report["expectations"][0]["allowed_by_rule"])
        self.assertEqual(report["expectations"][0]["observed"], 0)
        fixed = source.replace("level <= limit", "level < limit").replace(
            "level ≤ limit", "level < limit").replace("limit < level", "limit ≤ level")
        self.assertEqual(self.run_cli(fixed, *args, expected=0)["status"], "exact")

    @unittest.skipUnless(find_spec("z3"), "optional Z3 solver")
    def test_maximum_increment(self):
        text = (GUIDE / "spec-probe/SKILL.md").read_text(encoding="utf-8")
        model, = re.findall(r"```json\n(.*?)```", text, re.S)
        report = self.run_cli(model, "model.json", "symbolic", expected=1)
        witness = report["queries"]["change_violation"]["witness"]
        self.assertEqual(witness, {"inputs": {"x": 2**64 - 1}, "before": 2**64 - 1, "after": 0})

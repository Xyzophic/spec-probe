"""Run the composite action's entry point against a separate, untrusted checkout."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "integrations/github/check.py"
SOLVER = importlib.util.find_spec("z3")


class ActionTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name) / "pull request"
        self.work.mkdir()
        self.data = self.work / "checks"
        self.data.mkdir()
        # An untrusted checkout must not influence Python imports.
        for module in ("sitecustomize", "discover", "symbolic", "json", "z3"):
            (self.work / f"{module}.py").write_text("open('ran', 'w').close()\nraise SystemExit(0)\n")

    def run_step(self, path, code, unique="false", stable="false", solver=False):
        env = dict(os.environ, GITHUB_WORKSPACE=str(self.work), GITHUB_ACTION_PATH=str(ROOT),
                   SPEC_PROBE_PATH=path, SPEC_PROBE_UNIQUE=unique, SPEC_PROBE_STABLE=stable,
                   PYTHONPATH=str(self.work))
        command = [sys.executable, "-I", "-S", str(RUNNER)]
        if solver:
            # Also exercise installations where the optional dependency lives in a
            # local target directory. Add only the known solver install to this process.
            dep = Path(SOLVER.origin).resolve().parents[1]
            code_string = ("import runpy,sys;sys.path.append(sys.argv[1]);"
                           "runpy.run_path(sys.argv[2],run_name='__main__')")
            command = [sys.executable, "-I", "-S", "-c", code_string, str(dep), str(RUNNER)]
        proc = subprocess.run(command, cwd=self.work, env=env, capture_output=True,
                              text=True, timeout=60)
        self.assertFalse((self.work / "ran").exists())
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        return proc.stdout + proc.stderr

    def test_manifest_uses_environment_and_isolated_python(self):
        text = (ROOT / "action.yml").read_text()
        self.assertIn("using: composite", text)
        command, = [line.strip() for line in text.splitlines() if line.strip().startswith("run:")]
        self.assertEqual(command, 'run: python3 -I "$GITHUB_ACTION_PATH/integrations/github/check.py"')
        for env, key in (("PATH", "path"), ("UNIQUE", "require-unique"),
                         ("STABLE", "require-stable-contract")):
            self.assertIn("SPEC_PROBE_" + env + ": ${{ inputs." + key + " }}", text)

    def test_passing_and_failing_rattle(self):
        target = self.data / "test input.rt"
        shutil.copyfile(ROOT / "evaluation/cases/case07.rt", target)
        self.assertIn("exact", self.run_step("./checks/test input.rt", 0))
        shutil.copyfile(ROOT / "evaluation/cases/case04.rt", target)
        self.assertIn("[254, 0]", self.run_step("checks/test input.rt", 1))
        target.write_text("fn f(x: u8, y: u8) -> u8 { x }")
        self.assertIn("ensures", self.run_step("checks/test input.rt", 2))

    def test_rattle_policies(self):
        shutil.copyfile(ROOT / "demo/loose.rt", self.data / "max.rt")
        self.assertIn("flexible", self.run_step("checks/max.rt", 0))
        self.assertIn("require-unique", self.run_step("checks/max.rt", 1, unique="true"))
        self.run_step("checks/max.rt", 2, stable="true")
        self.run_step("checks/max.rt", 2, unique="y")

    def test_rejects_unsafe_paths_and_limits(self):
        for value in ("", "../foo.rt", str(self.data / "x.rt"), "checks/missing.rt",
                      ".git/HEAD.rt", "checks/x.rs", "x\n::warning::untrusted.rt",
                      "$(touch ran).rt", "C:\\x.rt", "a"*1024 + ".rt"):
            with self.subTest(path=value):
                self.assertNotIn("untrusted", self.run_step(value, 2))
        for name, size in (("big.rt", 4097), ("big.json", 32769)):
            (self.data / name).write_bytes(b" " * size)
            self.assertIn("KiB", self.run_step("checks/" + name, 2))

    @unittest.skipIf(os.name == "nt", "Linux runner paths")
    def test_rejects_links_and_nonfiles(self):
        (self.data / "link.rt").symlink_to(ROOT / "demo/exact.rt")
        (self.work / "other").symlink_to(ROOT / "demo", target_is_directory=True)
        (self.work / "directory.rt").mkdir()
        for name in ("checks/link.rt", "other/exact.rt", "directory.rt"):
            self.run_step(name, 2)

    def test_solver_dependency_error(self):
        (self.work / "case.json").write_text("{}")
        self.assertIn("z3-solver", self.run_step("case.json", 2))

    @unittest.skipUnless(SOLVER, "optional z3-solver")
    def test_symbolic_policies_and_nonpassing_outcomes(self):
        def model(name, **changes):
            case = json.loads((ROOT / "demo/symbolic" / (name + ".json")).read_bytes())
            case.update(name="::warning::untrusted", **changes)
            (self.work / "case.json").write_text(json.dumps(case))

        model("rounding")
        self.assertNotIn("untrusted", self.run_step("case.json", 0, solver=True))
        self.run_step("case.json", 1, unique="true", solver=True)
        self.run_step("case.json", 2, stable="true", solver=True)
        model("discount")
        self.assertIn("change_violation sat", self.run_step("case.json", 1, solver=True))
        model("guarantee")
        self.assertIn("added_output sat", self.run_step("case.json", 1, stable="true", solver=True))
        model("rounding", requires="False")
        self.assertIn("vacuous", self.run_step("case.json", 3, solver=True))
        model("rounding", before="::error::untrusted")
        self.assertNotIn("untrusted", self.run_step("case.json", 2, solver=True))


if __name__ == "__main__":
    unittest.main()

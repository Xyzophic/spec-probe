"""Exercise native_check without launching native tools or downloading files."""
import io
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import native_check


class NativeCheckTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "test checkout"
        for path in native_check.REQUIRED:
            full = self.root / path
            full.parent.mkdir(exist_ok=True, parents=True)
            full.touch()
        which = patch("native_check.shutil.which", return_value="/bin/bazel")
        run = patch("native_check.subprocess.run")
        self.which = which.start()
        self.run_build = run.start()
        self.addCleanup(which.stop)
        self.addCleanup(run.stop)

    def invoke(self, *args):
        buf = io.StringIO()
        with redirect_stderr(buf), redirect_stdout(buf):
            code = native_check.main(["--checkout", str(self.root), *args])
        return code, buf.getvalue()

    def test_preflight_never_builds(self):
        code, text = self.invoke()
        self.assertEqual(code, 0)
        self.assertIn("No build ran", text)
        self.run_build.assert_not_called()

    def test_explicit_build_flag_required(self):
        with self.assertRaises(SystemExit) as err:
            self.invoke("--b")
        self.assertEqual(err.exception.code, 2)
        self.run_build.assert_not_called()

    def test_missing_directory(self):
        self.root /= "absent"
        code, text = self.invoke("--build")
        self.assertEqual(code, 2)
        self.assertIn("no checkout", text)
        self.run_build.assert_not_called()

    def test_missing_proof(self):
        (self.root / "rattle/tests/programs/separate/a/proofs/Lib.antt").unlink()
        code, text = self.invoke("--build")
        self.assertEqual(code, 2)
        self.assertIn("proofs/Lib.antt", text)
        self.run_build.assert_not_called()

    def test_missing_bazel(self):
        self.which.return_value = None
        for args in [(), ("--build",)]:
            code, text = self.invoke(*args)
            self.assertEqual(code, 2)
            self.assertIn("UNAVAILABLE", text)
        self.run_build.assert_not_called()

    def test_fixed_verified_build_target_and_limited_scope(self):
        self.run_build.return_value.returncode = 0
        code, text = self.invoke("--build")
        self.assertEqual(code, 0)
        self.assertIn("No Spec Probe proofs checked", text)
        self.run_build.assert_called_once_with(
            ["/bin/bazel", "build", "//tests/programs/separate/a:a"],
            cwd=self.root / "rattle", check=False, shell=False)

    def test_nonzero_exit(self):
        self.run_build.return_value.returncode = 7
        code, text = self.invoke("--build")
        self.assertEqual(code, 1)
        self.assertIn("status 7", text)
        self.assertNotIn("BUILT", text)

    def test_execution_error(self):
        self.run_build.side_effect = OSError("no executable")
        code, text = self.invoke("--build")
        self.assertEqual(code, 1)
        self.assertIn("FAILED", text)
        self.assertNotIn("BUILT", text)


if __name__ == "__main__":
    unittest.main()

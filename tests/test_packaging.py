"""Check the installed entry point without network access or repository imports."""
from importlib import metadata
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def build_tools():
    try:
        metadata.version("pip")
        return int(metadata.version("setuptools").split(".")[0]) >= 77
    except (metadata.PackageNotFoundError, ValueError):
        return False


class PackagingTests(unittest.TestCase):
    @unittest.skipUnless(build_tools(), "offline build needs pip and setuptools 77+")
    def test_offline_wheel(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source = base / "source"
            source.mkdir()
            for f in [ROOT / "pyproject.toml", ROOT / "LICENSE", *ROOT.glob("*.py")]:
                shutil.copyfile(f, source / f.name)
            for subdir in ("native", "discovery"):
                shutil.copytree(ROOT / subdir, source / subdir,
                                ignore=shutil.ignore_patterns("__pycache__"))

            def run(*args):
                result = subprocess.run([sys.executable, *args], cwd=base,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout

            run("-m", "pip", "wheel", "--no-index", "--no-build-isolation", "--no-deps",
                "--disable-pip-version-check", "./source")
            wheel, = base.glob("*.whl")
            with ZipFile(wheel) as archive:
                files = set(archive.namelist())
                self.assertEqual({f.split("/")[0] for f in files},
                                 {"specprobe_cli", "spec_probe-0.1.0.dist-info"})
                for path in (ROOT / "native").glob("*.antt"):
                    self.assertIn(f"specprobe_cli/native/{path.name}", files)
                self.assertIn("spec_probe-0.1.0.dist-info/licenses/LICENSE", files)
                self.assertNotIn("specprobe_cli/run_suite.py", files)
                archive.extractall(base / "installed")

            # Disable site packages and load the entry point from the wheel itself.
            script = (
                "import sys, importlib.metadata as m\n"
                "sys.path.insert(0, 'installed')\n"
                "dist = m.distribution('spec-probe')\n"
                "entry, = dist.entry_points.select(group='console_scripts', name='spec-probe')\n"
                "sys.exit(entry.load()())"
            )
            self.assertEqual(run("-I", "-S", "-c", script, "--version").strip(), "spec-probe 0.1.0")
            for name in ("scan", "discover", "compare", "symbolic"):
                self.assertIn(f"spec-probe {name}", run("-I", "-S", "-c", script, name, "--help"))

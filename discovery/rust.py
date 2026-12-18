"""Compile and run trusted, standalone Rust source. This is not a sandbox."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .model import SIZE


HARNESS = """#![forbid(unsafe_code)]
mod subject;
use std::io::Write;

trait Byte {}
impl Byte for bool {}
impl Byte for u8 {}

fn collect<T: Byte + Into<u8>>(f: fn(u8, u8) -> T) {
    let mut bytes = Vec::with_capacity(65536);
    for x in 0..=255 {
        for y in 0..=255 {
            bytes.push(f(x, y).into());
        }
    }
    std::io::stdout().lock().write_all(&bytes).unwrap();
}
"""


def _run(work, command, stage):
    try:
        result = subprocess.run(command, cwd=work, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Rust {stage} timed out") from exc
    if result.returncode:
        reason = result.stderr[:2000].decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Rust {stage} exited {result.returncode}\n{reason}")
    return result.stdout


def sample(source: bytes, function: str, rustc: str) -> tuple[bytes, str]:
    """Run a trusted Rust function on every u8 pair in x-major order.

    The function must be deterministic, pure and return a u8 or a bool (0/1).
    The compiler and source run with the caller's privileges. Only use trusted
    code. A fresh temporary directory keeps generated files out of the project.
    """
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", function) or function in ("_", "unsafe"):
        raise ValueError("Expected a plain Rust function name")
    compiler = shutil.which(rustc)
    if not compiler:
        raise FileNotFoundError(f"Cannot find Rust compiler {rustc!r}")
    compiler = os.path.abspath(compiler)
    with tempfile.TemporaryDirectory(prefix="specprobe-rust-") as tmp:
        work = Path(tmp).absolute()
        version = _run(work, [compiler, "--version"], "version check").decode().strip()
        if not version.startswith("rustc ") or len(version.splitlines()) != 1:
            raise RuntimeError("Expected one rustc version line")

        # Enter the module through a fresh name so private functions work too.
        entry = "__spec_probe_run"
        while entry.encode() in source:
            entry += "_"
        bridge = f"\npub(super) fn {entry}() {{ crate::collect(self::{function}); }}\n"
        (work / "subject.rs").write_bytes(source + bridge.encode())
        main = HARNESS + f"fn main() {{ subject::{entry}(); }}\n"
        (work / "main.rs").write_text(main, encoding="utf-8")
        binary = work / ("sample.exe" if os.name == "nt" else "sample")
        _run(work, [compiler, "--edition=2021", "-C", "overflow-checks=on",
                    "main.rs", "-o", binary], "compilation")
        table = _run(work, [binary], "execution")
        if len(table) != SIZE:
            raise RuntimeError(f"Expected {SIZE} output bytes, got {len(table)}")
        return table, version

"""Rust adapter tests. The compiler tests use only the trusted snippets below."""
import shutil
import subprocess
import unittest
from unittest.mock import patch

from discovery import rust


class RustAdapter(unittest.TestCase):
    def test_plain_identifier_required_before_invocation(self):
        for name in ("", "_", "unsafe", "ns::pick", "f); panic!(); //", "x\ny"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                rust.sample(b"", name, "missing-compiler")

    def test_missing_compiler(self):
        with self.assertRaises(FileNotFoundError):
            rust.sample(b"", "pick", "specprobe-nonexistent-rust-compiler")

    def test_timeout(self):
        with patch("discovery.rust.shutil.which", return_value="rustc"), \
             patch("discovery.rust.subprocess.run", side_effect=subprocess.TimeoutExpired([], 30)):
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                rust.sample(b"", "pick", "rustc")

    def test_truncated_or_extra_output(self):
        for size in (65535, 65537):
            with self.subTest(size=size), \
                 patch("discovery.rust.shutil.which", return_value="rustc"), \
                 patch("discovery.rust._run", side_effect=[b"rustc 1.0\n", b"", bytes(size)]):
                with self.assertRaisesRegex(RuntimeError, f"got {size}"):
                    rust.sample(b"", "pick", "rustc")


@unittest.skipUnless(shutil.which("rustc"), "Real Rust checks require rustc on PATH")
class CompiledRust(unittest.TestCase):
    def test_private_byte_function_with_helper_name_collision(self):
        source = b"fn __spec_probe_run(a:u8, b:u8)->u8 { a.saturating_sub(b) } // end"
        table, version = rust.sample(source, "__spec_probe_run", "rustc")
        self.assertTrue(version.startswith("rustc "))
        self.assertEqual(table, bytes(max(x - y, 0) for x in range(256) for y in range(256)))

    def test_boolean_function(self):
        source = b"pub fn lt(a:u8, b:u8)->bool { a < b }"
        table, _ = rust.sample(source, "lt", "rustc")
        self.assertEqual(table, bytes(x < y for x in range(256) for y in range(256)))

    def test_invalid_signature_and_unsafe_rejected(self):
        for source in (b"fn f(_:u8,_:u8)->u16 { 1 }",
                       b"fn f(_:u8,_:u16)->u8 { 1 }",
                       b"unsafe fn f(_:u8,_:u8)->u8 { 1 }"):
            with self.subTest(source=source), self.assertRaisesRegex(RuntimeError, "compilation"):
                rust.sample(source, "f", "rustc")

    def test_runtime_failure(self):
        with self.assertRaisesRegex(RuntimeError, "execution"):
            rust.sample(b"fn f(a:u8, b:u8)->u8 { a+b }", "f", "rustc")


if __name__ == "__main__":
    unittest.main()

"""Exercise the same command users run, from the source checkout."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUEST = "examples/sample-01.request.json"
DONE = "examples/sample-01.receipt.json"
BLOCKED = "examples/blocked/sample-01.receipt.json"


class CommandTests(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "nexiom_handoff", *args],
            cwd=ROOT, capture_output=True, text=True, timeout=10,
        )

    def test_require_completed(self):
        for args, expected in [([REQUEST], "pending"), ([REQUEST, BLOCKED], "blocked"),
                               ([REQUEST, DONE], "completed")]:
            with self.subTest(state=expected):
                normal = self.run_tool(*args)
                self.assertEqual(normal.returncode, 0, normal.stderr)
                self.assertEqual(normal.stdout.strip(), expected)
                strict = self.run_tool(*args, "--require-completed")
                self.assertEqual(strict.returncode, int(expected != "completed"), strict.stderr)

    def test_git_blob_from_bytes(self):
        good = self.run_tool(REQUEST, DONE, "--blob-file", "examples/samples.csv",
                             "--request-commit", "0123456789abcdef0123456789abcdef01234567")
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(good.stdout.strip(), "completed")
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / "samples.csv"
            changed.write_bytes(b"sample,value\nA,12\nB,19\n")
            bad = self.run_tool(REQUEST, DONE, "--blob-file", changed)
            self.assertEqual(bad.returncode, 2)
            self.assertIn("blob_sha", bad.stderr)

    def test_evidence_is_never_silently_skipped(self):
        for args in ([REQUEST, "--request-commit", "a" * 40],
                     [REQUEST, BLOCKED, "--blob-sha", "b" * 40],
                     [REQUEST, DONE, "--request-commit", "c" * 40]):
            with self.subTest(args=args):
                self.assertEqual(self.run_tool(*args).returncode, 2)

    def test_invalid_receipt_is_not_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            for invalid in (None, b"null", b"[", b"\xff", b'{"a": 1, "a": 2}', b'{"a":NaN}'):
                with self.subTest(invalid=invalid):
                    if invalid is not None:
                        path.write_bytes(invalid)
                    result = self.run_tool(REQUEST, path)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()

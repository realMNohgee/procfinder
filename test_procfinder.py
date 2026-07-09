#!/usr/bin/env python3
"""Tests for procfinder."""

import json
import os
import sys
import subprocess
import time
import unittest


class TestProcFinderCLI(unittest.TestCase):
    """Test the procfinder CLI tool."""

    def _run(self, *args):
        script = os.path.join(os.path.dirname(__file__), "procfinder.py")
        result = subprocess.run(
            [sys.executable, script] + list(args),
            capture_output=True, text=True
        )
        return result

    def test_find_by_name(self):
        """Find the current python process by name."""
        result = self._run("find", "--name", "python", "--format", "text")
        # Should find at least this python process
        self.assertEqual(result.returncode, 0)
        self.assertIn("PID:", result.stdout)
        self.assertIn("CMD:", result.stdout)

    def test_find_by_name_json(self):
        result = self._run("find", "--name", "python", "--format", "json")
        self.assertEqual(result.returncode, 0)
        out = json.loads(result.stdout)
        self.assertIn("processes", out)
        self.assertGreater(len(out["processes"]), 0)
        proc = out["processes"][0]
        self.assertIn("pid", proc)
        self.assertIn("command", proc)
        self.assertIn("cpu", proc)
        self.assertIn("mem", proc)

    def test_find_by_nonexistent_name(self):
        result = self._run("find", "--name", "zzz_nonexistent_xyz_123", "--format", "text")
        self.assertEqual(result.returncode, 1)
        self.assertIn("No matching", result.stdout)

    def test_find_by_pid(self):
        """Find ourselves by PID."""
        pid = os.getpid()
        result = self._run("find", "--pid", str(pid), "--format", "text")
        self.assertEqual(result.returncode, 0)
        self.assertIn(f"PID: {pid}", result.stdout)

    def test_find_by_pid_json(self):
        pid = os.getpid()
        result = self._run("find", "--pid", str(pid), "--format", "json")
        out = json.loads(result.stdout)
        self.assertEqual(len(out["processes"]), 1)
        self.assertEqual(out["processes"][0]["pid"], pid)

    def test_find_by_nonexistent_pid(self):
        result = self._run("find", "--pid", "99999", "--format", "text")
        self.assertEqual(result.returncode, 1)

    def test_list(self):
        result = self._run("list", "--format", "text")
        self.assertEqual(result.returncode, 0)
        self.assertIn("PID:", result.stdout)
        self.assertIn("CMD:", result.stdout)

    def test_list_json(self):
        result = self._run("list", "--format", "json")
        self.assertEqual(result.returncode, 0)
        out = json.loads(result.stdout)
        self.assertIn("processes", out)
        self.assertGreater(len(out["processes"]), 0)

    def test_kill_by_nonexistent_name(self):
        result = self._run("kill", "--name", "zzz_nonexistent_xyz_123", "--format", "text")
        self.assertEqual(result.returncode, 1)
        self.assertIn("No target", result.stderr)

    def test_kill_by_nonexistent_pid(self):
        # This should fail with ProcessLookupError but return non-zero
        result = self._run("kill", "--pid", "99999", "--signal", "TERM", "--format", "text")
        # 99999 probably doesn't exist, so kill will fail
        self.assertNotEqual(result.returncode, 0)

    def test_find_has_ppid(self):
        pid = os.getpid()
        result = self._run("find", "--pid", str(pid), "--format", "json")
        out = json.loads(result.stdout)
        self.assertIn("ppid", out["processes"][0])
        self.assertIsNotNone(out["processes"][0]["ppid"])

    def test_list_has_ppid_and_uptime(self):
        result = self._run("list", "--format", "json")
        out = json.loads(result.stdout)
        first = out["processes"][0]
        self.assertIn("ppid", first)
        self.assertIn("uptime", first)

    def test_find_mutually_exclusive(self):
        """Test that we can't specify both --name and --pid."""
        result = self._run("find", "--name", "python", "--pid", "1")
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()

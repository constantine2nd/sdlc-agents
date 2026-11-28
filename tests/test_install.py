"""Tests for install.sh (spec: docs/specs/tidy-history.md). Run: python3 -m unittest discover -s tests"""
import os
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALL = os.path.join(ROOT, "install.sh")


class Install(unittest.TestCase):
    def install(self, claude_dir, home):
        env = dict(os.environ, CLAUDE_CONFIG_DIR=claude_dir, HOME=home)
        out = subprocess.run(["bash", INSTALL], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out

    def test_links_bin_scripts(self):  # Covers: R22
        with tempfile.TemporaryDirectory() as tmp:
            claude_dir = os.path.join(tmp, "claude")
            home = os.path.join(tmp, "home")
            os.makedirs(home)
            self.install(claude_dir, home)
            for name in ("git-fold-fixups", "pipeline-runs"):
                link = os.path.join(claude_dir, "bin", name)
                self.assertTrue(os.path.islink(link), f"{link} is not a symlink")
                self.assertEqual(os.path.realpath(link), os.path.realpath(os.path.join(ROOT, "bin", name)))
            again = self.install(claude_dir, home)
            self.assertIn("  ok       bin/git-fold-fixups", again.stdout.splitlines())
            self.assertIn("  ok       bin/pipeline-runs", again.stdout.splitlines())
            self.assertEqual(os.listdir(home), [])  # nothing outside CLAUDE_CONFIG_DIR


if __name__ == "__main__":
    unittest.main()

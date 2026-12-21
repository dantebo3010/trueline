from contextlib import redirect_stderr
import io
from pathlib import Path
import tempfile
import unittest

from trueline_gate.ingest import ingest


class SkippedDirectoriesTest(unittest.TestCase):
    def test_hidden_and_symlinked_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "notes"
            vault.mkdir()
            (vault / "a.md").write_text("visible")
            (vault / ".git").mkdir()
            (vault / ".journal").mkdir()
            (vault / ".journal/b.md").write_text("hidden")
            errors = io.StringIO()
            with redirect_stderr(errors):
                summary = ingest(vault, Path(tmp) / "out")
            self.assertEqual(summary["documents"], 1)
            self.assertIn(".journal", errors.getvalue())
            self.assertNotIn(".git", errors.getvalue())
            try:
                (vault / "linked").symlink_to(vault, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks unavailable")
            with redirect_stderr(errors):
                summary = ingest(vault, Path(tmp) / "out")
            self.assertEqual(summary["documents"], 1)
            self.assertIn("symlinked", errors.getvalue())
            self.assertIn("linked", errors.getvalue())

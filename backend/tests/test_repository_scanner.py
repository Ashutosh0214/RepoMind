import tempfile
import unittest
from pathlib import Path

from app.analyzers.repository_scanner import RepositoryScanner


class RepositoryScannerTests(unittest.TestCase):
    def test_valid_repository_scanning(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("print('hello')")
            (root / "README.md").write_text("RepoMind")

            summary = RepositoryScanner(root).scan()

            self.assertEqual(summary["total_files"], 2)
            self.assertEqual(summary["total_directories"], 1)
            self.assertIn("src/main.py", summary["source_files"])

    def test_missing_directory(self):
        with self.assertRaises(FileNotFoundError):
            RepositoryScanner("path-that-does-not-exist")

    def test_ignored_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            (root / ".git" / "config").write_text("ignored")
            (root / "node_modules").mkdir()
            (root / "node_modules" / "package.js").write_text("ignored")
            (root / "app.py").write_text("included")

            summary = RepositoryScanner(root).scan()

            self.assertEqual(summary["total_files"], 1)
            self.assertEqual(summary["total_directories"], 0)
            self.assertEqual(summary["source_files"], ["app.py"])

    def test_language_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.py").write_text("")
            (root / "app.ts").write_text("")
            (root / "styles.css").write_text("")

            summary = RepositoryScanner(root).scan()

            self.assertEqual(
                summary["language_distribution"],
                {"CSS": 1, "Python": 1, "TypeScript": 1},
            )


if __name__ == "__main__":
    unittest.main()

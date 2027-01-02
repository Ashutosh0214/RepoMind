import tempfile
import unittest
from pathlib import Path

from app.analyzers.dependency_analyzer import DependencyAnalyzer


class DependencyAnalyzerTests(unittest.TestCase):
    def make_repo(self, files: dict[str, str]) -> tempfile.TemporaryDirectory:
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        root = Path(temporary_directory.name)
        for name, source in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
        return temporary_directory

    def analyze(self, files: dict[str, str]):
        temporary_directory = self.make_repo(files)
        return DependencyAnalyzer(temporary_directory.name).analyze()

    def test_basic_internal_import(self):
        result = self.analyze({"main.py": "import utils\n", "utils.py": ""})
        self.assertEqual(result["total_internal_dependencies"], 1)

    def test_multiple_internal_dependencies(self):
        result = self.analyze({"main.py": "import one\nfrom two import value\n", "one.py": "", "two.py": ""})
        self.assertEqual(result["total_internal_dependencies"], 2)

    def test_relative_imports(self):
        result = self.analyze({"pkg/__init__.py": "", "pkg/main.py": "from .utils import helper\n", "pkg/utils.py": ""})
        self.assertEqual(result["total_internal_dependencies"], 1)

    def test_parent_relative_import(self):
        result = self.analyze({"pkg/__init__.py": "", "pkg/base.py": "", "pkg/sub/__init__.py": "", "pkg/sub/main.py": "from ..base import value\n"})
        self.assertEqual(result["total_internal_dependencies"], 1)

    def test_standard_library_import(self):
        result = self.analyze({"main.py": "import pathlib\nfrom typing import Any\n"})
        self.assertEqual(result["total_standard_library_imports"], 2)

    def test_third_party_import(self):
        result = self.analyze({"main.py": "import fastapi\n"})
        self.assertEqual(result["total_third_party_imports"], 1)

    def test_duplicate_dependency_handling(self):
        result = self.analyze({"main.py": "import utils\nimport utils\n", "utils.py": ""})
        self.assertEqual(result["total_internal_dependencies"], 1)

    def test_circular_dependency_detection(self):
        result = self.analyze({"one.py": "import two\n", "two.py": "import one\n"})
        self.assertEqual(len(result["circular_dependencies"]), 1)

    def test_empty_repository(self):
        result = self.analyze({})
        self.assertEqual(result["total_python_files"], 0)

    def test_missing_repository(self):
        with self.assertRaises(FileNotFoundError):
            DependencyAnalyzer("missing-repository")

    def test_invalid_python_syntax(self):
        result = self.analyze({"bad.py": "def broken(:\n", "good.py": "import os\n"})
        self.assertEqual(len(result["file_errors"]), 1)
        self.assertEqual(result["total_python_files"], 2)

    def test_unresolved_import(self):
        result = self.analyze({"main.py": "import package_that_does_not_exist\n"})
        self.assertEqual(result["total_unresolved_imports"], 1)


if __name__ == "__main__":
    unittest.main()

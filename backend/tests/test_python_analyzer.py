import tempfile
import unittest
from pathlib import Path

from app.analyzers.python_analyzer import PythonAnalyzer


class PythonAnalyzerTests(unittest.TestCase):
    def analyze(self, source: str, name: str = "sample.py"):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        path = Path(temporary_directory.name) / name
        path.write_text(source, encoding="utf-8")
        return PythonAnalyzer(temporary_directory.name).analyze_file(path)

    def test_import_extraction(self):
        result = self.analyze("import os, sys as system\nfrom pathlib import Path as P\n")
        self.assertEqual(result["total_imports"], 3)
        self.assertEqual(result["imports"][0]["module"], "os")
        self.assertEqual(result["imports"][2]["name"], "Path")

    def test_class_extraction(self):
        result = self.analyze("class Example:\n    pass\n")
        self.assertEqual(result["total_classes"], 1)
        self.assertEqual(result["classes"][0]["name"], "Example")

    def test_function_extraction(self):
        result = self.analyze("def greet(name):\n    return name\n")
        self.assertEqual(result["total_functions"], 1)
        self.assertEqual(result["functions"][0]["name"], "greet")

    def test_method_extraction(self):
        result = self.analyze("class Example:\n    def run(self):\n        return True\n")
        self.assertEqual(result["total_methods"], 1)
        self.assertEqual(result["methods"][0]["name"], "run")

    def test_line_number_extraction(self):
        result = self.analyze("\n\nclass Example:\n    def run(self):\n        return True\n")
        self.assertEqual(result["classes"][0]["line_start"], 3)
        self.assertEqual(result["classes"][0]["line_end"], 5)
        self.assertEqual(result["methods"][0]["line_start"], 4)
        self.assertEqual(result["methods"][0]["line_end"], 5)

    def test_empty_source_file(self):
        result = self.analyze("")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["total_classes"], 0)
        self.assertEqual(result["total_functions"], 0)

    def test_invalid_python_syntax(self):
        result = self.analyze("def broken(:\n")
        self.assertEqual(result["status"], "error")
        self.assertIn("Invalid Python syntax", result["error"])

    def test_nested_functions(self):
        result = self.analyze(
            "def outer():\n    def inner():\n        return 1\n    return inner\n"
        )
        self.assertEqual(result["total_functions"], 2)
        self.assertEqual({item["name"] for item in result["functions"]}, {"outer", "inner"})


if __name__ == "__main__":
    unittest.main()

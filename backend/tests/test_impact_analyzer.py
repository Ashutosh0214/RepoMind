import tempfile
import unittest
from pathlib import Path

from app.analyzers.impact_analyzer import ImpactAnalyzer


class ImpactAnalyzerTests(unittest.TestCase):
    def analyze(self, files: dict[str, str], modified: str):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for name, source in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
        return ImpactAnalyzer(root, modified).analyze()

    def test_no_affected_files(self):
        result = self.analyze({"changed.py": "", "other.py": ""}, "changed.py")
        self.assertEqual(result["total_affected_files"], 0)

    def test_one_directly_affected_file(self):
        result = self.analyze({"changed.py": "", "consumer.py": "import changed\n"}, "changed.py")
        self.assertEqual([x["file_path"] for x in result["directly_affected_files"]], ["consumer.py"])

    def test_multiple_directly_affected_files(self):
        result = self.analyze({"changed.py": "", "one.py": "import changed\n", "two.py": "import changed\n"}, "changed.py")
        self.assertEqual(result["impact_summary"]["direct_count"], 2)

    def test_indirect_impact_detection(self):
        result = self.analyze({"changed.py": "", "middle.py": "import changed\n", "top.py": "import middle\n"}, "changed.py")
        self.assertEqual([x["file_path"] for x in result["indirectly_affected_files"]], ["top.py"])

    def test_multilevel_dependency_chain(self):
        result = self.analyze({"changed.py": "", "one.py": "import changed\n", "two.py": "import one\n", "three.py": "import two\n"}, "changed.py")
        self.assertEqual(result["maximum_dependency_distance"], 3)

    def test_dependency_path_generation(self):
        result = self.analyze({"changed.py": "", "consumer.py": "import changed\n", "top.py": "import consumer\n"}, "changed.py")
        paths = {item["file_path"]: item["path"] for item in result["dependency_paths"]}
        self.assertEqual(paths["top.py"], ["changed.py", "consumer.py", "top.py"])

    def test_dependency_distance(self):
        result = self.analyze({"changed.py": "", "consumer.py": "import changed\n"}, "changed.py")
        self.assertEqual(result["directly_affected_files"][0]["dependency_distance"], 1)

    def test_duplicate_impact_prevention(self):
        result = self.analyze({"changed.py": "", "consumer.py": "import changed\nimport changed\n"}, "changed.py")
        self.assertEqual(result["total_affected_files"], 1)

    def test_circular_dependency_handling(self):
        result = self.analyze({"changed.py": "", "one.py": "import changed\nimport two\n", "two.py": "import one\n"}, "changed.py")
        self.assertEqual(result["total_affected_files"], 2)

    def test_modified_file_not_found(self):
        result = self.analyze({"present.py": ""}, "missing.py")
        self.assertFalse(result["modified_file_in_graph"])
        self.assertTrue(result["analysis_errors"])

    def test_empty_repository(self):
        result = self.analyze({}, "missing.py")
        self.assertEqual(result["total_affected_files"], 0)

    def test_test_file_recommendations(self):
        result = self.analyze({"changed.py": "", "tests/test_changed.py": "import changed\n", "consumer.py": "import changed\n"}, "changed.py")
        self.assertEqual(result["recommended_test_files"], ["tests/test_changed.py"])

    def test_invalid_file_handling(self):
        result = self.analyze({"changed.py": "", "bad.py": "def broken(:\n", "consumer.py": "import changed\n"}, "changed.py")
        self.assertEqual(result["total_affected_files"], 1)
        self.assertTrue(result["analysis_errors"])


if __name__ == "__main__":
    unittest.main()

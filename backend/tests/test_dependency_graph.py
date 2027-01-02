import tempfile
import unittest
from pathlib import Path

from app.graph.dependency_graph import DependencyGraph


class DependencyGraphTests(unittest.TestCase):
    def make_graph(self, files: dict[str, str]) -> dict:
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        root = Path(temporary_directory.name)
        for name, source in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
        return DependencyGraph(root).generate()

    def test_basic_graph_generation(self):
        result = self.make_graph({"main.py": "import utils\n", "utils.py": ""})
        self.assertEqual(result["total_nodes"], 2)
        self.assertEqual(result["total_edges"], 1)

    def test_correct_node_creation(self):
        result = self.make_graph({"pkg/__init__.py": "", "pkg/main.py": ""})
        nodes = {node["id"]: node for node in result["nodes"]}
        self.assertEqual(set(nodes), {"pkg/__init__.py", "pkg/main.py"})
        self.assertEqual(nodes["pkg/main.py"]["file_name"], "main.py")

    def test_correct_edge_creation(self):
        result = self.make_graph({"main.py": "from utils import helper\n", "utils.py": ""})
        self.assertEqual(result["edges"], [{
            "source": "main.py", "target": "utils.py",
            "imported_module": "utils.helper", "dependency_type": "from_import",
        }])

    def test_multiple_dependencies(self):
        result = self.make_graph({"main.py": "import one\nimport two\n", "one.py": "", "two.py": ""})
        self.assertEqual(result["total_edges"], 2)

    def test_files_with_no_dependencies(self):
        result = self.make_graph({"main.py": "", "utils.py": ""})
        self.assertEqual(result["files_with_no_outgoing_dependencies"], ["main.py", "utils.py"])

    def test_files_with_no_incoming_dependencies(self):
        result = self.make_graph({"main.py": "import utils\n", "utils.py": ""})
        self.assertEqual(result["files_with_no_incoming_dependencies"], ["main.py"])

    def test_incoming_dependency_counts(self):
        result = self.make_graph({"one.py": "import shared\n", "two.py": "import shared\n", "shared.py": ""})
        shared = next(node for node in result["nodes"] if node["file_path"] == "shared.py")
        self.assertEqual(shared["incoming_dependencies"], 2)

    def test_outgoing_dependency_counts(self):
        result = self.make_graph({"main.py": "import one\nimport two\n", "one.py": "", "two.py": ""})
        main = next(node for node in result["nodes"] if node["file_path"] == "main.py")
        self.assertEqual(main["outgoing_dependencies"], 2)

    def test_duplicate_edge_prevention(self):
        result = self.make_graph({"main.py": "import utils\nimport utils\n", "utils.py": ""})
        self.assertEqual(result["total_edges"], 1)

    def test_circular_dependency_representation(self):
        result = self.make_graph({"one.py": "import two\n", "two.py": "import one\n"})
        self.assertEqual(result["circular_dependencies"], [["one.py", "two.py"]])

    def test_empty_repository(self):
        result = self.make_graph({})
        self.assertEqual(result["total_nodes"], 0)
        self.assertEqual(result["total_edges"], 0)

    def test_missing_repository(self):
        with self.assertRaises(FileNotFoundError):
            DependencyGraph("missing-repository").generate()

    def test_adjacency_list_generation(self):
        result = self.make_graph({"main.py": "import utils\n", "utils.py": ""})
        self.assertEqual(result["adjacency_list"], {"main.py": ["utils.py"], "utils.py": []})


if __name__ == "__main__":
    unittest.main()

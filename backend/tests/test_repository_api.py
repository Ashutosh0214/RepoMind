import tempfile
import unittest
from asyncio import run
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError

from app.api.repository import (
    ImpactAnalysisRequest,
    RepositoryScanRequest,
    dependency_graph,
    impact_analysis,
    scan_repository,
)


class RepositoryApiTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)

    def tearDown(self):
        self.directory.cleanup()

    def write(self, name: str, source: str = "") -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")

    def test_successful_repository_scan(self):
        self.write("main.py")
        response = run(scan_repository(RepositoryScanRequest(path=str(self.root))))
        self.assertIn("source_files", response)

    def test_missing_repository_path(self):
        with self.assertRaises(HTTPException) as context:
            run(scan_repository(RepositoryScanRequest(path=str(self.root / "missing"))))
        self.assertEqual(context.exception.status_code, 404)

    def test_successful_dependency_graph(self):
        self.write("main.py", "import utils\n")
        self.write("utils.py")
        response = run(dependency_graph(RepositoryScanRequest(path=str(self.root))))
        self.assertEqual(response["total_edges"], 1)
        self.assertIn("adjacency_list", response)

    def test_empty_repository(self):
        response = run(dependency_graph(RepositoryScanRequest(path=str(self.root))))
        self.assertEqual(response["total_nodes"], 0)

    def test_successful_impact_analysis(self):
        self.write("changed.py")
        self.write("consumer.py", "import changed\n")
        response = run(impact_analysis(ImpactAnalysisRequest(path=str(self.root), modified_file="changed.py")))
        self.assertEqual(response["total_affected_files"], 1)

    def test_missing_modified_file(self):
        with self.assertRaises(HTTPException) as context:
            run(impact_analysis(ImpactAnalysisRequest(path=str(self.root), modified_file="missing.py")))
        self.assertEqual(context.exception.status_code, 404)

    def test_invalid_request_data(self):
        with self.assertRaises(ValidationError):
            RepositoryScanRequest(path="")
        with self.assertRaises(ValidationError):
            ImpactAnalysisRequest(path=str(self.root))

    def test_response_structure(self):
        self.write("changed.py")
        response = run(impact_analysis(ImpactAnalysisRequest(path=str(self.root), modified_file="changed.py")))
        self.assertEqual(
            set(response),
            {
                "repository_root", "modified_file", "modified_file_in_graph",
                "total_affected_files", "directly_affected_files",
                "indirectly_affected_files", "dependency_paths",
                "maximum_dependency_distance", "impact_summary",
                "recommended_test_files", "analysis_errors",
            },
        )


if __name__ == "__main__":
    unittest.main()

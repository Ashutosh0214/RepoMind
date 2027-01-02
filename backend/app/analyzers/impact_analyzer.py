"""Change impact analysis over the repository dependency graph."""

from collections import deque
from pathlib import Path
from typing import Any

from app.graph.dependency_graph import DependencyGraph


class ImpactAnalyzer:
    """Find files that directly or transitively depend on a modified file."""

    def __init__(self, repository_path: str | Path, modified_file: str | Path) -> None:
        self.repository_path = Path(repository_path).expanduser()
        self.modified_file = Path(modified_file).expanduser()

    def analyze(self) -> dict[str, Any]:
        """Return an impact report using reverse traversal of graph edges."""
        try:
            graph = DependencyGraph(self.repository_path).generate()
        except (FileNotFoundError, NotADirectoryError, OSError) as exc:
            return self._empty_report(str(exc))

        modified = self._relative_modified_path()
        node_paths = {node["file_path"] for node in graph["nodes"]}
        report: dict[str, Any] = {
            "repository_root": graph["repository_root"],
            "modified_file": modified,
            "modified_file_in_graph": modified in node_paths,
            "total_affected_files": 0,
            "directly_affected_files": [],
            "indirectly_affected_files": [],
            "dependency_paths": [],
            "maximum_dependency_distance": 0,
            "impact_summary": {
                "direct_count": 0,
                "indirect_count": 0,
                "recommended_test_files": 0,
            },
            "recommended_test_files": [],
            "analysis_errors": list(graph["graph_analysis_errors"]),
        }
        if modified not in node_paths:
            report["analysis_errors"].append(
                {"file_path": modified, "error": "Modified file is not present in the dependency graph"}
            )
            return report

        reverse: dict[str, list[dict[str, str]]] = {}
        for edge in graph["edges"]:
            reverse.setdefault(edge["target"], []).append(edge)
        for edges in reverse.values():
            edges.sort(key=lambda edge: edge["source"])

        # Queue entries are (current dependency, distance, path, edge path).
        queue = deque([(modified, 0, [modified], [])])
        visited: dict[str, int] = {modified: 0}
        records: dict[str, dict[str, Any]] = {}
        while queue:
            current, distance, path, edge_path = queue.popleft()
            for edge in reverse.get(current, []):
                dependent = edge["source"]
                next_distance = distance + 1
                next_path = path + [dependent]
                next_edge_path = edge_path + [edge]
                if dependent in visited and visited[dependent] <= next_distance:
                    continue
                visited[dependent] = next_distance
                record = {
                    "file_path": dependent,
                    "impact_level": "direct" if next_distance == 1 else "indirect",
                    "dependency_distance": next_distance,
                    "dependency_path": next_path,
                    "dependency_relationship": edge,
                    "explanation": (
                        "Directly imports the modified file."
                        if next_distance == 1
                        else "Depends on a file affected by the modified file."
                    ),
                }
                records[dependent] = record
                queue.append((dependent, next_distance, next_path, next_edge_path))

        affected = sorted(records.values(), key=lambda item: (item["dependency_distance"], item["file_path"]))
        direct = [item for item in affected if item["impact_level"] == "direct"]
        indirect = [item for item in affected if item["impact_level"] == "indirect"]
        paths = [
            {"file_path": item["file_path"], "path": item["dependency_path"], "distance": item["dependency_distance"]}
            for item in affected
        ]
        tests = [item["file_path"] for item in affected if self._is_test_file(item["file_path"])]
        report.update({
            "total_affected_files": len(affected),
            "directly_affected_files": direct,
            "indirectly_affected_files": indirect,
            "dependency_paths": paths,
            "maximum_dependency_distance": max((item["dependency_distance"] for item in affected), default=0),
            "recommended_test_files": tests,
        })
        report["impact_summary"] = {
            "direct_count": len(direct),
            "indirect_count": len(indirect),
            "recommended_test_files": len(tests),
        }
        return report

    def _relative_modified_path(self) -> str:
        candidate = self.modified_file
        if not candidate.is_absolute():
            candidate = self.repository_path / candidate
        try:
            return candidate.resolve().relative_to(self.repository_path.resolve()).as_posix()
        except ValueError:
            return candidate.as_posix()

    @staticmethod
    def _is_test_file(file_path: str) -> bool:
        path = Path(file_path)
        return "tests" in path.parts or path.name.startswith("test_") or path.name.endswith("_test.py")

    def _empty_report(self, error: str) -> dict[str, Any]:
        return {
            "repository_root": self.repository_path.resolve().as_posix(),
            "modified_file": self._relative_modified_path(),
            "modified_file_in_graph": False,
            "total_affected_files": 0,
            "directly_affected_files": [],
            "indirectly_affected_files": [],
            "dependency_paths": [],
            "maximum_dependency_distance": 0,
            "impact_summary": {"direct_count": 0, "indirect_count": 0, "recommended_test_files": 0},
            "recommended_test_files": [],
            "analysis_errors": [{"error": error}],
        }

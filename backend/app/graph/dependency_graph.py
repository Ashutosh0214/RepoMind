"""Graph representation built from the repository dependency analyzer."""

from pathlib import Path
from typing import Any

from app.analyzers.dependency_analyzer import DependencyAnalyzer


class DependencyGraph:
    """Build a directed file dependency graph from a Python repository."""

    def __init__(self, repository_path: str | Path) -> None:
        self.repository_path = Path(repository_path).expanduser()

    def generate(self) -> dict[str, Any]:
        """Return nodes, edges, adjacency data, and graph-level analysis."""
        analysis = DependencyAnalyzer(self.repository_path).analyze()
        nodes = {
            file_info["file_path"]: {
                "id": file_info["file_path"],
                "file_path": file_info["file_path"],
                "file_name": Path(file_info["file_path"]).name,
                "incoming_dependencies": 0,
                "outgoing_dependencies": 0,
            }
            for file_info in analysis["files"]
        }

        edges: list[dict[str, str]] = []
        seen_edges: set[tuple[str, str, str, str]] = set()
        for relationship in analysis["internal_dependencies"]:
            key = (
                relationship["source_file"],
                relationship["target_file"],
                relationship["imported_module"],
                relationship["import_type"],
            )
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edge = {
                "source": relationship["source_file"],
                "target": relationship["target_file"],
                "imported_module": relationship["imported_module"],
                "dependency_type": relationship["import_type"],
            }
            edges.append(edge)
            nodes[edge["source"]]["outgoing_dependencies"] += 1
            nodes[edge["target"]]["incoming_dependencies"] += 1

        adjacency_list = {node_id: [] for node_id in nodes}
        for edge in edges:
            adjacency_list[edge["source"]].append(edge["target"])
        for targets in adjacency_list.values():
            targets.sort()

        node_list = [nodes[node_id] for node_id in sorted(nodes)]
        return {
            "repository_root": analysis["repository_root"],
            "total_nodes": len(node_list),
            "total_edges": len(edges),
            "nodes": node_list,
            "edges": edges,
            "adjacency_list": adjacency_list,
            "files_with_no_outgoing_dependencies": sorted(
                node["file_path"] for node in node_list if node["outgoing_dependencies"] == 0
            ),
            "files_with_no_incoming_dependencies": sorted(
                node["file_path"] for node in node_list if node["incoming_dependencies"] == 0
            ),
            "circular_dependencies": analysis["circular_dependencies"],
            "graph_analysis_errors": analysis["file_errors"],
        }

    # A descriptive alias for callers that prefer an explicit graph-building name.
    build_graph = generate

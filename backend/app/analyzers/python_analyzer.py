"""AST-based analysis of individual Python source files."""

import ast
from pathlib import Path
from typing import Any


class PythonAnalyzer:
    """Extract imports, classes, functions, methods, and source locations."""

    def __init__(self, repository_path: str | Path | None = None) -> None:
        self.repository_path = Path(repository_path).expanduser() if repository_path else None

    def analyze_file(self, source_file: str | Path) -> dict[str, Any]:
        """Analyze a Python file without allowing one bad file to stop a scan."""
        file_path = Path(source_file).expanduser()
        result = self._empty_result(file_path)

        if not file_path.exists():
            return self._error_result(result, f"Source file does not exist: {file_path}")
        if not file_path.is_file():
            return self._error_result(result, f"Source path is not a file: {file_path}")

        try:
            source = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return self._error_result(result, f"Unable to read source file: {exc}")

        try:
            tree = ast.parse(source, filename=str(file_path))
        except SyntaxError as exc:
            return self._error_result(
                result,
                f"Invalid Python syntax at line {exc.lineno}: {exc.msg}",
            )

        self._collect_nodes(tree, result)
        result["status"] = "ok"
        return result

    def _empty_result(self, file_path: Path) -> dict[str, Any]:
        return {
            "file_path": self._relative_path(file_path),
            "status": "ok",
            "error": None,
            "total_imports": 0,
            "imports": [],
            "classes": [],
            "functions": [],
            "methods": [],
            "total_classes": 0,
            "total_functions": 0,
            "total_methods": 0,
        }

    def _relative_path(self, file_path: Path) -> str:
        if self.repository_path:
            try:
                return file_path.resolve().relative_to(self.repository_path.resolve()).as_posix()
            except ValueError:
                pass
        return file_path.as_posix()

    @staticmethod
    def _error_result(result: dict[str, Any], message: str) -> dict[str, Any]:
        result["status"] = "error"
        result["error"] = message
        return result

    def _collect_nodes(self, tree: ast.AST, result: dict[str, Any]) -> None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    result["imports"].append(
                        {
                            "type": "import",
                            "module": alias.name,
                            "name": None,
                            "alias": alias.asname,
                            "line_start": node.lineno,
                            "line_end": getattr(node, "end_lineno", node.lineno),
                        }
                    )
            elif isinstance(node, ast.ImportFrom):
                module = "." * node.level + (node.module or "")
                for alias in node.names:
                    result["imports"].append(
                        {
                            "type": "from_import",
                            "module": module,
                            "name": alias.name,
                            "alias": alias.asname,
                            "line_start": node.lineno,
                            "line_end": getattr(node, "end_lineno", node.lineno),
                        }
                    )
            elif isinstance(node, ast.ClassDef):
                result["classes"].append(
                    self._location(node, node.name)
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                detail = self._location(node, node.name)
                detail["async"] = isinstance(node, ast.AsyncFunctionDef)
                if self._is_method(node, tree):
                    result["methods"].append(detail)
                else:
                    result["functions"].append(detail)

        result["imports"].sort(key=lambda item: (item["line_start"], item["module"]))
        for key in ("classes", "functions", "methods"):
            result[key].sort(key=lambda item: (item["line_start"], item["name"]))
        result["total_imports"] = len(result["imports"])
        result["total_classes"] = len(result["classes"])
        result["total_functions"] = len(result["functions"])
        result["total_methods"] = len(result["methods"])

    @staticmethod
    def _location(node: ast.AST, name: str) -> dict[str, Any]:
        return {
            "name": name,
            "line_start": node.lineno,
            "line_end": getattr(node, "end_lineno", node.lineno),
        }

    @staticmethod
    def _is_method(node: ast.AST, tree: ast.AST) -> bool:
        """Identify functions directly or indirectly nested in a class."""
        parents: dict[ast.AST, ast.AST] = {}
        for parent in ast.walk(tree):
            for child in ast.iter_child_nodes(parent):
                parents[child] = parent
        current = parents.get(node)
        while current is not None:
            if isinstance(current, ast.ClassDef):
                return True
            current = parents.get(current)
        return False

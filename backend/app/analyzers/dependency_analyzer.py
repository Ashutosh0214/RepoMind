"""Dependency analysis for Python files in a local repository."""

import sys
from pathlib import Path
from typing import Any

from app.analyzers.python_analyzer import PythonAnalyzer


class DependencyAnalyzer:
    """Resolve Python imports to repository files and classify external imports."""

    IGNORED_DIRECTORIES = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".idea"}

    def __init__(self, repository_path: str | Path) -> None:
        self.repository_path = Path(repository_path).expanduser()
        if not self.repository_path.exists():
            raise FileNotFoundError(f"Repository directory does not exist: {self.repository_path}")
        if not self.repository_path.is_dir():
            raise NotADirectoryError(f"Repository path is not a directory: {self.repository_path}")
        self._module_files: dict[str, Path] = {}
        self._python_files: list[Path] = []
        self._build_module_index()

    def analyze(self) -> dict[str, Any]:
        """Analyze every Python file and return a JSON-friendly repository report."""
        per_file: list[dict[str, Any]] = []
        relationships: dict[tuple[str, str, str, str], dict[str, str]] = {}
        counts = {"internal": 0, "standard_library": 0, "third_party": 0, "unresolved": 0}

        for file_path in self._python_files:
            relative_source = self._relative(file_path)
            python_result = PythonAnalyzer(self.repository_path).analyze_file(file_path)
            file_result: dict[str, Any] = {
                "file_path": relative_source,
                "status": python_result["status"],
                "error": python_result["error"],
                "dependencies": [],
            }
            if python_result["status"] == "error":
                per_file.append(file_result)
                continue

            for item in python_result["imports"]:
                module = self._full_import_name(item)
                target = self._resolve_import(file_path, item)
                classification = self._classify(module, target)
                file_result["dependencies"].append(
                    {
                        "imported_module": module,
                        "import_type": item["type"],
                        "classification": classification,
                        "target_file": self._relative(target) if target else None,
                    }
                )
                counts[classification] += 1
                if classification == "internal" and target:
                    key = (relative_source, self._relative(target), module, item["type"])
                    relationships[key] = {
                        "source_file": relative_source,
                        "target_file": self._relative(target),
                        "imported_module": module,
                        "import_type": item["type"],
                    }
            per_file.append(file_result)

        internal = list(relationships.values())
        return {
            "repository_root": self.repository_path.resolve().as_posix(),
            "total_python_files": len(self._python_files),
            "total_internal_dependencies": len(internal),
            "total_standard_library_imports": counts["standard_library"],
            "total_third_party_imports": counts["third_party"],
            "total_unresolved_imports": counts["unresolved"],
            "files": per_file,
            "internal_dependencies": internal,
            "circular_dependencies": self._find_cycles(internal),
            "file_errors": [
                {"file_path": item["file_path"], "error": item["error"]}
                for item in per_file if item["status"] == "error"
            ],
        }

    def _build_module_index(self) -> None:
        for path in self.repository_path.rglob("*.py"):
            if any(part in self.IGNORED_DIRECTORIES for part in path.relative_to(self.repository_path).parts):
                continue
            self._python_files.append(path)
            relative = path.relative_to(self.repository_path).with_suffix("")
            parts = list(relative.parts)
            if parts[-1] == "__init__":
                parts.pop()
            self._module_files[".".join(parts)] = path
        self._python_files.sort()

    def _relative(self, path: Path) -> str:
        return path.relative_to(self.repository_path).as_posix()

    @staticmethod
    def _full_import_name(item: dict[str, Any]) -> str:
        if item["type"] == "import":
            return item["module"]
        return f"{item['module']}.{item['name']}".strip(".")

    def _resolve_import(self, source: Path, item: dict[str, Any]) -> Path | None:
        module = item["module"]
        if item["type"] == "from_import":
            if module.startswith("."):
                source_module = self._module_name(source)
                package_parts = source_module.split(".")[:-1] if source.name != "__init__.py" else source_module.split(".")
                level = len(module) - len(module.lstrip("."))
                base = package_parts[: max(0, len(package_parts) - level + 1)]
                module = ".".join(base + ([module.lstrip(".")] if module.lstrip(".") else []))
            target = self._module_files.get(module)
            if target:
                return target
            imported_name = item["name"]
            return self._module_files.get(f"{module}.{imported_name}")
        target = self._module_files.get(module)
        if target:
            return target
        return self._module_files.get(module.split(".")[0])

    def _module_name(self, path: Path) -> str:
        relative = path.relative_to(self.repository_path).with_suffix("")
        parts = list(relative.parts)
        if parts[-1] == "__init__":
            parts.pop()
        return ".".join(parts)

    def _classify(self, module: str, target: Path | None) -> str:
        if target:
            return "internal"
        top_level = module.lstrip(".").split(".")[0]
        if top_level in sys.stdlib_module_names:
            return "standard_library"
        try:
            import importlib.util
            if importlib.util.find_spec(top_level) is not None:
                return "third_party"
        except (ImportError, ModuleNotFoundError, ValueError):
            pass
        return "unresolved"

    @staticmethod
    def _find_cycles(relationships: list[dict[str, str]]) -> list[list[str]]:
        graph: dict[str, set[str]] = {}
        for relationship in relationships:
            graph.setdefault(relationship["source_file"], set()).add(relationship["target_file"])
        cycles: list[list[str]] = []

        def visit(node: str, path: list[str]) -> None:
            if node in path:
                cycle = path[path.index(node):]
                rotations = [cycle[index:] + cycle[:index] for index in range(len(cycle))]
                canonical_cycle = min(rotations)
                if canonical_cycle not in cycles:
                    cycles.append(canonical_cycle)
                return
            for target in graph.get(node, set()):
                visit(target, path + [node])

        for node in graph:
            visit(node, [])
        return cycles

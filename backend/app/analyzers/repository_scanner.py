"""Utilities for scanning a local source-code repository."""

from pathlib import Path
from typing import Any


class RepositoryScanner:
    """Scan a repository and return a small, JSON-friendly summary."""

    IGNORED_DIRECTORIES = {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        "dist",
        "build",
        ".idea",
    }

    IGNORED_FILE_NAMES = {".DS_Store", "Thumbs.db"}
    IGNORED_FILE_SUFFIXES = {
        ".pyc", ".pyo", ".so", ".dll", ".exe", ".class", ".o", ".obj",
        ".zip", ".tar", ".gz", ".7z", ".rar", ".pdf", ".png", ".jpg",
        ".jpeg", ".gif", ".ico", ".bmp", ".mp3", ".mp4", ".mov", ".woff",
        ".woff2", ".ttf",
    }

    LANGUAGE_BY_EXTENSION = {
        ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
        ".ts": "TypeScript", ".tsx": "TypeScript", ".java": "Java",
        ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++",
        ".cxx": "C++", ".cs": "C#", ".go": "Go", ".rs": "Rust",
        ".rb": "Ruby", ".php": "PHP", ".swift": "Swift",
        ".kt": "Kotlin", ".kts": "Kotlin", ".html": "HTML",
        ".css": "CSS", ".scss": "SCSS", ".sql": "SQL", ".sh": "Shell",
        ".yaml": "YAML", ".yml": "YAML", ".json": "JSON",
        ".md": "Markdown",
    }

    def __init__(self, repository_path: str | Path) -> None:
        self.repository_path = Path(repository_path).expanduser()
        if not self.repository_path.exists():
            raise FileNotFoundError(f"Repository directory does not exist: {self.repository_path}")
        if not self.repository_path.is_dir():
            raise NotADirectoryError(f"Repository path is not a directory: {self.repository_path}")

    def scan(self) -> dict[str, Any]:
        total_files = 0
        total_directories = 0
        language_distribution: dict[str, int] = {}
        source_files: list[str] = []

        for current_path, directory_names, file_names in __import__("os").walk(self.repository_path):
            directory_names[:] = sorted(
                name for name in directory_names if name not in self.IGNORED_DIRECTORIES
            )
            total_directories += len(directory_names)

            for file_name in sorted(file_names):
                file_path = Path(current_path) / file_name
                if self._is_ignored_file(file_path):
                    continue
                relative_path = file_path.relative_to(self.repository_path).as_posix()
                total_files += 1
                source_files.append(relative_path)
                language = self.LANGUAGE_BY_EXTENSION.get(file_path.suffix.lower(), "Other")
                language_distribution[language] = language_distribution.get(language, 0) + 1

        return {
            "repository_name": self.repository_path.name,
            "total_files": total_files,
            "total_directories": total_directories,
            "language_distribution": dict(sorted(language_distribution.items())),
            "source_files": source_files,
        }

    def _is_ignored_file(self, file_path: Path) -> bool:
        return (
            file_path.name in self.IGNORED_FILE_NAMES
            or file_path.suffix.lower() in self.IGNORED_FILE_SUFFIXES
        )

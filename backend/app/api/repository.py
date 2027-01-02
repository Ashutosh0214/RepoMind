from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.analyzers.impact_analyzer import ImpactAnalyzer
from app.analyzers.repository_scanner import RepositoryScanner
from app.graph.dependency_graph import DependencyGraph


router = APIRouter(prefix="/api/repository", tags=["repository"])


class RepositoryScanRequest(BaseModel):
    path: str = Field(..., min_length=1, description="Absolute or relative local repository path")


class ImpactAnalysisRequest(RepositoryScanRequest):
    modified_file: str = Field(..., min_length=1, description="Modified Python file path")


def _repository_path(request: RepositoryScanRequest):
    path = Path(request.path).expanduser()
    if not path.exists():
        raise HTTPException(status_code=404, detail="Repository directory does not exist")
    if not path.is_dir():
        raise HTTPException(status_code=400, detail="Repository path is not a directory")
    return path


@router.post("/scan")
async def scan_repository(request: RepositoryScanRequest) -> dict:
    try:
        return RepositoryScanner(_repository_path(request)).scan()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Unable to scan repository") from exc


@router.post("/dependency-graph")
async def dependency_graph(request: RepositoryScanRequest) -> dict:
    try:
        return DependencyGraph(_repository_path(request)).generate()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Unable to generate dependency graph") from exc


@router.post("/impact-analysis")
async def impact_analysis(request: ImpactAnalysisRequest) -> dict:
    repository_path = _repository_path(request)
    modified_path = Path(request.modified_file).expanduser()
    if not modified_path.is_absolute():
        modified_path = repository_path / modified_path
    if not modified_path.exists() or not modified_path.is_file():
        raise HTTPException(status_code=404, detail="Modified file does not exist")
    try:
        return ImpactAnalyzer(repository_path, request.modified_file).analyze()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Unable to analyze change impact") from exc

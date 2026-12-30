from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.analyzers.repository_scanner import RepositoryScanner


router = APIRouter(prefix="/api/repository", tags=["repository"])


class RepositoryScanRequest(BaseModel):
    path: str = Field(..., min_length=1, description="Absolute or relative local repository path")


@router.post("/scan")
async def scan_repository(request: RepositoryScanRequest) -> dict:
    try:
        return RepositoryScanner(request.path).scan()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except NotADirectoryError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

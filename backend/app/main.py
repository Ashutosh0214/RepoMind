from fastapi import FastAPI

from app.api.repository import router as repository_router


app = FastAPI(
    title="RepoMind API",
    description="Repository Intelligence & Change Impact Analysis",
    version="1.0.0",
)


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Welcome to RepoMind API"}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "healthy"}


app.include_router(repository_router)

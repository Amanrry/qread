from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.deps import get_repo_service
from app.services.repo_service import RepoService, RepoUrlError

router = APIRouter(prefix="/repos", tags=["repos"])


class ResolveRepoResponse(BaseModel):
    repo_url: str
    host: str
    owner: str
    repo: str
    branch: str
    repo_id: str


@router.get("/resolve", response_model=ResolveRepoResponse)
async def resolve_repo(
    repo: str = Query(..., min_length=1),
    branch: str | None = Query(default=None),
    repo_service: RepoService = Depends(get_repo_service),
) -> ResolveRepoResponse:
    try:
        normalized = repo_service.normalize(repo, branch)
    except RepoUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ResolveRepoResponse(**normalized.__dict__)

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_job_manager, get_wiki_service
from app.api.schemas import GenerateWikiRequest, GenerateWikiResponse, SourceResponse, WikiCatalog, WikiContentResponse
from app.services.job_service import JobManager
from app.services.wiki_service import WikiService, WikiNotFoundError, WikiPathError

router = APIRouter(prefix="/wiki", tags=["wiki"])


@router.post("/generate", response_model=GenerateWikiResponse)
async def generate_wiki(
    request: GenerateWikiRequest,
    job_manager: JobManager = Depends(get_job_manager),
) -> GenerateWikiResponse:
    job = await job_manager.create_job(request)
    asyncio.create_task(job_manager.run_job(job.context, force=request.force))
    return GenerateWikiResponse(
        job_id=job.context.job_id,
        repo_id=job.context.repo_id,
        events_url=f"/api/jobs/{job.context.job_id}/events",
    )


@router.get("/{repo_id}/catalog", response_model=WikiCatalog)
async def get_catalog(repo_id: str, wiki_service: WikiService = Depends(get_wiki_service)) -> WikiCatalog:
    try:
        return wiki_service.read_catalog(repo_id)
    except WikiNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{repo_id}/content/{slug}", response_model=WikiContentResponse)
async def get_content(
    repo_id: str,
    slug: str,
    wiki_service: WikiService = Depends(get_wiki_service),
) -> WikiContentResponse:
    try:
        return WikiContentResponse(content=wiki_service.read_content(repo_id, slug))
    except WikiNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except WikiPathError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{repo_id}/source", response_model=SourceResponse)
async def get_source(
    repo_id: str,
    file: str = Query(..., min_length=1),
    startLine: int | None = Query(default=None, ge=1),
    endLine: int | None = Query(default=None, ge=1),
    wiki_service: WikiService = Depends(get_wiki_service),
) -> SourceResponse:
    try:
        return SourceResponse(code=wiki_service.read_source(repo_id, file, startLine, endLine))
    except WikiNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except WikiPathError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

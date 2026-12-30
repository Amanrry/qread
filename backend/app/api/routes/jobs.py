from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.api.deps import get_job_manager
from app.api.schemas import JobProgress, JobStatus
from app.services.job_service import JobManager

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobStatus)
async def get_job(job_id: str, job_manager: JobManager = Depends(get_job_manager)) -> JobStatus:
    status = job_manager.get_status(job_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return status


@router.get("/{job_id}/progress", response_model=JobProgress)
async def get_job_progress(job_id: str, job_manager: JobManager = Depends(get_job_manager)) -> JobProgress:
    progress = job_manager.get_progress(job_id)
    if progress is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return progress


@router.get("/{job_id}/events")
async def stream_job_events(job_id: str, job_manager: JobManager = Depends(get_job_manager)) -> StreamingResponse:
    if job_manager.get_status(job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return StreamingResponse(
        job_manager.event_stream(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{job_id}/cancel", response_model=JobStatus)
async def cancel_job(job_id: str, job_manager: JobManager = Depends(get_job_manager)) -> JobStatus:
    status = await job_manager.cancel_job(job_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return status

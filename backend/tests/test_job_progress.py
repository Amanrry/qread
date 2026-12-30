from __future__ import annotations

import pytest

from app.api.schemas import GenerateWikiRequest
from app.core.paths import QreadPaths
from app.services.job_service import JobManager
from app.services.repo_service import RepoService


@pytest.mark.asyncio
async def test_job_progress_aggregates_page_states(tmp_path) -> None:
    paths = QreadPaths.from_root(tmp_path)
    manager = JobManager(paths=paths, repo_service=RepoService(paths))
    job = await manager.create_job(GenerateWikiRequest(repo_url="owner/repo", branch="main"))

    await manager.emit(
        job.context.job_id,
        "page_generation_started",
        {
            "phase": "page_generation",
            "pages": 2,
            "pageItems": [
                {"slug": "overview", "title": "Overview", "section": "Intro"},
                {"slug": "api", "title": "API", "section": "Reference"},
            ],
        },
    )
    await manager.emit(job.context.job_id, "page_started", {"slug": "overview", "title": "Overview"})
    await manager.emit(job.context.job_id, "page_completed", {"slug": "overview", "outputPath": "overview.md"})
    await manager.emit(job.context.job_id, "page_started", {"slug": "api", "title": "API"})

    progress = manager.get_progress(job.context.job_id)

    assert progress is not None
    assert progress.pages_total == 2
    assert progress.pages_started == 2
    assert progress.pages_completed == 1
    assert progress.pages[0].slug == "overview"
    assert progress.pages[0].state == "completed"
    assert progress.pages[1].slug == "api"
    assert progress.pages[1].state == "running"

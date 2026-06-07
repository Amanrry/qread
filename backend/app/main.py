from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health, jobs, repos, wiki
from app.core.logging import configure_logging
from app.core.paths import QreadPaths
from app.services.job_service import JobManager
from app.services.repo_service import RepoService
from app.services.wiki_service import WikiService


def create_app() -> FastAPI:
    configure_logging()

    app = FastAPI(
        title="Qread Backend",
        description="Repository download, job orchestration, SSE progress, and wiki browsing APIs.",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    paths = QreadPaths.discover()
    repo_service = RepoService(paths)
    wiki_service = WikiService(paths)
    job_manager = JobManager(paths=paths, repo_service=repo_service)

    app.state.paths = paths
    app.state.repo_service = repo_service
    app.state.wiki_service = wiki_service
    app.state.job_manager = job_manager

    app.include_router(health.router, prefix="/api")
    app.include_router(repos.router, prefix="/api")
    app.include_router(jobs.router, prefix="/api")
    app.include_router(wiki.router, prefix="/api")

    return app


app = create_app()

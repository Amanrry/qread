from __future__ import annotations

from fastapi import Request

from app.core.paths import QreadPaths
from app.services.job_service import JobManager
from app.services.repo_service import RepoService
from app.services.wiki_service import WikiService


def get_paths(request: Request) -> QreadPaths:
    return request.app.state.paths


def get_repo_service(request: Request) -> RepoService:
    return request.app.state.repo_service


def get_wiki_service(request: Request) -> WikiService:
    return request.app.state.wiki_service


def get_job_manager(request: Request) -> JobManager:
    return request.app.state.job_manager

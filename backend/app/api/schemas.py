from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class GenerateWikiRequest(BaseModel):
    repo_url: str = Field(..., min_length=1)
    branch: str | None = None
    force: bool = False


class GenerateWikiResponse(BaseModel):
    job_id: str
    repo_id: str
    events_url: str


JobState = Literal["pending", "running", "completed", "failed", "cancelled"]


class JobStatus(BaseModel):
    job_id: str
    repo_id: str
    status: JobState
    phase: str | None = None
    progress: float = 0
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class WikiPage(BaseModel):
    slug: str
    title: str
    file: str | None = None
    section: str | None = None
    group: str | None = None
    level: str | None = None
    associatedFiles: list[str] | None = None


class WikiCatalog(BaseModel):
    pages: list[WikiPage] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    model_config = {"extra": "allow"}


class WikiContentResponse(BaseModel):
    content: str


class SourceResponse(BaseModel):
    code: str

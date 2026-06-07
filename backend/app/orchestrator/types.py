from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel


class RepoJobContext(BaseModel):
    job_id: str
    repo_id: str
    repo_url: str
    branch: str
    repo_root: Path
    cache_dir: Path
    wiki_dir: Path
    job_dir: Path

    model_config = {"arbitrary_types_allowed": True}

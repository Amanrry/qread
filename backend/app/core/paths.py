from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


_SAFE_PART_RE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_path_part(value: str) -> str:
    cleaned = _SAFE_PART_RE.sub("_", value.strip())
    cleaned = cleaned.strip("._-")
    return cleaned or "default"


@dataclass(frozen=True)
class QreadPaths:
    root: Path
    qread_dir: Path
    repos_dir: Path
    cache_dir: Path
    wiki_dir: Path
    jobs_dir: Path

    @classmethod
    def discover(cls) -> "QreadPaths":
        env_root = os.environ.get("QREAD_ROOT")
        if env_root:
            root = Path(env_root).expanduser().resolve()
        else:
            # app/core/paths.py -> app -> backend -> qread -> workspace root.
            root = Path(__file__).resolve().parents[4]
        return cls.from_root(root)

    @classmethod
    def from_root(cls, root: Path) -> "QreadPaths":
        root = root.expanduser().resolve()
        qread_dir = root / ".qread"
        return cls(
            root=root,
            qread_dir=qread_dir,
            repos_dir=qread_dir / "repos",
            cache_dir=qread_dir / "cache",
            wiki_dir=qread_dir / "wiki",
            jobs_dir=qread_dir / "jobs",
        )

    def ensure_base_dirs(self) -> None:
        for directory in [self.repos_dir, self.cache_dir, self.wiki_dir, self.jobs_dir]:
            directory.mkdir(parents=True, exist_ok=True)

    def repo_source_dir(self, repo_id: str) -> Path:
        return self.repos_dir / repo_id / "source"

    def repo_meta_path(self, repo_id: str) -> Path:
        return self.repos_dir / repo_id / "meta.json"

    def repo_cache_dir(self, repo_id: str) -> Path:
        return self.cache_dir / repo_id

    def repo_wiki_dir(self, repo_id: str) -> Path:
        return self.wiki_dir / repo_id

    def job_dir(self, job_id: str) -> Path:
        return self.jobs_dir / job_id

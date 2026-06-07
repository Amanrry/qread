from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from app.api.schemas import GenerateWikiRequest
from app.core.paths import QreadPaths
from app.services.job_service import JobManager
from app.services.repo_service import RepoService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a real Qread wiki generation job from the backend workflow.")
    parser.add_argument("repo_url", help="GitHub HTTPS URL or owner/repo input.")
    parser.add_argument("--branch", default=None, help="Optional branch name.")
    parser.add_argument("--force", action="store_true", help="Force reclone the repository.")
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    paths = QreadPaths.discover()
    repo_service = RepoService(paths)
    manager = JobManager(paths=paths, repo_service=repo_service)
    request = GenerateWikiRequest(repo_url=args.repo_url, branch=args.branch, force=args.force)
    job = await manager.create_job(request)

    print_json(
        {
            "job_id": job.context.job_id,
            "repo_id": job.context.repo_id,
            "repo_root": str(job.context.repo_root),
            "cache_dir": str(job.context.cache_dir),
            "wiki_dir": str(job.context.wiki_dir),
            "job_dir": str(job.context.job_dir),
        }
    )

    await manager.run_job(job.context, force=request.force)
    status = manager.get_status(job.context.job_id)
    print_json({"final_status": status.model_dump(mode="json") if status else None})


def print_json(data: dict[str, Any]) -> None:
    print(json.dumps(data, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    asyncio.run(main())

from __future__ import annotations

import asyncio
import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from app.core.paths import QreadPaths, safe_path_part
from app.orchestrator.types import RepoJobContext


class RepoUrlError(ValueError):
    pass


@dataclass(frozen=True)
class NormalizedRepo:
    repo_url: str
    host: str
    owner: str
    repo: str
    branch: str
    repo_id: str


class RepoService:
    def __init__(self, paths: QreadPaths):
        self.paths = paths

    def normalize(self, repo_input: str, branch: str | None = None) -> NormalizedRepo:
        repo_input = repo_input.strip()
        parsed_branch = branch

        if re.fullmatch(r"[\w.-]+/[\w.-]+", repo_input):
            owner, repo = repo_input.split("/", 1)
            host = "github.com"
            repo_url = f"https://github.com/{owner}/{repo}.git"
        else:
            parsed = urlparse(repo_input)
            if parsed.scheme not in {"https", "http"} or parsed.netloc.lower() not in {"github.com", "zread.ai"}:
                raise RepoUrlError("Only GitHub HTTPS URLs, zread.ai repo URLs, and owner/repo inputs are supported in v1.")

            parts = [part for part in parsed.path.split("/") if part]
            if len(parts) < 2:
                raise RepoUrlError("GitHub URL must include owner and repo.")

            owner = parts[0]
            repo = parts[1].removesuffix(".git")
            host = "github.com"
            repo_url = f"https://github.com/{owner}/{repo}.git"

            if len(parts) >= 4 and parts[2] == "tree" and not parsed_branch:
                parsed_branch = "/".join(parts[3:])

        resolved_branch = parsed_branch or "main"
        repo_id = "__".join(
            [
                safe_path_part(host),
                safe_path_part(owner),
                safe_path_part(repo),
                safe_path_part(resolved_branch),
            ]
        )
        return NormalizedRepo(
            repo_url=repo_url,
            host=host,
            owner=owner,
            repo=repo,
            branch=resolved_branch,
            repo_id=repo_id,
        )

    def build_context(self, *, job_id: str, repo_input: str, branch: str | None) -> RepoJobContext:
        normalized = self.normalize(repo_input, branch)
        return RepoJobContext(
            job_id=job_id,
            repo_id=normalized.repo_id,
            repo_url=normalized.repo_url,
            branch=normalized.branch,
            repo_root=self.paths.repo_source_dir(normalized.repo_id),
            cache_dir=self.paths.repo_cache_dir(normalized.repo_id),
            wiki_dir=self.paths.repo_wiki_dir(normalized.repo_id),
            job_dir=self.paths.job_dir(job_id),
        )

    async def clone_or_update(self, context: RepoJobContext, *, force: bool = False) -> dict[str, str]:
        context.repo_root.parent.mkdir(parents=True, exist_ok=True)

        if context.repo_root.exists() and not (context.repo_root / ".git").exists():
            raise RepoUrlError(f"Repository path exists but is not a git checkout: {context.repo_root}")

        if not context.repo_root.exists() or force:
            if context.repo_root.exists() and force:
                await asyncio.to_thread(_remove_tree, context.repo_root)
            await self._run_git(["clone", "--branch", context.branch, "--depth", "1", context.repo_url, str(context.repo_root)])
            action = "cloned"
        else:
            await self._run_git(["fetch", "origin", context.branch, "--depth", "1"], cwd=context.repo_root)
            await self._run_git(["checkout", context.branch], cwd=context.repo_root)
            await self._run_git(["reset", "--hard", f"origin/{context.branch}"], cwd=context.repo_root)
            action = "updated"

        commit = await self._git_output(["rev-parse", "HEAD"], cwd=context.repo_root)
        meta = {
            "repo_id": context.repo_id,
            "repo_url": context.repo_url,
            "branch": context.branch,
            "commit": commit,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        self.paths.repo_meta_path(context.repo_id).parent.mkdir(parents=True, exist_ok=True)
        with self.paths.repo_meta_path(context.repo_id).open("w", encoding="utf-8") as file:
            json.dump(meta, file, ensure_ascii=False, indent=2)
        return {"action": action, "repo_id": context.repo_id, "repo_root": str(context.repo_root), "commit": commit}

    async def _run_git(self, args: list[str], cwd: Path | None = None) -> None:
        await asyncio.to_thread(_run_command, ["git", *args], cwd)

    async def _git_output(self, args: list[str], cwd: Path) -> str:
        return await asyncio.to_thread(_run_command_output, ["git", *args], cwd)


def _run_command(command: list[str], cwd: Path | None) -> None:
    subprocess.run(command, cwd=str(cwd) if cwd else None, check=True, text=True, capture_output=True)


def _run_command_output(command: list[str], cwd: Path) -> str:
    completed = subprocess.run(command, cwd=str(cwd), check=True, text=True, capture_output=True)
    return completed.stdout.strip()


def _remove_tree(path: Path) -> None:
    import os
    import shutil
    import stat

    def make_writable_and_retry(function, item_path, exc_info) -> None:
        del exc_info
        os.chmod(item_path, stat.S_IWRITE)
        function(item_path)

    shutil.rmtree(path, onerror=make_writable_and_retry)

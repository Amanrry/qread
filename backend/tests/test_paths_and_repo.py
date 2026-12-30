from __future__ import annotations

from pathlib import Path

from app.core.paths import QreadPaths
from app.services.repo_service import RepoService


def test_repo_id_is_stable_for_github_url_and_owner_repo(tmp_path: Path) -> None:
    service = RepoService(QreadPaths.from_root(tmp_path))

    from_url = service.normalize("https://github.com/cyl6/deer-flow_2/tree/main")
    from_short = service.normalize("cyl6/deer-flow_2", "main")
    from_zread_url = service.normalize("https://zread.ai/AsyncFuncAI/deepwiki-open")

    assert from_url.repo_id == "github.com__cyl6__deer-flow_2__main"
    assert from_url.repo_id == from_short.repo_id
    assert from_url.repo_url == "https://github.com/cyl6/deer-flow_2.git"
    assert from_zread_url.repo_id == "github.com__AsyncFuncAI__deepwiki-open__main"
    assert from_zread_url.repo_url == "https://github.com/AsyncFuncAI/deepwiki-open.git"


def test_paths_follow_qread_layout(tmp_path: Path) -> None:
    paths = QreadPaths.from_root(tmp_path)
    repo_id = "github.com__cyl6__deer-flow_2__main"

    assert paths.repo_source_dir(repo_id) == tmp_path / ".qread" / "repos" / repo_id / "source"
    assert paths.repo_cache_dir(repo_id) == tmp_path / ".qread" / "cache" / repo_id
    assert paths.repo_wiki_dir(repo_id) == tmp_path / ".qread" / "wiki" / repo_id
    assert paths.job_dir("job_1") == tmp_path / ".qread" / "jobs" / "job_1"

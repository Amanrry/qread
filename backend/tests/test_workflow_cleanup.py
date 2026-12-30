from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.paths import QreadPaths
from app.orchestrator import workflow
from app.orchestrator.types import RepoJobContext
from app.services.repo_service import RepoService


@pytest.mark.asyncio
async def test_force_regenerate_clears_existing_wiki_output(tmp_path, monkeypatch) -> None:
    paths = QreadPaths.from_root(tmp_path)
    paths.ensure_base_dirs()

    repo_id = "github.com__owner__repo__main"
    context = RepoJobContext(
        job_id="job_test",
        repo_id=repo_id,
        repo_url="https://github.com/owner/repo.git",
        branch="main",
        repo_root=paths.repo_source_dir(repo_id),
        cache_dir=paths.repo_cache_dir(repo_id),
        wiki_dir=paths.repo_wiki_dir(repo_id),
        job_dir=paths.job_dir("job_test"),
    )
    context.repo_root.mkdir(parents=True)
    context.job_dir.mkdir(parents=True)
    (context.wiki_dir / "old-section").mkdir(parents=True)
    stale_page = context.wiki_dir / "old-section" / "stale.md"
    stale_page.write_text("stale", encoding="utf-8")

    class FakeRepoService(RepoService):
        async def clone_or_update(self, context: RepoJobContext, *, force: bool = False) -> dict[str, str]:
            return {"repo_id": context.repo_id, "repo_root": str(context.repo_root), "action": "cloned", "commit": "abc123"}

    async def fake_generate_catalog(context, *, config, emit):
        output = context.wiki_dir / "wiki.json"
        output.write_text('{"pages":[]}', encoding="utf-8")
        return {"pages": []}

    async def fake_generate_pages(context, *, config, pages, emit):
        (context.wiki_dir / "fresh.md").write_text("fresh", encoding="utf-8")
        return []

    monkeypatch.setattr(
        workflow,
        "analyze_repository",
        lambda repo_root, cache_dir: SimpleNamespace(
            manifest=SimpleNamespace(totalFiles=1),
            symbols=SimpleNamespace(symbols=[]),
        ),
    )
    monkeypatch.setattr(workflow, "load_config", lambda root: SimpleNamespace())
    monkeypatch.setattr(workflow, "generate_wiki_catalog", fake_generate_catalog)
    monkeypatch.setattr(workflow, "generate_wiki_pages", fake_generate_pages)

    events = []

    async def emit(event, data):
        events.append((event, data))

    await workflow.run_generate_wiki_workflow(
        context,
        repo_service=FakeRepoService(paths),
        emit=emit,
        is_cancelled=lambda: False,
        force=True,
    )

    assert not stale_page.exists()
    assert (context.wiki_dir / "wiki.json").is_file()
    assert (context.wiki_dir / "fresh.md").is_file()
    assert any(event == "wiki_output_cleared" for event, _ in events)

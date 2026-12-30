from __future__ import annotations

import asyncio
import shutil

from app.agents import generate_wiki_catalog, generate_wiki_pages
from app.analyzer.service import analyze_repository
from app.core.config import load_config
from app.orchestrator.types import RepoJobContext
from app.services.repo_service import RepoService


async def run_generate_wiki_workflow(
    context: RepoJobContext,
    *,
    repo_service: RepoService,
    emit,
    is_cancelled,
    force: bool = False,
) -> None:
    """Run the first Qread backend workflow with real repository analysis."""
    await emit("job_started", {"job_id": context.job_id, "repo_id": context.repo_id})

    await _cancel_if_needed(is_cancelled)
    await emit("phase", {"phase": "clone", "message": "Downloading repository"})
    clone_result = await repo_service.clone_or_update(context, force=force)
    await emit("repo_cloned", clone_result)

    await _cancel_if_needed(is_cancelled)
    if force:
        await asyncio.to_thread(_clear_wiki_output, context, repo_service)
        await emit("wiki_output_cleared", {"phase": "analyze", "wiki_dir": str(context.wiki_dir)})

    context.cache_dir.mkdir(parents=True, exist_ok=True)
    await emit("analyze_started", {"phase": "analyze", "message": "Scanning and parsing repository"})
    analysis = await asyncio.to_thread(analyze_repository, context.repo_root, context.cache_dir)
    await emit(
        "analyze_completed",
        {
            "phase": "analyze",
            "files": analysis.manifest.totalFiles,
            "symbols": len(analysis.symbols.symbols),
            "cache_dir": str(context.cache_dir),
        },
    )

    await _cancel_if_needed(is_cancelled)
    context.wiki_dir.mkdir(parents=True, exist_ok=True)
    config = load_config(context.job_dir.parents[2])
    await emit("blueprint_started", {"phase": "blueprint", "message": "Generating wiki blueprint with Blueprint Agent"})
    blueprint = await generate_wiki_catalog(context, config=config, emit=emit)
    pages = blueprint.get("pages", [])
    await emit("blueprint_completed", {"phase": "blueprint", "pages": len(pages), "wiki_dir": str(context.wiki_dir)})

    await _cancel_if_needed(is_cancelled)
    page_items = [
        {
            "slug": page.get("slug"),
            "title": page.get("title"),
            "section": page.get("section"),
            "group": page.get("group"),
        }
        for page in pages
        if isinstance(page, dict) and page.get("slug")
    ]
    await emit(
        "page_generation_started",
        {
            "phase": "page_generation",
            "message": "Generating wiki pages with Page Agents",
            "pages": len(pages),
            "pageItems": page_items,
        },
    )
    page_result = await generate_wiki_pages(context, config=config, pages=pages, emit=emit)

    await emit(
        "job_completed",
        {
            "repo_id": context.repo_id,
            "wiki_dir": str(context.wiki_dir),
            "pages": page_result,
        },
    )


async def _cancel_if_needed(is_cancelled) -> None:
    if is_cancelled():
        raise asyncio.CancelledError()


def _clear_wiki_output(context: RepoJobContext, repo_service: RepoService) -> None:
    wiki_root = repo_service.paths.wiki_dir.resolve()
    target = context.wiki_dir.resolve()
    if target == wiki_root or wiki_root not in target.parents:
        raise ValueError(f"Refusing to clear wiki output outside wiki root: {context.wiki_dir}")
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

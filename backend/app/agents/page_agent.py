from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from app.agents.create_agent import run_qread_agent
from app.agents.onboarding_agent import generate_onboarding_page, is_onboarding_page
from app.agents.prompts.page_agent import PAGE_AGENT_PROMPT
from app.agents.tools import WritePageTool
from app.api.schemas import WikiPage
from app.core.config import QreadConfig
from app.orchestrator.types import RepoJobContext

EmitFn = Callable[[str, dict[str, Any]], Awaitable[None]]


async def generate_wiki_pages(
    context: RepoJobContext,
    *,
    config: QreadConfig,
    pages: list[dict[str, Any]],
    emit: EmitFn | None = None,
) -> dict[str, Any]:
    semaphore = asyncio.Semaphore(config.concurrency.max_concurrent)
    progress = {"total": len(pages), "completed": 0, "failed": 0, "results": []}

    async def run_one(raw_page: dict[str, Any]) -> dict[str, Any]:
        page = WikiPage.model_validate(raw_page)
        async with semaphore:
            if emit:
                await emit("page_started", {"slug": page.slug, "title": page.title})
            try:
                result = await _generate_single_page(context, config=config, page=page, emit=emit)
                progress["completed"] += 1
                output_path = context.wiki_dir / (page.section or "") / (page.file or f"{page.slug}.md")
                item = {
                    "slug": page.slug,
                    "success": True,
                    "outputPath": str(output_path),
                    "durationMs": result.duration_ms,
                    "tokenUsage": result.token_usage,
                }
                progress["results"].append(item)
                if emit:
                    await emit("page_completed", item)
                return item
            except Exception as exc:
                progress["failed"] += 1
                item = {"slug": page.slug, "success": False, "error": str(exc)}
                progress["results"].append(item)
                if emit:
                    await emit("page_error", item)
                return item

    await asyncio.gather(*(run_one(page) for page in pages))
    return progress


async def _generate_single_page(
    context: RepoJobContext,
    *,
    config: QreadConfig,
    page: WikiPage,
    emit: EmitFn | None = None,
):
    if is_onboarding_page(page):
        return await generate_onboarding_page(context, config=config, page=page, emit=emit)

    tools = [WritePageTool(context.wiki_dir)]
    allowed = ["Read", "Edit", "Glob", "Grep", "write_page"]
    return await run_qread_agent(
        context=context,
        config=config,
        tools=tools,
        prompt=build_page_prompt(page),
        max_turns=30,
        allowed_tool_names=allowed,
        emit=emit,
        event_prefix=f"page_agent_{page.slug}",
    )


def build_page_prompt(page: WikiPage) -> str:
    associated = "\n".join(f"- {path}" for path in (page.associatedFiles or [])) or "(no associated paths)"
    return f"""{PAGE_AGENT_PROMPT}

---

## Current Page Task

Title: {page.title}
Slug: {page.slug}
Filename: {page.file}
Section: {page.section}
Level: {page.level}

Associated paths:
{associated}

---

## Output Path Specification (must strictly follow)

When using the `write_page` tool, you must pass the following parameters to ensure the correct output path:
- `slug`: "{page.slug}"
- `file`: "{page.file}"
- `section`: "{page.section}"
- `title`: "{page.title}"

The output file will be written to `.qread/wiki/{{repo_id}}/{page.section}/{page.file}`.

Please follow the three-step workflow and finally use `write_page` to output the document. You must pass the complete `file` and `section` parameters.
"""

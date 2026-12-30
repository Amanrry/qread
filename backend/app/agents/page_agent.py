from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from app.agents.create_agent import run_qread_agent
from app.agents.onboarding_agent import generate_onboarding_page, is_onboarding_page
from app.agents.prompts.page_agent import PAGE_AGENT_PROMPT
from app.agents.tools import WritePageTool, create_repo_map_tools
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
                await emit(
                    "page_started",
                    {
                        "slug": page.slug,
                        "title": page.title,
                        "section": page.section,
                        "group": page.group,
                    },
                )
            try:
                result = await _generate_single_page(context, config=config, page=page, pages=pages, emit=emit)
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
    pages: list[dict[str, Any]],
    emit: EmitFn | None = None,
):
    if is_onboarding_page(page):
        return await generate_onboarding_page(context, config=config, page=page, emit=emit)

    tools = [
        *create_repo_map_tools(context.cache_dir),
        WritePageTool(context.wiki_dir),
    ]
    allowed = [
        "Read",
        "Glob",
        "Grep",
        "get_directory_tree",
        "get_core_signatures",
        "get_module_details",
        "write_page",
    ]
    return await run_qread_agent(
        context=context,
        config=config,
        tools=tools,
        prompt=build_page_prompt(page, pages, doc_language=config.doc_language),
        max_turns=30,
        allowed_tool_names=allowed,
        emit=emit,
        event_prefix=f"page_agent_{page.slug}",
    )


def build_page_prompt(page: WikiPage, pages: list[dict[str, Any]], *, doc_language: str) -> str:
    associated = "\n".join(f"- {path}" for path in (page.associatedFiles or [])) or "(no associated paths)"
    catalog_context = format_catalog_context(pages, current_slug=page.slug)
    return f"""{PAGE_AGENT_PROMPT}

---

## CURRENT MISSION

Current Page: "{page.title}" documentation
Slug: {page.slug}
Filename: {page.file or f"{page.slug}.md"}
Section: {page.section or "Uncategorized"}
Group: {page.group or "(none)"}
Audience Level: {page.level or "Intermediate"}
Documentation language: {doc_language}

Associated paths:
{associated}

---

## NAVIGATION CONTEXT

Full Catalog with Your Position:
{catalog_context}

---

## CONTENT BOUNDARIES

- Write ONLY about "{page.title}".
- Identify the current page marked with "[You are currently here]" in the catalog above.
- Use associated paths as the first evidence scope. Expand to related files only when needed to explain this page accurately.
- Avoid content that clearly belongs to neighboring catalog pages.
- Reference other pages by exact catalog links using `[Page Title](page_slug)` when suggesting next steps or pointing out adjacent topics.

---

## DOCUMENT TYPE REQUIREMENTS

Global requirements:
- Use the documentation language required by the Qread system prompt.
- Reference local files at paragraph or table-row boundaries as `Sources: [filename](relative/path#L<start>-L<end>)`.
- Prefer exact line numbers. If unavailable, cite the file path without a line range.
- Use Mermaid diagrams when they clarify architecture, workflow, or relationships, but avoid diagrams that merely decorate the page.
- Use tables for parameters, comparisons, contracts, risk summaries, troubleshooting, or reading paths.

Adaptive requirements:
- For overview/getting-started pages, include a logical reading progression based on the catalog.
- For how-to/tutorial pages, include concrete steps and troubleshooting.
- For architecture/explanation pages, explain boundaries, interactions, and design rationale.
- For API/CLI/configuration pages, include surface-area tables and trace one representative path.
- For mechanism/algorithm pages, explain inputs, outputs, phases, invariants, edge cases, and tests when supported.

---

## OUTPUT FORMAT

When using the `write_page` tool, you must pass the following parameters to ensure the correct output path:
- `slug`: "{page.slug}"
- `file`: "{page.file or f"{page.slug}.md"}"
- `section`: "{page.section or "Uncategorized"}"
- `title`: "{page.title}"

The output file will be written to `.qread/wiki/{{repo_id}}/{page.section or "Uncategorized"}/{page.file or f"{page.slug}.md"}`.

Do not wrap the Markdown in `<blog>` tags. Write complete Markdown content and then call `write_page` exactly once.
"""


def format_catalog_context(pages: list[dict[str, Any]], *, current_slug: str) -> str:
    parsed_pages = [WikiPage.model_validate(page) for page in pages]
    lines: list[str] = []
    current_section: str | None = None
    current_group: str | None = None

    for item in parsed_pages:
        section = item.section or "Uncategorized"
        group = item.group or ""
        if section != current_section:
            lines.append(f"- **{section}**")
            current_section = section
            current_group = None
        if group and group != current_group:
            lines.append(f"  - *{group}*")
            current_group = group
        elif not group:
            current_group = None

        marker = " [You are currently here]" if item.slug == current_slug else ""
        page_line = f"[{item.title}]({item.slug}){marker}"
        if group:
            lines.append(f"    - {page_line}")
        else:
            lines.append(f"  - {page_line}")

    return "\n".join(lines)

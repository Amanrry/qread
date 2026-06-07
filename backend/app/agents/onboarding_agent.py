from __future__ import annotations

from typing import Any, Awaitable, Callable

from app.agents.create_agent import run_qread_agent
from app.agents.prompts.onboarding_agent import ONBOARDING_AGENT_PROMPT
from app.agents.tools import WritePageTool
from app.api.schemas import WikiPage
from app.core.config import QreadConfig
from app.orchestrator.types import RepoJobContext

EmitFn = Callable[[str, dict[str, Any]], Awaitable[None]]


async def generate_onboarding_page(
    context: RepoJobContext,
    *,
    config: QreadConfig,
    page: WikiPage,
    emit: EmitFn | None = None,
):
    tools = [WritePageTool(context.wiki_dir)]
    allowed = ["Read", "Edit", "Glob", "Grep", "write_page"]
    return await run_qread_agent(
        context=context,
        config=config,
        tools=tools,
        prompt=build_onboarding_prompt(page),
        max_turns=30,
        allowed_tool_names=allowed,
        emit=emit,
        event_prefix=f"onboarding_agent_{page.slug}",
    )


def is_onboarding_page(page: WikiPage) -> bool:
    return "-onboarding-" in page.slug or (page.file or "") in {
        "contributor-guide.md",
        "staff-engineer-guide.md",
        "executive-guide.md",
        "product-manager-guide.md",
    }


def build_onboarding_prompt(page: WikiPage) -> str:
    associated = "\n".join(f"- {path}" for path in (page.associatedFiles or [])) or "(no associated paths)"
    return f"""{ONBOARDING_AGENT_PROMPT}

---

## Current Onboarding Page Task

Title: {page.title}
Slug: {page.slug}
Filename: {page.file}
Section: {page.section}
Group: {page.group}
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

Generate exactly the onboarding guide selected by the current slug and filename. Finally use `write_page` to output the document. You must pass the complete `file` and `section` parameters.
"""

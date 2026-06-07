from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.agents.create_agent import run_qread_agent
from app.agents.prompts.generate_catalog import GENERATE_CATALOG_PROMPT
from app.agents.tools import GenerateBlueprintTool, ValidateBlueprintTool, create_repo_map_tools
from app.core.config import QreadConfig
from app.orchestrator.types import RepoJobContext

EmitFn = Callable[[str, dict[str, Any]], Awaitable[None]]


async def generate_wiki_catalog(
    context: RepoJobContext,
    *,
    config: QreadConfig,
    emit: EmitFn | None = None,
) -> dict[str, Any]:
    tools = [
        *create_repo_map_tools(context.cache_dir),
        GenerateBlueprintTool(context.wiki_dir, config),
        ValidateBlueprintTool(context.repo_root),
    ]
    allowed = [
        "Read",
        "Write",
        "Edit",
        "Glob",
        "Grep",
        "get_directory_tree",
        "get_core_signatures",
        "get_module_details",
        "generate_blueprint",
        "validate_blueprint",
    ]
    await run_qread_agent(
        context=context,
        config=config,
        tools=tools,
        prompt=GENERATE_CATALOG_PROMPT,
        max_turns=30,
        allowed_tool_names=allowed,
        emit=emit,
        event_prefix="blueprint_agent",
    )
    return load_blueprint(context.wiki_dir)


def load_blueprint(wiki_dir: Path) -> dict[str, Any]:
    path = wiki_dir / "wiki.json"
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    pages = data.get("pages")
    if not isinstance(pages, list) or not pages:
        raise RuntimeError(f"Blueprint has no pages: {path}")
    return data

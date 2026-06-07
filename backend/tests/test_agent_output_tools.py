from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.agents.tools import GenerateBlueprintTool, ValidateBlueprintTool, WritePageTool
from app.core.config import ConcurrencyConfig, LLMConfig, QreadConfig


def _config() -> QreadConfig:
    return QreadConfig(
        language="zh",
        doc_language="zh",
        llm=LLMConfig(provider="deepseek", model="deepseek-chat", api_key="sk-test", base_url="https://api.deepseek.com/v1"),
        concurrency=ConcurrencyConfig(max_concurrent=2, max_retries=0),
    )


@pytest.mark.asyncio
async def test_generate_blueprint_and_write_page_tools(tmp_path: Path) -> None:
    wiki_dir = tmp_path / "wiki"
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    (repo_root / "README.md").write_text("# Demo", encoding="utf-8")

    page = {
        "slug": "1-project-overview",
        "title": "Project Overview",
        "file": "1-project-overview.md",
        "section": "Getting Started",
        "level": "Beginner",
        "associatedFiles": ["README.md"],
    }

    blueprint_result = await GenerateBlueprintTool(wiki_dir, _config()).call({"pages": [page]}, None)
    assert not blueprint_result.is_error
    blueprint = json.loads((wiki_dir / "wiki.json").read_text(encoding="utf-8"))
    assert blueprint["pages"][0]["slug"] == "1-project-overview"

    validate_result = await ValidateBlueprintTool(repo_root).call({"pages": [page]}, None)
    assert not validate_result.is_error
    assert json.loads(validate_result.content)["isValid"] is True

    write_result = await WritePageTool(wiki_dir).call(
        {
            "slug": "1-project-overview",
            "title": "Project Overview",
            "section": "Getting Started",
            "file": "1-project-overview.md",
            "content": "# Project Overview\n\nSources: [README.md](README.md)",
        },
        None,
    )
    assert not write_result.is_error
    assert (wiki_dir / "Getting Started" / "1-project-overview.md").is_file()

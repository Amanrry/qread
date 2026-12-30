from __future__ import annotations

from app.agents.onboarding_agent import build_onboarding_prompt, is_onboarding_page
from app.agents.page_agent import build_page_prompt
from app.api.schemas import WikiPage


def test_onboarding_page_is_selected_by_fixed_slug() -> None:
    page = WikiPage(
        slug="4-onboarding-contributor",
        title="贡献者入门指南",
        file="contributor-guide.md",
        section="Onboarding",
        group="角色导览",
        level="Beginner",
        associatedFiles=["README.md", "package.json"],
    )

    assert is_onboarding_page(page)
    prompt = build_onboarding_prompt(page)
    assert "Qread Wiki Onboarding Guide Generator" in prompt
    assert "Do not invent an `audience` metadata field" in prompt
    assert "Mermaid dark-mode styling rules were removed" not in prompt
    assert 'slug`: "4-onboarding-contributor"' in prompt


def test_normal_page_keeps_standard_page_prompt() -> None:
    page = WikiPage(
        slug="1-project-overview",
        title="项目概览",
        file="1-project-overview.md",
        section="项目概览",
        level="Beginner",
        associatedFiles=["README.md"],
    )

    assert not is_onboarding_page(page)
    prompt = build_page_prompt(page, [page.model_dump()], doc_language="zh")
    assert "technical documentation architect with code archaeology expertise" in prompt
    assert "[项目概览](1-project-overview) [You are currently here]" in prompt
    assert "Do not wrap the Markdown in `<blog>` tags" in prompt
    assert 'slug`: "1-project-overview"' in prompt
    assert "Qread Wiki Onboarding Guide Generator" not in prompt

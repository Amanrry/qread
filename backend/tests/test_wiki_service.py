from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.paths import QreadPaths
from app.services.wiki_service import WikiPathError, WikiService


def test_source_reader_rejects_path_traversal(tmp_path: Path) -> None:
    repo_id = "github.com__owner__repo__main"
    paths = QreadPaths.from_root(tmp_path)
    repo_root = paths.repo_source_dir(repo_id)
    repo_root.mkdir(parents=True)
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")

    service = WikiService(paths)

    with pytest.raises(WikiPathError):
        service.read_source(repo_id, "../../secret.txt")


def test_wiki_catalog_and_content_reads_open_zread_shape(tmp_path: Path) -> None:
    repo_id = "github.com__owner__repo__main"
    paths = QreadPaths.from_root(tmp_path)
    wiki_dir = paths.repo_wiki_dir(repo_id)
    page_dir = wiki_dir / "Getting Started"
    page_dir.mkdir(parents=True)
    (page_dir / "1-project-overview.md").write_text("# Project Overview", encoding="utf-8")
    (wiki_dir / "wiki.json").write_text(
        json.dumps(
            {
                "pages": [
                    {
                        "slug": "1-project-overview",
                        "title": "Project Overview",
                        "file": "1-project-overview.md",
                        "section": "Getting Started",
                    }
                ],
                "metadata": {"repo_id": repo_id},
            }
        ),
        encoding="utf-8",
    )

    service = WikiService(paths)

    assert service.read_catalog(repo_id).pages[0].slug == "1-project-overview"
    assert service.read_content(repo_id, "1-project-overview") == "# Project Overview"

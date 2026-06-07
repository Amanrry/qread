from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.api.schemas import WikiCatalog
from app.core.paths import QreadPaths


class WikiNotFoundError(FileNotFoundError):
    pass


class WikiPathError(ValueError):
    pass


class WikiService:
    def __init__(self, paths: QreadPaths):
        self.paths = paths

    def read_catalog(self, repo_id: str) -> WikiCatalog:
        path = self._catalog_path(repo_id)
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return WikiCatalog.model_validate(data)

    def read_content(self, repo_id: str, slug: str) -> str:
        catalog = self.read_catalog(repo_id)
        wiki_dir = self.paths.repo_wiki_dir(repo_id)

        candidates: list[Path] = []
        for page in catalog.pages:
            if page.slug != slug:
                continue
            if page.file:
                if page.section:
                    candidates.append(wiki_dir / page.section / page.file)
                    candidates.append(wiki_dir / "pages" / page.section / page.file)
                candidates.append(wiki_dir / page.file)
                candidates.append(wiki_dir / "pages" / page.file)

        candidates.extend(wiki_dir.rglob(f"{slug}.md"))
        for candidate in candidates:
            safe_path = self._ensure_inside(candidate, wiki_dir)
            if safe_path.is_file():
                return safe_path.read_text(encoding="utf-8")
        raise WikiNotFoundError(f"Wiki page not found: {slug}")

    def read_source(self, repo_id: str, file_path: str, start_line: int | None = None, end_line: int | None = None) -> str:
        repo_root = self.paths.repo_source_dir(repo_id)
        if not repo_root.is_dir():
            raise WikiNotFoundError(f"Repository source not found: {repo_id}")
        source_path = self._ensure_inside(repo_root / file_path, repo_root)
        if not source_path.is_file():
            raise WikiNotFoundError(f"Source file not found: {file_path}")

        lines = source_path.read_text(encoding="utf-8", errors="replace").splitlines()
        if start_line is None and end_line is None:
            return "\n".join(lines)

        start = max((start_line or 1) - 1, 0)
        end = end_line if end_line is not None else len(lines)
        if end < start + 1:
            raise WikiPathError("endLine must be greater than or equal to startLine")
        return "\n".join(lines[start:end])

    def _catalog_path(self, repo_id: str) -> Path:
        wiki_dir = self.paths.repo_wiki_dir(repo_id)
        for name in ["wiki.json", "catalog.json"]:
            path = wiki_dir / name
            if path.is_file():
                return path
        raise WikiNotFoundError(f"Wiki catalog not found: {repo_id}")

    def _ensure_inside(self, path: Path, root: Path) -> Path:
        resolved_root = root.resolve()
        resolved_path = path.resolve()
        if resolved_path != resolved_root and resolved_root not in resolved_path.parents:
            raise WikiPathError(f"Path escapes allowed root: {path}")
        return resolved_path

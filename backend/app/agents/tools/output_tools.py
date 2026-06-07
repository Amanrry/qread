from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from open_agent_sdk.types import BaseTool, ToolContext, ToolInputSchema, ToolResult
except ModuleNotFoundError:  # pragma: no cover
    from vendor.open_agent_sdk.types import BaseTool, ToolContext, ToolInputSchema, ToolResult

from app.api.schemas import WikiPage
from app.core.config import QreadConfig


def generate_wiki_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


class GenerateBlueprintTool(BaseTool):
    _name = "generate_blueprint"
    _description = "Generate the Wiki blueprint JSON file and save it to the Qread wiki directory."
    _input_schema = ToolInputSchema(
        properties={
            "pages": {
                "type": "array",
                "description": "Wiki page list.",
                "items": {
                    "type": "object",
                    "properties": {
                        "slug": {"type": "string", "description": "Page slug, for example 1-project-overview."},
                        "title": {"type": "string", "description": "Page title."},
                        "file": {"type": "string", "description": "Markdown filename, for example 1-project-overview.md."},
                        "section": {"type": "string", "description": "Section name."},
                        "group": {"type": "string", "description": "Optional secondary group name."},
                        "level": {"type": "string", "description": "Beginner, Intermediate, or Advanced."},
                        "associatedFiles": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Related source files or directories.",
                        },
                    },
                    "required": ["slug", "title", "file", "section"],
                },
            },
            "techStackSummary": {"type": "object", "description": "Optional technology stack summary."},
            "coreModules": {"type": "object", "description": "Optional core module information."},
        },
        required=["pages"],
    )

    def __init__(self, wiki_dir: Path, config: QreadConfig):
        self.wiki_dir = wiki_dir
        self.config = config

    async def call(self, input: dict[str, Any], context: ToolContext) -> ToolResult:
        try:
            raw_pages = input.get("pages")
            if not isinstance(raw_pages, list) or not raw_pages:
                return ToolResult(tool_use_id="", content="Error: pages array cannot be empty.", is_error=True)

            pages = [WikiPage.model_validate(page).model_dump(exclude_none=True) for page in raw_pages]
            output = {
                "id": generate_wiki_id(),
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "language": self.config.doc_language,
                "pages": pages,
            }
            if input.get("techStackSummary") is not None:
                output["techStackSummary"] = input["techStackSummary"]

            self.wiki_dir.mkdir(parents=True, exist_ok=True)
            output_path = self.wiki_dir / "wiki.json"
            with output_path.open("w", encoding="utf-8") as file:
                json.dump(output, file, ensure_ascii=False, indent=2)

            sections = sorted({page["section"] for page in pages})
            groups = sorted({page["group"] for page in pages if page.get("group")})
            summary = {
                "outputPath": str(output_path),
                "pagesCount": len(pages),
                "sections": sections,
                "groups": groups or None,
                "levels": {
                    "beginner": sum(1 for page in pages if page.get("level") == "Beginner"),
                    "intermediate": sum(1 for page in pages if page.get("level") == "Intermediate"),
                    "advanced": sum(1 for page in pages if page.get("level") == "Advanced"),
                },
                "hasAssociatedFiles": sum(1 for page in pages if page.get("associatedFiles")),
            }
            return ToolResult(
                tool_use_id="",
                content=f"Wiki blueprint generated: {output_path}\n\nDetails:\n{json.dumps(summary, ensure_ascii=False, indent=2)}",
            )
        except Exception as exc:
            return ToolResult(tool_use_id="", content=f"Failed to generate blueprint: {exc}", is_error=True)

    def is_read_only(self, input: dict[str, Any] | None = None) -> bool:
        return False

    def is_concurrency_safe(self, input: dict[str, Any] | None = None) -> bool:
        return False


class ValidateBlueprintTool(BaseTool):
    _name = "validate_blueprint"
    _description = "Validate that associatedFiles in the blueprint point to real files or directories."
    _input_schema = ToolInputSchema(
        properties={
            "pages": {"type": "array", "description": "Wiki page list."},
            "projectRoot": {"type": "string", "description": "Optional project root."},
        },
        required=["pages"],
    )

    def __init__(self, repo_root: Path):
        self.repo_root = repo_root

    async def call(self, input: dict[str, Any], context: ToolContext) -> ToolResult:
        try:
            raw_pages = input.get("pages")
            if not isinstance(raw_pages, list):
                return ToolResult(tool_use_id="", content="pages must be an array.", is_error=True)
            root = Path(str(input.get("projectRoot") or self.repo_root)).resolve()
            validation = {
                "validPages": [],
                "invalidPages": [],
                "warnings": [],
                "pathDetails": [],
            }
            for raw_page in raw_pages:
                page = WikiPage.model_validate(raw_page)
                if not page.associatedFiles:
                    validation["warnings"].append(f"{page.slug}: no associated paths")
                    continue
                missing: list[str] = []
                infos = []
                for path_str in page.associatedFiles:
                    full_path = (root / path_str).resolve()
                    if full_path != root and root not in full_path.parents:
                        missing.append(path_str)
                        infos.append({"path": path_str, "type": "missing"})
                    elif full_path.is_dir():
                        file_count = sum(1 for item in full_path.rglob("*") if item.is_file())
                        infos.append({"path": path_str, "type": "directory", "fileCount": file_count})
                    elif full_path.is_file():
                        infos.append({"path": path_str, "type": "file"})
                    else:
                        missing.append(path_str)
                        infos.append({"path": path_str, "type": "missing"})
                validation["pathDetails"].append({"slug": page.slug, "paths": infos})
                if missing:
                    validation["invalidPages"].append({"slug": page.slug, "missingPaths": missing})
                else:
                    validation["validPages"].append(page.slug)

            payload = {
                "isValid": len(validation["invalidPages"]) == 0,
                "validation": validation,
                "summary": {
                    "totalPages": len(raw_pages),
                    "validPages": len(validation["validPages"]),
                    "invalidPages": len(validation["invalidPages"]),
                    "warnings": len(validation["warnings"]),
                },
            }
            return ToolResult(tool_use_id="", content=json.dumps(payload, ensure_ascii=False, indent=2))
        except Exception as exc:
            return ToolResult(tool_use_id="", content=f"Validation failed: {exc}", is_error=True)

    def is_read_only(self, input: dict[str, Any] | None = None) -> bool:
        return True

    def is_concurrency_safe(self, input: dict[str, Any] | None = None) -> bool:
        return True


class WritePageTool(BaseTool):
    _name = "write_page"
    _description = (
        "Write Wiki page Markdown content to the specified path. Output path is resolved under "
        "the Qread wiki directory using section and file."
    )
    _input_schema = ToolInputSchema(
        properties={
            "slug": {"type": "string", "description": "Page slug."},
            "file": {"type": "string", "description": "Markdown filename or relative path."},
            "section": {"type": "string", "description": "Section name used to organize directories."},
            "content": {"type": "string", "description": "Markdown page content."},
            "title": {"type": "string", "description": "Optional page title for YAML frontmatter."},
        },
        required=["slug", "content"],
    )

    def __init__(self, wiki_dir: Path):
        self.wiki_dir = wiki_dir

    async def call(self, input: dict[str, Any], context: ToolContext) -> ToolResult:
        try:
            slug = str(input["slug"])
            content = str(input["content"])
            title = input.get("title")
            file_name = str(input.get("file") or f"{slug}.md")
            section = input.get("section")
            if "/" in file_name or "\\" in file_name:
                target = self.wiki_dir / file_name
            elif section:
                target = self.wiki_dir / str(section) / file_name
            else:
                target = self.wiki_dir / file_name

            target = target.resolve()
            wiki_root = self.wiki_dir.resolve()
            if target != wiki_root and wiki_root not in target.parents:
                return ToolResult(tool_use_id="", content="Output path escapes wiki directory.", is_error=True)

            frontmatter = f'---\ntitle: "{title}"\nslug: "{slug}"\n---\n\n' if title else ""
            full_content = frontmatter + content
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(full_content, encoding="utf-8")
            return ToolResult(
                tool_use_id="",
                content=json.dumps(
                    {
                        "success": True,
                        "path": str(target),
                        "slug": slug,
                        "section": section or "Uncategorized",
                        "size": len(full_content),
                    },
                    ensure_ascii=False,
                ),
            )
        except Exception as exc:
            return ToolResult(tool_use_id="", content=json.dumps({"success": False, "error": str(exc)}), is_error=True)

    def is_read_only(self, input: dict[str, Any] | None = None) -> bool:
        return False

    def is_concurrency_safe(self, input: dict[str, Any] | None = None) -> bool:
        return False

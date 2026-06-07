from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    from open_agent_sdk.types import BaseTool, ToolContext, ToolInputSchema, ToolResult
except ModuleNotFoundError:  # pragma: no cover - editable installs expose open_agent_sdk directly.
    from vendor.open_agent_sdk.types import BaseTool, ToolContext, ToolInputSchema, ToolResult

from app.analyzer.repo_map import build_core_signatures, build_directory_tree_only, build_module_details
from app.analyzer.service import load_symbols


class RepoMapToolError(RuntimeError):
    pass


class GetDirectoryTreeTool(BaseTool):
    _name = "get_directory_tree"
    _description = (
        "Get the project directory tree as a pure structure without symbol bodies. "
        "This is Layer 1 of the progressive repo map and is used to establish the global module skeleton."
    )
    _input_schema = ToolInputSchema(properties={}, required=[])

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir

    def is_read_only(self, input: dict[str, Any] | None = None) -> bool:
        return True

    def is_concurrency_safe(self, input: dict[str, Any] | None = None) -> bool:
        return True

    async def call(self, input: dict[str, Any], context: ToolContext) -> ToolResult:
        try:
            symbols = load_symbols(self.cache_dir)
            output = build_directory_tree_only(symbols)
            return ToolResult(tool_use_id="", content=output.content)
        except Exception as exc:
            return ToolResult(tool_use_id="", content=f"Failed to generate directory tree: {exc}", is_error=True)


class GetCoreSignaturesTool(BaseTool):
    _name = "get_core_signatures"
    _description = (
        "Get signatures from highly referenced core files. This is Layer 2 of the progressive repo map "
        "and helps understand key API boundaries."
    )
    _input_schema = ToolInputSchema(
        properties={
            "threshold": {
                "type": "number",
                "description": "Reference threshold. Files with reference count >= threshold are included. Default: 5.",
            }
        },
        required=[],
    )

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir

    def is_read_only(self, input: dict[str, Any] | None = None) -> bool:
        return True

    def is_concurrency_safe(self, input: dict[str, Any] | None = None) -> bool:
        return True

    async def call(self, input: dict[str, Any], context: ToolContext) -> ToolResult:
        try:
            symbols = load_symbols(self.cache_dir)
            threshold = int(input.get("threshold", 5))
            output = build_core_signatures(symbols, threshold)
            return ToolResult(
                tool_use_id="",
                content=json.dumps(
                    {
                        "coreSignatures": output.content,
                        "coreFiles": output.files,
                        "threshold": output.threshold,
                        "coreFileCount": len(output.files),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
            )
        except Exception as exc:
            return ToolResult(tool_use_id="", content=f"Failed to generate core signatures: {exc}", is_error=True)


class GetModuleDetailsTool(BaseTool):
    _name = "get_module_details"
    _description = (
        "Get the full repo-map details for a specific module path. This is Layer 3 of the progressive "
        "repo map and is used for deep module analysis."
    )
    _input_schema = ToolInputSchema(
        properties={
            "modulePath": {
                "type": "string",
                "description": "Module path, for example packages/auth/src/ or backend/app/services/.",
            }
        },
        required=["modulePath"],
    )

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir

    def is_read_only(self, input: dict[str, Any] | None = None) -> bool:
        return True

    def is_concurrency_safe(self, input: dict[str, Any] | None = None) -> bool:
        return True

    async def call(self, input: dict[str, Any], context: ToolContext) -> ToolResult:
        try:
            module_path = str(input["modulePath"])
            symbols = load_symbols(self.cache_dir)
            output = build_module_details(symbols, module_path)
            if output.fileCount == 0:
                return ToolResult(tool_use_id="", content=output.content, is_error=True)
            return ToolResult(tool_use_id="", content=output.content)
        except KeyError:
            return ToolResult(tool_use_id="", content="modulePath is required.", is_error=True)
        except Exception as exc:
            return ToolResult(tool_use_id="", content=f"Failed to generate module details: {exc}", is_error=True)


def create_repo_map_tools(cache_dir: Path) -> list[BaseTool]:
    return [
        GetDirectoryTreeTool(cache_dir),
        GetCoreSignaturesTool(cache_dir),
        GetModuleDetailsTool(cache_dir),
    ]

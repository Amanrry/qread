from __future__ import annotations

import time
from dataclasses import asdict, is_dataclass
from typing import Any, Awaitable, Callable

try:
    from open_agent_sdk import AgentOptions, create_agent
    from open_agent_sdk.types import BaseTool, SDKMessageType, SDKResultStatus, TokenUsage
except ModuleNotFoundError:  # pragma: no cover
    from vendor.open_agent_sdk import AgentOptions, create_agent
    from vendor.open_agent_sdk.types import BaseTool, SDKMessageType, SDKResultStatus, TokenUsage

from app.core.config import QreadConfig
from app.orchestrator.types import RepoJobContext
from app.agents.prompts.system import system_prompt_for

EmitFn = Callable[[str, dict[str, Any]], Awaitable[None]]


class AgentExecutionError(RuntimeError):
    pass


class AgentRunResult:
    def __init__(self, *, duration_ms: int, token_usage: dict[str, int] | None = None):
        self.duration_ms = duration_ms
        self.token_usage = token_usage or {}


async def run_qread_agent(
    *,
    context: RepoJobContext,
    config: QreadConfig,
    tools: list[BaseTool],
    prompt: str,
    max_turns: int = 30,
    allowed_tool_names: list[str] | None = None,
    emit: EmitFn | None = None,
    event_prefix: str = "agent",
) -> AgentRunResult:
    start = time.monotonic()
    allowed = allowed_tool_names or [tool.name for tool in tools]
    api_type = _api_type_for_provider(config.llm.provider, config.llm.model)
    agent = create_agent(
        AgentOptions(
            model=config.llm.model,
            api_key=config.llm.api_key,
            base_url=config.llm.base_url,
            api_type=api_type,
            cwd=str(context.repo_root),
            tools=tools,
            system_prompt=system_prompt_for(config.doc_language),
            max_turns=max_turns,
            permission_mode="bypassPermissions",
            include_partial_messages=True,
            allowed_tools=allowed,
        )
    )

    total_usage: dict[str, int] | None = None
    if emit:
        await emit(f"{event_prefix}_requesting", {"usage": total_usage})

    try:
        async for event in agent.query(prompt):
            if event.type == SDKMessageType.PARTIAL:
                if emit:
                    await emit(f"{event_prefix}_responding", {"usage": total_usage})
                continue

            if event.type == SDKMessageType.ASSISTANT:
                if event.usage:
                    total_usage = _usage_to_dict(event.usage)
                for block in event.content_blocks:
                    if getattr(block, "type", None) and str(block.type).endswith("TOOL_USE"):
                        if emit:
                            await emit(
                                f"{event_prefix}_tool_start",
                                {
                                    "toolName": block.name,
                                    "toolInput": str(block.input)[:300],
                                    "usage": total_usage,
                                },
                            )
                continue

            if event.type == SDKMessageType.TOOL_RESULT:
                if emit:
                    await emit(
                        f"{event_prefix}_tool_result",
                        {
                            "toolName": event.tool_name,
                            "output": str(event.result_content)[:500],
                            "isError": event.is_error,
                            "usage": total_usage,
                        },
                    )
                continue

            if event.type == SDKMessageType.RESULT:
                if event.total_usage:
                    total_usage = _usage_to_dict(event.total_usage)
                duration_ms = int((time.monotonic() - start) * 1000)
                if event.status == SDKResultStatus.SUCCESS:
                    if emit:
                        await emit(f"{event_prefix}_complete", {"usage": total_usage, "durationMs": duration_ms})
                    return AgentRunResult(duration_ms=duration_ms, token_usage=total_usage)
                error = event.status.value if event.status else "unknown agent error"
                if emit:
                    await emit(f"{event_prefix}_error", {"error": error, "durationMs": duration_ms})
                raise AgentExecutionError(error)
    finally:
        await agent.close()

    return AgentRunResult(duration_ms=int((time.monotonic() - start) * 1000), token_usage=total_usage)


def _api_type_for_provider(provider: str, model: str) -> str:
    provider_l = (provider or "").lower()
    if provider_l in {"anthropic", "claude"}:
        return "anthropic-messages"
    if model.startswith("claude-"):
        return "anthropic-messages"
    return "openai-completions"


def _usage_to_dict(usage: TokenUsage) -> dict[str, int]:
    if is_dataclass(usage):
        return asdict(usage)
    return {
        "input_tokens": getattr(usage, "input_tokens", 0),
        "output_tokens": getattr(usage, "output_tokens", 0),
    }

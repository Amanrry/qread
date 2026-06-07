from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator
from uuid import uuid4

from app.api.schemas import GenerateWikiRequest, JobStatus
from app.core.paths import QreadPaths
from app.orchestrator.types import RepoJobContext
from app.orchestrator.workflow import run_generate_wiki_workflow
from app.services.repo_service import RepoService


TERMINAL_STATES = {"completed", "failed", "cancelled"}


@dataclass
class JobRecord:
    context: RepoJobContext
    status: JobStatus


class JobManager:
    def __init__(self, *, paths: QreadPaths, repo_service: RepoService):
        self.paths = paths
        self.repo_service = repo_service
        self._jobs: dict[str, JobRecord] = {}
        self._listeners: dict[str, list[asyncio.Queue[dict[str, Any]]]] = {}
        self._cancelled: set[str] = set()
        self.paths.ensure_base_dirs()

    async def create_job(self, request: GenerateWikiRequest) -> JobRecord:
        job_id = f"job_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid4().hex[:8]}"
        context = self.repo_service.build_context(job_id=job_id, repo_input=request.repo_url, branch=request.branch)
        context.job_dir.mkdir(parents=True, exist_ok=True)
        context.cache_dir.mkdir(parents=True, exist_ok=True)
        context.wiki_dir.mkdir(parents=True, exist_ok=True)

        now = datetime.now(timezone.utc)
        status = JobStatus(
            job_id=job_id,
            repo_id=context.repo_id,
            status="pending",
            phase=None,
            progress=0,
            error=None,
            created_at=now,
            updated_at=now,
        )
        record = JobRecord(context=context, status=status)
        self._jobs[job_id] = record
        self._write_status(record)
        return record

    def get_status(self, job_id: str) -> JobStatus | None:
        if job_id in self._jobs:
            return self._jobs[job_id].status
        status_path = self.paths.job_dir(job_id) / "status.json"
        if not status_path.is_file():
            return None
        with status_path.open("r", encoding="utf-8") as file:
            return JobStatus.model_validate(json.load(file))

    async def cancel_job(self, job_id: str) -> JobStatus | None:
        status = self.get_status(job_id)
        if status is None:
            return None
        self._cancelled.add(job_id)
        await self._set_status(job_id, status="cancelled", phase="cancelled", error=None, progress=status.progress)
        await self.emit(job_id, "job_cancelled", {"job_id": job_id})
        return self.get_status(job_id)

    async def run_job(self, context: RepoJobContext, *, force: bool = False) -> None:
        try:
            await self._set_status(context.job_id, status="running", phase="starting", progress=0)
            await run_generate_wiki_workflow(
                context,
                repo_service=self.repo_service,
                emit=lambda event, data: self.emit(context.job_id, event, data),
                is_cancelled=lambda: context.job_id in self._cancelled,
                force=force,
            )
            if context.job_id not in self._cancelled:
                await self._set_status(context.job_id, status="completed", phase="completed", progress=1)
        except asyncio.CancelledError:
            await self._set_status(context.job_id, status="cancelled", phase="cancelled")
            await self.emit(context.job_id, "job_cancelled", {"job_id": context.job_id})
        except Exception as exc:
            message = str(exc)
            await self._set_status(context.job_id, status="failed", phase="failed", error=message)
            self._write_error(context.job_dir, message)
            await self.emit(context.job_id, "job_failed", {"job_id": context.job_id, "error": message})

    async def emit(self, job_id: str, event: str, data: dict[str, Any]) -> None:
        payload = {
            "id": uuid4().hex,
            "event": event,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self._append_event(job_id, payload)
        for queue in list(self._listeners.get(job_id, [])):
            await queue.put(payload)

        phase = data.get("phase")
        if event == "phase" and isinstance(phase, str):
            await self._set_status(job_id, status="running", phase=phase)
        elif event.endswith("_started"):
            await self._set_status(job_id, status="running", phase=event.removesuffix("_started"))

    async def event_stream(self, job_id: str) -> AsyncIterator[str]:
        for payload in self._read_events(job_id):
            yield format_sse(payload)

        status = self.get_status(job_id)
        if status and status.status in TERMINAL_STATES:
            return

        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._listeners.setdefault(job_id, []).append(queue)
        try:
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=15)
                    yield format_sse(payload)
                    status = self.get_status(job_id)
                    if status and status.status in TERMINAL_STATES:
                        return
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            listeners = self._listeners.get(job_id, [])
            if queue in listeners:
                listeners.remove(queue)

    async def _set_status(
        self,
        job_id: str,
        *,
        status: str,
        phase: str | None = None,
        progress: float | None = None,
        error: str | None = None,
    ) -> None:
        record = self._jobs.get(job_id)
        current = record.status if record else self.get_status(job_id)
        if current is None:
            return
        updated = current.model_copy(
            update={
                "status": status,
                "phase": phase if phase is not None else current.phase,
                "progress": progress if progress is not None else current.progress,
                "error": error,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        if record:
            record.status = updated
            self._write_status(record)
        else:
            status_path = self.paths.job_dir(job_id) / "status.json"
            status_path.parent.mkdir(parents=True, exist_ok=True)
            with status_path.open("w", encoding="utf-8") as file:
                json.dump(updated.model_dump(mode="json"), file, ensure_ascii=False, indent=2)

    def _write_status(self, record: JobRecord) -> None:
        status_path = record.context.job_dir / "status.json"
        status_path.parent.mkdir(parents=True, exist_ok=True)
        with status_path.open("w", encoding="utf-8") as file:
            json.dump(record.status.model_dump(mode="json"), file, ensure_ascii=False, indent=2)

    def _append_event(self, job_id: str, payload: dict[str, Any]) -> None:
        events_path = self.paths.job_dir(job_id) / "events.jsonl"
        events_path.parent.mkdir(parents=True, exist_ok=True)
        with events_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def _read_events(self, job_id: str) -> list[dict[str, Any]]:
        events_path = self.paths.job_dir(job_id) / "events.jsonl"
        if not events_path.is_file():
            return []
        events = []
        with events_path.open("r", encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    events.append(json.loads(line))
        return events

    def _write_error(self, job_dir: Path, message: str) -> None:
        with (job_dir / "error.log").open("a", encoding="utf-8") as file:
            file.write(message + "\n")


def format_sse(payload: dict[str, Any]) -> str:
    lines = [
        f"id: {payload['id']}",
        f"event: {payload['event']}",
        f"data: {json.dumps(payload['data'], ensure_ascii=False)}",
        "",
        "",
    ]
    return "\n".join(lines)

from __future__ import annotations

import asyncio
from typing import Any

from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_resolve_repo(client: TestClient) -> None:
    response = client.get("/api/repos/resolve", params={"repo": "cyl6/deer-flow_2", "branch": "main"})

    assert response.status_code == 200
    assert response.json()["repo_id"] == "github.com__cyl6__deer-flow_2__main"


def test_generate_wiki_creates_job(client: TestClient, monkeypatch) -> None:
    async def fake_run_job(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(client.app.state.job_manager, "run_job", fake_run_job)

    response = client.post("/api/wiki/generate", json={"repo_url": "cyl6/deer-flow_2", "branch": "main"})

    assert response.status_code == 200
    body = response.json()
    assert body["repo_id"] == "github.com__cyl6__deer-flow_2__main"
    assert body["events_url"].startswith("/api/jobs/")

    job_response = client.get(f"/api/jobs/{body['job_id']}")
    assert job_response.status_code == 200
    assert job_response.json()["status"] == "pending"

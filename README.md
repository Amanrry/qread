# Qread

Qread generates an LLM-written, browsable Wiki for any GitHub repository. Give it a repo (for example `owner/repo` or a GitHub URL), and the backend clones the source, analyzes its structure, builds a Wiki blueprint (table of contents), and runs page agents to write the documentation in the background. A React frontend shows live generation progress and renders the finished Wiki with a navigation tree, table of contents, Mermaid diagrams, syntax-highlighted code, and clickable source citations.

## Features

- **Repository input** – `owner/repo`, GitHub HTTPS URLs (including `/tree/<branch>` links), or zread.ai repo URLs.
- **Background pipeline** – clone → analyze → blueprint → page generation, executed on a worker thread so progress can be streamed while the API stays responsive.
- **Live progress** – phase list, per-page state, and counts exposed via a REST progress endpoint and an SSE event stream; the UI also polls and caches the last known progress so a refresh recovers state.
- **Progressive repo map tools** – agents inspect the repository through layered tools (`get_directory_tree`, `get_core_signatures`, `get_module_details`) backed by a static analysis cache, plus `Read`, `Glob`, `Grep`, and read-only `Bash`.
- **Wiki reader** – sidebar tree grouped by section/group, in-page TOC, GFM tables, code highlighting, Mermaid rendering, and a source modal that opens `Sources:` links at the cited line range.
- **Safety rails** – agents can only run read-only Bash commands; Wiki output is written inside the Wiki directory; forced regeneration clears only the current Wiki output.

## Repository Layout

```text
.
├── backend/                  # FastAPI backend (Python 3.10+)
│   ├── app/
│   │   ├── main.py           # App factory and router wiring
│   │   ├── agents/           # Blueprint, page, and onboarding agents + prompts + tools
│   │   ├── analyzer/         # File scanning, parsing, symbol manifest, repo map
│   │   ├── api/              # FastAPI routes and Pydantic schemas
│   │   ├── core/             # Config, paths, errors, logging
│   │   ├── orchestrator/     # Generation workflow and job context
│   │   └── services/         # JobManager, RepoService, WikiService
│   ├── scripts/              # CLI end-to-end generation script
│   ├── tests/                # Pytest suite
│   └── vendor/               # Vendored open_agent_sdk runtime
└── front/                    # Vite + React + TypeScript frontend
    ├── src/
    │   ├── api/              # Backend HTTP client
    │   ├── components/       # Sidebar, TOC, Markdown/Mermaid renderer, source modal
    │   ├── pages/            # Home, job progress, Wiki reader
    │   └── utils/            # SSE, source reference parsing, tree building, storage
    ├── index.html
    └── package.json
```

Project-level tooling (Docker Compose, Dockerfiles, `qread.example.yaml`, and the Chinese project overview README) lives in the workspace root, one directory above this repository.

## How It Works

1. **Create job** – `POST /api/wiki/generate` validates the repo input, derives a stable `repo_id` (`<host>__<owner>__<repo>__<branch>`, e.g. `github.com__owner__repo__main`), and starts a background worker.
2. **Clone** – `RepoService` clones or updates the repository (shallow, single branch) into the workspace `.qread/` directory.
3. **Analyze** – `analyzer` scans source files, parses symbols (Python via `ast`, JavaScript/TypeScript, Go, Rust, Java/C# via regex), builds a dependency graph, directory tree, core-file signatures, and a repo map, and caches them as JSON.
4. **Blueprint** – the blueprint agent uses the repo-map tools and writes `wiki.json` (the page catalog) via `generate_blueprint`, optionally validating `associatedFiles` with `validate_blueprint`.
5. **Pages** – page agents run concurrently (bounded by `concurrency.max_concurrent`). Each page agent receives the catalog context, its associated files, and repo-map tools, and writes Markdown through `write_page`. Special onboarding pages use a dedicated prompt.
6. **Progress** – every step emits events (`phase`, `repo_cloned`, `analyze_completed`, `blueprint_completed`, `page_started`, `page_completed`, `page_error`, …) to `events.jsonl` and to connected SSE clients. `GET /api/jobs/{job_id}/progress` aggregates them into phase and per-page state.

## Runtime Data

All generated data is written under `.qread/` in the workspace root (controlled by the `QREAD_ROOT` environment variable; when unset it defaults to the directory containing the `qread` checkout):

```text
.qread/
├── repos/<repo_id>/source/   # Cloned repository checkout
├── repos/<repo_id>/meta.json # Repo URL, branch, commit
├── cache/<repo_id>/          # Analysis cache (manifest, symbols, repo map, …)
├── jobs/<job_id>/            # status.json, events.jsonl, error.log
└── wiki/<repo_id>/           # wiki.json + generated Markdown pages
```

`.qread/` is git-ignored; delete it to reset all generated state.

## Requirements

- Python 3.10+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20+ and npm
- Git on `PATH` (the backend shells out to `git`)
- For Docker deployment: Docker Desktop or Docker Engine with Compose

## Configuration

Create `qread.yaml` in the workspace root (lookup order: `<root>/qread.yaml`, `<root>/qread/qread.yaml`, `<root>/qread/backend/qread.yaml`). See `qread.example.yaml` in the workspace root:

```yaml
language: zh
doc_language: zh

llm:
  provider: openai-compatible   # "anthropic"/"claude" or "claude-*" model uses Anthropic Messages; otherwise OpenAI-compatible
  model: your-model-name
  api_key: your-api-key
  base_url: https://your-model-endpoint/v1

concurrency:
  max_concurrent: 5             # Maximum pages generated in parallel
  max_retries: 3
```

| Field | Description |
| --- | --- |
| `language` | Declared system/UI language (currently descriptive; not read by the backend). |
| `doc_language` | Language of the generated Wiki; `zh` and `en` select the matching system prompt. |
| `llm.provider` / `llm.model` | Model provider and model name used by the agents. |
| `llm.api_key` | API key for the model endpoint. |
| `llm.base_url` | Base URL of the OpenAI-compatible (or Anthropic) endpoint. |
| `concurrency.max_concurrent` | Page-agent concurrency limit (semaphore around page generation). |
| `concurrency.max_retries` | Declared retry budget (validated in config, not yet enforced by the page runner). |

`qread.yaml` contains a secret API key. It is git-ignored at the workspace root — never commit it.

## Running Locally

### Backend

```bash
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check it is up:

```bash
curl http://127.0.0.1:8000/api/health
# {"status":"healthy","service":"qread-backend","qread_root":"..."}
```

Set `QREAD_ROOT` to point the backend at a different workspace root:

```bash
QREAD_ROOT=/path/to/workspace uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd front
npm install
npm run dev
```

The dev server listens on `http://127.0.0.1:5173` and proxies `/api` to `http://localhost:8000`.

| Variable | Purpose |
| --- | --- |
| `VITE_BACKEND_URL` | Target for the Vite dev proxy (default `http://localhost:8000`). |
| `VITE_API_BASE_URL` | Base URL used by the browser for API requests (default `/api`). |

### Command-line generation

You can run the full pipeline without the HTTP server:

```bash
cd backend
uv run python scripts/e2e_generate_wiki.py owner/repo --branch main
```

### Docker Compose (workspace root)

From the workspace root (which holds `docker-compose.yml`, `docker/`, and `qread.yaml`):

```bash
docker compose up --build
```

- Backend: `http://127.0.0.1:18000` (container port 8000)
- Frontend + `/api` reverse proxy: `http://127.0.0.1:5173`

`qread.yaml` is mounted read-only and `.qread/` is bind-mounted so generated data persists across restarts. Run `docker compose down` to stop; delete `.qread/` to reset.

## API Overview

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Health check. |
| `GET` | `/api/repos/resolve?repo=&branch=` | Normalize a repo input into `repo_id`, URL, owner/repo, branch. |
| `POST` | `/api/wiki/generate` | Create and start a job. Body: `{ "repo_url": "...", "branch": null, "force": false }`. Returns `job_id`, `repo_id`, `events_url`. |
| `GET` | `/api/jobs/{job_id}` | Job status (`pending`, `running`, `completed`, `failed`, `cancelled`). |
| `GET` | `/api/jobs/{job_id}/progress` | Aggregated progress: phases, pages, and counts. |
| `GET` | `/api/jobs/{job_id}/events` | Server-Sent Events stream of job events (with heartbeats). |
| `POST` | `/api/jobs/{job_id}/cancel` | Request cancellation. |
| `GET` | `/api/wiki/{repo_id}/catalog` | Read the generated Wiki catalog (`wiki.json`). |
| `GET` | `/api/wiki/{repo_id}/content/{slug}` | Read one Wiki page's Markdown. |
| `GET` | `/api/wiki/{repo_id}/source?file=&startLine=&endLine=` | Read a source file or line range from the cloned repository. |

## Frontend Routes

| Route | Page |
| --- | --- |
| `/` | Home – enter a repository, branch, and whether to force regeneration; lists recent repos. |
| `/jobs/:jobId` | Generation progress – phases, per-page status, cancel button; auto-opens the Wiki when complete. |
| `/wiki/:repoId/:slug?` | Wiki reader – sidebar tree, article, TOC, source modal. |

## Testing

Backend:

```bash
cd backend
uv run pytest
uv run ruff check app tests
```

Frontend:

```bash
cd front
npm run typecheck
npm run build
```

## Notes and Limitations

- Repository inputs are limited to `owner/repo`, GitHub HTTPS URLs, and zread.ai repo URLs. When no branch is given, `main` is used.
- Analysis is static and heuristic: Python uses `ast`; other supported languages use regex-based symbol extraction; unsupported extensions are skipped. Files larger than 1 MB and common build/vendor/test patterns are ignored.
- Agent `Bash` access is restricted to read-only inspection commands (`ls`, `dir`, `rg`, `grep`, `find`, `git log/show/diff`, …); anything with redirection, chaining, or destructive/executing prefixes is denied.
- The `open_agent_sdk` runtime under `backend/vendor/` is vendored from a reference project; imports prefer an installed `open_agent_sdk` package and fall back to the vendor copy.

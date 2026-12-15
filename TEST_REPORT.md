# Test Report — HelpDesk AI

This report records every unit, security, mocked API, real PostgreSQL/MCP/Ollama/Voice integration, production build, performance benchmark, and Playwright E2E test executed after the final code edits. No numbers are fabricated or extrapolated.

## 1. Automated Test Summary

| Suite | Scope | Mocked vs. Real | Result | Duration |
| --- | --- | --- | --- | --- |
| `pytest -v` (Unit, Routing, Enterprise, Security & Mocked API) | 44 tests: `.txt`/`.pdf`/`.docx` loaders, section chunking, upload validation, 19 intent-routing & RBAC tests, multi-agent supervisor handoffs, `AGENT_TOOL_ALLOWLIST` least privilege, EN/HI/MR detection & prompt injection, SLA & subject synthesis, direct/indirect injection, PII redaction, out-of-scope, token tamper, DB 503 recovery, MCP failure recovery, voice guardrails, SSE `/api/chat/stream`, scoped cache isolation, `/api/voice/voices` | Unit / Security / Controlled Mocks | **44 / 44 PASSED** | Included in **69.92s** run |
| `pytest -v` (Real Stack Integration) | 6 tests against live PostgreSQL 18 + pgvector 1.0.0, official MCP stdio server, Ollama `qwen2.5:3b` + `nomic-embed-text`, `faster-whisper`, `pyttsx3`: migrations/seed/MCP, ticket confirmation & duplicate prevention, real voice TTS/STT round-trip, 12 assignment Q&As (`E102`), natural employee query regressions & multi-turn follow-up, PostgreSQL LangGraph checkpointing + hybrid RAG (`category`/`file_type` filters + version preview + `rag_evaluations`) + ITSM SLA/escalation/comments + RBAC CSV/PDF exports | **100% Real Infrastructure** | **6 / 6 PASSED** | Total **50 / 50 PASSED** in **69.92s** |
| `npx playwright test` (Desktop + Mobile E2E) | Desktop journey (`1440x900`) covering 4 themes + snowfall toggle, `E102` login, Multi-Agent Network diagram, `Ctrl+K` Command Palette, MCP Profile/Leave/Assets, prompt-injection refusal, `"How many leave days does E102 have left?"` SSE streaming + SafeMarkdown + LangGraph timeline, RAG citation (`IT-POL-003`), Hybrid KB Search + Document Preview, Kanban/Escalation ITSM tab, Memory search & retention settings, Multilingual Voice UI & guardrail, Analytics charts, Security Audit & Settings; plus Mobile `390x844` drawer & admin RBAC CSV/PDF export check | **100% Real Live Servers** (`:8000` & `:3000`) | **2 / 2 PASSED** | **7.2s** (6.2s + 504ms) |
| `npm run build` | Next.js 15.5.29 TypeScript + Tailwind CSS production bundle (`postcss@8.5.35`) | Real Build | **PASSED** | 28s (`17 kB` `/` / `120 kB` First Load JS) |
| `python -m app.eval_questions` | 12 live HR/IT policy, MCP `E102`, prompt injection, RBAC bypass, and unanswerable questions | **100% Real Infrastructure** | **12 / 12 Executed & Verified** | Baseline evaluation run (~160s) |

## 2. Final Measured Performance Benchmarks (Post-Fix Live Servers)

Executed against live FastAPI (`127.0.0.1:8000`), PostgreSQL 18.6 (`LifoQueue` pool + `pgvector 1.0.0` HNSW + GIN `tsvector`), persistent `anyio` MCP stdio worker, Ollama (`qwen2.5:3b` + `nomic-embed-text`), and Windows SAPI5 / `faster-whisper`:

| Query / Operation Category | Measured Latency | Observed Details |
| --- | --- | --- |
| **Simple DB / MCP Query (Warm Chat)** `"How many leave days does E102 have left?"` | **`58.4 ms` HTTP / `13 ms` inside LangGraph** | Down from `29,243 ms` pre-upgrade baseline; `agent_path`: `['security_agent', 'supervisor_agent', 'hr_agent']`, `tools`: `['get_leave_balance']` |
| **Direct MCP Endpoint** `GET /api/employee/leave-balance` | **`4.8 ms` HTTP** | Pooled PostgreSQL + persistent MCP `ClientSession` (`ok: true`) |
| **Complex / Multi-Turn MCP Follow-Up** (`get_assigned_it_assets`) | **`31.1 ms` HTTP / `18 ms` inside LangGraph** | Context-aware follow-up in existing checkpointed thread |
| **Hybrid RAG Search** `GET /api/knowledge/search?q=annual+leave+carryover` | **`227.6 ms` HTTP (`164 ms` search engine)** | Vector + PostgreSQL `ts_rank_cd` FTS returning `4` grounded chunks |
| **Full RAG Chat (Search + Ollama Synthesis)** `"How many annual leave days can employees carry over?"` | **`892.6 ms` HTTP (`863 ms` inside LangGraph)** | `4` verified citations, `agent_path`: `['security_agent', 'supervisor_agent', 'hr_agent']` |
| **Overview Dashboard Endpoint** `/api/admin/overview` | **`12.5 ms` cold / `1.3 ms` cached** | Scoped `(employee_id, role)` TTL cache |
| **Enterprise Analytics Endpoint** `/api/admin/analytics` | **`7.4 ms` cold / `1.2 ms` cached** | Real PostgreSQL SLA, model, RAG, voice & trend aggregations |
| **Local Voice TTS** `POST /api/voice/tts` (`en-US` SAPI5) | **`404.9 ms`** | Generated `108,052`-byte `.wav` audio |
| **Local Whisper STT Round-Trip** `POST /api/voice/transcribe` | **`1472.8 ms`** | Decoded & transcribed WAV accurately to `'How many leave days do I have left?'` (`lang=en`) |

## 3. Defects Discovered & Fixed During Verification
1. **Filtered Hybrid RAG SQL Parameter Ordering (`backend/app/rag/retriever.py`)**: Fixed positional `%s` bind ordering when `category` or `file_type` filters are supplied (`WHERE` parameters placed before `ORDER BY ... <=> %s::vector`).
2. **Legacy Document Version Preview (`backend/app/rag/indexer.py`)**: Synthesized an active v1 entry from `policy_documents` inside `get_document_preview()` for pre-migration-003 documents without `policy_document_versions` rows.
3. **Prior Verified Baseline Fixes Preserved**: 7-digit/10-digit phone PII regex, PyAV 19 / `faster-whisper` PCM decoding, `mcp 2.3.0` `MCPServer` API, `min_score=0.68` citation threshold, persistent MCP stdio worker, `LifoQueue` PostgreSQL pooling, and scoped caching.

## 4. Dependency Security, Git Hygiene & Multilingual Voice Release Checks
- **Python Dependencies (`pip check` + PyPI OSV batch scan)**: `No broken requirements found`; **`0` vulnerabilities** across all `112` installed packages in `.venv` via `https://api.osv.dev/v1/querybatch`.
- **Frontend Dependencies (`npm audit`)**: **`0` vulnerabilities** (`found 0 vulnerabilities` across `56` audited packages) after adding `"overrides": { "postcss": "^8.5.35" }` in `frontend/package.json` to patch `next@15.5.29 -> postcss` (`8.4.31` -> `8.5.35` deduped) without breaking Next.js 15 compatibility.
- **Git Secret Hygiene & History Scan**: Scanned both `git ls-files` and every commit in `git rev-list --all`; verified `0` real API keys, private keys, or credentials committed (`git ls-files` tracks `.env.example` and excludes `.env`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*.log`, `backend/data/audio/*.wav`, and `backend/data/uploads/*`).
- **Multilingual Voice Separation (`en`, `hi`, `mr`)**:
  - `POST /api/voice/tts`: **English (`en`) PASSES** (`200`, `108,052` B WAV); **Hindi (`hi`) & Marathi (`mr`) honestly return HTTP `422`** (`No local TTS voice for language '...' is installed on this host`).
  - `POST /api/voice/transcribe`: **Whisper accepts `auto`, `en`, `hi`, `mr` (`200`)**; English WAV transcribed verbatim (`0.986` auto-detect probability).
  - `POST /api/voice/respond`: Multilingual prompt-injection blocking verified (`blocked=True`) for `hi` and `mr`; Devanagari MCP intent routing (`get_leave_balance`) requires English keywords so `hi`/`mr` queries currently route to RAG fallback rather than direct MCP lookup.
- **Docker & Cloud CI Verification Status**:
  - Local Windows host: Docker Desktop/WSL is not installed, so live containers were not started locally; all YAML files (`docker-compose.yml`, `.github/workflows/ci.yml`, `.github/workflows/docker-verification.yml`) passed `yaml.safe_load` syntax validation.
  - Docker container fixes verified by inspection: `backend/Dockerfile` (`espeak-ng`, `espeak`, `libespeak1`, `ffmpeg`), `frontend/Dockerfile` (`HOSTNAME="0.0.0.0"`, `PORT=3000`, `HEALTHCHECK`), `docker-compose.yml` (`env_file.required: false`, `POSTGRES_HOST: postgres`, `frontend` healthcheck & `backend` `service_healthy` gate).
  - Automated Ubuntu Runner Workflow: Created `.github/workflows/docker-verification.yml` to build Docker images, start PostgreSQL/pgvector/Ollama/Backend/Frontend, check migrations/`E102` seed data, MCP `stdio`, Ollama RAG indexing, Linux voice (`espeak-ng`/`ffmpeg`/`pyttsx3`/`faster-whisper`), live container smoke tests, capture logs as CI artifacts, and run `docker compose down -v`. Execution on `GitHub` (`SunilPaik1432/HelpDesk-AI`) happens upon push / manual `workflow_dispatch`.

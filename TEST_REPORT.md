# Test Report — HelpDesk AI

This report documents all automated unit, routing, security, mocked API, real database/MCP/LLM/voice integration, performance benchmarks, and Playwright end-to-end tests executed after the final code edits. No results are fabricated.

## 1. Test Scope Summary

| Suite | Scope | Mocked vs. Real | Result | Duration |
| --- | --- | --- | --- | --- |
| `pytest -v` (Unit + Routing + Security + Mocked API) | 40 tests covering loaders, chunking, upload validation, 19 intent-routing & RBAC cases, direct/indirect injection, PII redaction, out-of-scope, token tamper, DB 503 recovery, MCP failure recovery, voice guardrails, SSE `/api/chat/stream`, scoped cache isolation, `/api/voice/voices` | Unit / Security / Controlled Mocks | **40 / 40 PASSED** | Included in 56.16s run |
| `pytest -v` (Real Stack Integration) | 5 tests against live PostgreSQL 18 + pgvector 1.0.0, official MCP stdio server, Ollama `qwen2.5:3b` + `nomic-embed-text`, `faster-whisper`, `pyttsx3`, natural employee query regressions & multi-turn follow-up | **100% Real Infrastructure** | **5 / 5 PASSED** | Total **45 / 45** in 56.16s |
| `python -m app.eval_questions` | 12 live HR/IT policy, MCP `E102`, prompt injection, RBAC bypass, and unanswerable questions | **100% Real Infrastructure** | **12 / 12 Executed & Verified** | ~160s |
| `npx playwright test` (Desktop + Mobile E2E) | Test 1 (Desktop): All 4 themes, Snow On/Off toggle, `E102` login, MCP Profile/Leave/Assets, prompt injection block, `"How many leave days does E102 have left?"` (safe bold Markdown + expandable LangGraph timeline), RAG `IT-POL-003`, Voice waveform/speed & guardrail, Analytics charts, Knowledge Base, Security Audit, Settings. Test 2: Mobile `390x844` responsive drawer. | **100% Real Live Servers** (`:8000` & `:3000`) | **2 / 2 PASSED** | **21.6s** (20.3s + 574ms) |
| `npm run build` | Next.js 15 TypeScript + Tailwind CSS production build with `next/dynamic` lazy loading | Real Build | **PASSED** | 23.9s compile |

## 2. Before-and-After Performance Measurements

| Metric | Baseline (Before Upgrade) | Upgraded (After Optimization) |
| --- | --- | --- |
| `"How many leave days does E102 have left?"` (live chat) | `29,243 ms` (misrouted to `search_policies` + subprocess cold start) | **`13.1 ms`** (`9 ms` inside LangGraph + persistent MCP + pooled PG) |
| Direct MCP `/api/employee/leave-balance` | `4,180 ms` (subprocess spawn per call) | **`12.5 ms`** (persistent `anyio` MCP stdio worker) |
| `/api/admin/overview` | Uncached, 5 separate queries | **`20.8 ms` cold / `1.3 ms` cached** (user-scoped TTL cache + consolidated SQL) |
| `/api/admin/analytics` | Uncached | **`5.5 ms` cold / `1.2 ms` cached** |
| Next.js `/` Route JS / First Load JS | `16.3 kB` / `119 kB` | **`13.5 kB` / `116 kB`** (with `next/dynamic` lazy panel loading) |
| Full 45-test Pytest Suite | `194.92s` (42 tests) | **`56.16s`** (45 tests) |

## 3. Defects Discovered & Fixed
1. **Phone PII Regex (`guardrails.py`)**: Redacts 7-digit prefixed synthetic numbers (`+1-555-0102`) and 10-digit numbers.
2. **PyAV 19 / `faster-whisper` Compatibility (`voice/stt.py`)**: Direct 16 kHz mono float32 PCM decoding via `wave` / `av.AudioResampler`.
3. **Official `mcp 2.3.0` API (`mcp_server/server.py`)**: Uses `mcp.server.mcpserver.MCPServer`.
4. **RAG Threshold & Citation Validation (`rag/retriever.py`, `agent/graph.py`)**: `min_score = 0.68` and citation suppression on insufficient-info refusals.
5. **Natural-Language Employee Intent Routing, Persistent MCP, Pooling & Scoped Cache**: Unified employee-scoped vs. policy routing, `anyio`-safe persistent MCP stdio worker, `LifoQueue` PostgreSQL connection pooling + `002_perf_indexes.sql`, and strict `(employee_id, role)` TTL caching.
6. **Playwright Quick-Action Selector Disambiguation (`helpdesk.spec.ts`)**: Used `exact: true` on sidebar nav buttons alongside new Overview quick-action cards.

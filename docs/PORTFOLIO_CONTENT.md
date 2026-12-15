# Portfolio & Application Content — HelpDesk AI

**Project Name:** HelpDesk AI — Enterprise Agentic HR & IT Support Platform  
**Repository:** https://github.com/SunilPaik1432/HelpDesk-AI  
**Release:** https://github.com/SunilPaik1432/HelpDesk-AI/releases/tag/v1.0.0  
**Loom Demo Video:** `<LOOM_DEMO_URL_HERE>` *(Placeholder until recording is uploaded)*

---

## 1. Professional LinkedIn Project Description (Featured Project Section)
Built **HelpDesk AI**, an enterprise multi-agent HR & IT Support platform combining **FastAPI**, **PostgreSQL-checkpointed LangGraph**, the **official Python MCP SDK**, **PostgreSQL 18 + `pgvector` Hybrid RAG**, local **Ollama** inference, local **Whisper STT + WAV TTS**, and a **Next.js 15 / TypeScript / Tailwind CSS** dashboard. Engineered 5 specialized agents (`security`, `supervisor`, `hr`, `it`, `ticket`) with least-privilege MCP tool allowlists, multilingual prompt-injection defense (`en`/`hi`/`mr`), deterministic RBAC outside the LLM, human-in-the-loop ITSM ticketing with SLA tracking, and automated testing (**50/50 Pytest** unit/security/real-stack integration tests & Playwright desktop/mobile E2E).

---

## 2. LinkedIn Project Announcement Post
Excited to share **HelpDesk AI (v1.0.0)** — an end-to-end **Enterprise Agentic HR & IT Support Platform** built for grounded policy answers, real-time employee self-service, and deterministic AI security.

Key engineering highlights:
- **Multi-Agent LangGraph Orchestration**: 5 coordinated agents (`security_agent` -> `supervisor_agent` -> `hr_agent` / `it_agent` / `ticket_agent`) with PostgreSQL-backed checkpointing isolated per employee thread.
- **Official Python MCP Server + PostgreSQL**: Exposed 8 parameterized SQL tools over persistent `stdio` JSON-RPC for live leave balances, IT asset inventory, profiles, and human-approved ITSM ticket management.
- **Hybrid RAG & Citations**: Paired `pgvector` HNSW cosine search (`nomic-embed-text`) with PostgreSQL `tsvector` FTS ranking, document versioning, and strict citation/insufficient-info validation.
- **Security-First Design**: Deterministic 3-layer RBAC, direct & indirect prompt-injection defense (including Hindi/Marathi checks), PII/secret redaction, PostgreSQL persistent rate limiting, and audit trails applied identically across text chat and local Whisper voice input.
- **Verified Quality**: 50/50 Pytest tests (unit, security, and live PostgreSQL/MCP/Ollama/Voice integration), Playwright desktop & mobile E2E tests, and zero dependency vulnerabilities (`npm audit` & Python OSV scan).

GitHub Repository: https://github.com/SunilPaik1432/HelpDesk-AI  
Release v1.0.0: https://github.com/SunilPaik1432/HelpDesk-AI/releases/tag/v1.0.0  
Demo Walkthrough: `<LOOM_DEMO_URL_HERE>`

#AIEngineering #LangGraph #MCP #PostgreSQL #pgvector #FastAPI #NextJS #RAG #AISecurity

---

## 3. Resume Project Description (ATS & Concise Bullet Format)
**HelpDesk AI — Enterprise Agentic HR & IT Support Platform** | *Python, FastAPI, LangGraph, MCP SDK, PostgreSQL (pgvector), Next.js, Docker*
- Architected a 5-agent **LangGraph** platform backed by custom **PostgreSQL** checkpointing (`employee_id:conversation_id` isolation), reducing warm MCP employee database lookup latency from `29.2s` to **`58.4 ms` HTTP (`13 ms` inside LangGraph)** via deterministic routing, persistent `stdio` MCP worker reuse, and pooled `psycopg3` connections.
- Built an **official Python MCP server** (8 parameterized SQL tools) and **Hybrid RAG pipeline** (`pgvector` HNSW + PostgreSQL `tsvector` FTS) across `.txt`, `.pdf`, and `.docx` policies with SHA-256 duplicate/version tracking and verified citation validation.
- Enforced defense-in-depth AI security outside the LLM—deterministic 3-layer RBAC, English/Hindi/Marathi prompt-injection defense, indirect chunk sanitization, PII/secret redaction, PostgreSQL rate limiting, and human-approved ITSM ticketing with SLA/Kanban tracking—across SSE chat and local `faster-whisper` voice pipelines.
- Verified with **50/50 Pytest tests** (real PostgreSQL, MCP, Ollama, and Whisper/TTS integration), **Playwright E2E** (desktop & mobile), zero `npm audit`/OSV dependency vulnerabilities, and a full Ubuntu Docker Compose verification CI workflow.

---

## 4. GitHub Repository Short Description ("About" Field)
Enterprise multi-agent HR & IT Support platform powered by LangGraph, Official Python MCP SDK, PostgreSQL + pgvector Hybrid RAG, local Ollama, Whisper voice assistant, deterministic AI security guardrails, and Next.js 15.

---

## 5. GoAified AI Agent Engineer Intern Application Response
I built **HelpDesk AI**, an enterprise agentic HR and IT support platform fulfilling all core and bonus requirements with FastAPI, LangGraph, the official Python MCP SDK, PostgreSQL + `pgvector`, local Ollama (`qwen2.5:3b` + `nomic-embed-text`), local `faster-whisper` / `pyttsx3` voice processing, and Next.js 15. Every request runs deterministically through a security-first multi-agent workflow enforcing RBAC independent of the LLM, hybrid vector + keyword RAG with verifiable policy citations and strict insufficient-information refusals, real parameterized PostgreSQL tools via MCP `stdio` (covering profiles, leave balances for `E102`, departments, IT assets, policy search, and human-confirmed ticket creation with duplicate prevention), and identical security guardrails on both text and voice channels. All 12 evaluation prompts (including prompt-injection blocks, cross-employee RBAC denial, and unanswerable policy refusal), 50 Pytest tests (including real PostgreSQL/MCP/Ollama/Voice integration), and Playwright E2E checks pass cleanly.

- **GitHub Repository:** https://github.com/SunilPaik1432/HelpDesk-AI
- **Release v1.0.0:** https://github.com/SunilPaik1432/HelpDesk-AI/releases/tag/v1.0.0
- **Loom Demo:** `<LOOM_DEMO_URL_HERE>`

---

## 6. Hardest Technical Challenge Explanation
The hardest technical challenge was reconciling **sub-100ms reliable employee database lookups** with **strict security and zero hallucination on compact local LLMs (`qwen2.5:3b`)**. Early manual testing uncovered that natural-language employee queries such as *"How many leave days does E102 have left?"* misrouted to `search_policies` RAG and took `29,243 ms` due to cold subprocess spawns and ambiguous intent heuristics—returning insufficient-information instead of querying PostgreSQL.

I solved this systematically across three layers:
1. **Deterministic Intent & Multi-Agent Routing**: Built an explicit classifier in `supervisor_agent` separating employee-scoped MCP queries from policy RAG/combined queries, backed by parameterized unit tests (`19` routing & RBAC cases) and per-agent tool allowlists (`AGENT_TOOL_ALLOWLIST`).
2. **Deterministic Guardrails Outside the LLM**: Enforced Bearer authentication, cross-employee RBAC checks inside both `auth_and_authz` and MCP `_authorize`, indirect injection sanitization (`sanitize_untrusted_text`), citation matching against retrieved chunk codes, and regex/pattern PII redaction directly in Python nodes.
3. **Runtime Connection & Session Reuse**: Replaced per-call MCP subprocess spawning with a persistent `anyio`-safe `ClientSession` background worker and `LifoQueue` PostgreSQL connection pool—dropping warm `E102` MCP database chat to **`58.4 ms` HTTP (`13 ms` inside LangGraph)** and direct MCP lookups to **`4.8 ms`**.

---

## 7. Future Improvements
- **Local Multilingual Neural TTS Voices**: Integrate offline Indic Piper/Coqui neural voices so Hindi and Marathi responses support spoken WAV playback alongside existing Whisper STT and English SAPI5 TTS.
- **Live Cloud Runner Docker Verification**: Execute [`.github/workflows/docker-verification.yml`](../.github/workflows/docker-verification.yml) on GitHub-hosted Ubuntu runners to validate full `docker compose` builds cleanly in CI.
- **Enterprise Identity & Channel Connectors**: Add OIDC/SAML enterprise SSO and Slack/Microsoft Teams bot adapters backed by the existing MCP + LangGraph engine.
- **Automated RAG Evaluation Benchmarks**: Expand `rag_evaluations` into scheduled golden-dataset faithfulness and answer-relevance regression scoring.

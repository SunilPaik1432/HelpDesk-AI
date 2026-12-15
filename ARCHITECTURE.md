# Architecture — HelpDesk AI

**HelpDesk AI** is an Enterprise Agentic HR & IT Support Platform built with FastAPI, a multi-agent PostgreSQL-checkpointed LangGraph `StateGraph`, the official Python Model Context Protocol (MCP) SDK, PostgreSQL 18 with `pgvector 1.0.0`, local Ollama inference, multilingual `faster-whisper` STT + local `pyttsx3` WAV TTS, and a Next.js 15 / React 19 / TypeScript / Tailwind CSS dashboard.

## System Topology

```mermaid
flowchart LR
    UI["Next.js 15 + React 19 UI (:3000)<br/>4 Themes, Ctrl+K, Kanban, Agent Graph"]
    API["FastAPI Backend (:8000)<br/>Auth/RBAC, Persistent Rate Limit, Exports"]
    LG["Multi-Agent LangGraph StateGraph<br/>Checkpointed in PostgreSQL"]
    MCP["Official MCP SDK Client/Server<br/>(Persistent stdio JSON-RPC Worker)"]
    PG[("PostgreSQL 18 + pgvector 1.0.0<br/>HNSW + tsvector, Checkpoints, ITSM, Audit")]
    LLM["Ollama Local LLM &amp; Embeddings<br/>(qwen2.5:3b / qwen3:4b + nomic-embed-text)"]
    VOICE["Multilingual Voice Stack<br/>(faster-whisper en/hi/mr + pyttsx3 en-US WAV)"]

    UI -->|REST + SSE + Bearer JWT| API
    API --> VOICE
    API --> LG
    LG -->|ClientSession + Tool Allowlists| MCP
    LG -->|ChatOllama / Gemini / OpenAI| LLM
    MCP -->|Pooled Parameterized SQL| PG
    LG -->|Checkpoints, Memory &amp; Audit Logs| PG
    API -->|Document Indexing &amp; Hybrid Search| PG
```

## Multi-Agent LangGraph Workflow (`backend/app/agent/`)

Every chat and voice request traverses the same security-first multi-agent graph backed by `PostgresCheckpointSaver` (`thread_id = f"{employee_id}:{conversation_id}"`):

```mermaid
flowchart TD
    S["START"] --> A["1. auth_and_authz (Security Agent)<br/>Deterministic RBAC &amp; cross-employee ID check"]
    A -->|blocked| L["11. audit_logging"]
    A -->|ok| B["2. input_validation (Security Agent)<br/>Length, normalization, language detect"]
    B -->|blocked| L
    B -->|ok| C["3. injection_detection (Security Agent)<br/>EN/HI/MR direct injection &amp; scope check"]
    C -->|blocked| L
    C -->|ok| SUP["4. supervisor_agent<br/>Classifies intent &amp; selects target domain agent"]
    SUP -->|hr_agent| HR["5a. hr_agent<br/>Allowlist: leave, profile, department, search_policies"]
    SUP -->|it_agent| IT["5b. it_agent<br/>Allowlist: assigned_it_assets, search_policies"]
    SUP -->|ticket_agent| TK["5c. ticket_agent<br/>Allowlist: create_ticket, get_ticket_status, list_employee_tickets"]
    SUP -->|response_only| G["6. grounded_response<br/>Insufficient-info &amp; EN/HI/MR generation"]
    HR --> G
    IT --> G
    TK --> G
    G --> V["7. citation_validation<br/>Verify cited policy codes exist in retrieved chunks"]
    V --> P["8. pii_redaction<br/>Redact emails, phones, SSNs, secrets"]
    P --> L["9. audit_logging<br/>Record agent_path, language, tools, security events"]
    L --> E["END"]
```

### Key Agent Guarantees
- **Per-Agent Least Privilege**: `AGENT_TOOL_ALLOWLIST` strictly limits which MCP tools `hr_agent`, `it_agent`, and `ticket_agent` may call.
- **Deterministic Fast Paths**: Simple database lookups (e.g., `"How many leave days does E102 have left?"`) bypass unnecessary LLM generation and format structured MCP PostgreSQL results deterministically (`13 ms` warm inside LangGraph).
- **Employee-Isolated Checkpointing**: `PostgresCheckpointSaver` prefixes every thread key with `employee_id:` and supports PostgreSQL-backed retention settings (`memory_retention_days`, `summarization_enabled`) plus manual summarization/search/deletion.

## Hybrid RAG Pipeline (`backend/app/rag/`)
1. **Ingestion (`loader.py`)**: Extracts `.txt`, `.pdf` (`pypdf`), and `.docx` (`python-docx`) files, computes SHA-256 checksums, parses policy metadata, and scrubs indirect injections via `sanitize_untrusted_text`.
2. **Duplicate & Version Tracking (`indexer.py`)**: Detects identical checksum duplicates, increments `version` for updated uploads, records `policy_document_versions`, and exposes chunk/version previews (`GET /api/knowledge/documents/{id}/preview`).
3. **Hybrid Retrieval (`retriever.py`)**: Combines `pgvector` HNSW cosine similarity (`nomic-embed-text` 768-dim) with PostgreSQL `ts_rank_cd` full-text search on `document_chunks.tsv` (GIN index `idx_chunks_tsv`), optional `category` / `file_type` filters, confidence scoring, indirect injection sanitization, and `rag_evaluations` telemetry logging.

## Official MCP Architecture (`backend/app/mcp_server/`)
- **Server (`server.py`)**: `MCPServer("helpdesk-ai-mcp")` over `stdio` exposing 8 typed tools (`get_employee_profile`, `get_leave_balance`, `get_employee_department`, `get_assigned_it_assets`, `search_policies`, `create_ticket`, `get_ticket_status`, `list_employee_tickets`).
- **Client (`client.py`)**: Reuses a persistent `anyio` background `stdio_client` + `ClientSession` worker across requests (`4.8 ms` warm direct MCP round-trip).
- **Safety**: Zero raw SQL execution; parameterized `psycopg3` queries over a `LifoQueue` connection pool (`app/db/connection.py`) with independent RBAC inside `_authorize`.

## Multilingual Voice Workflow (`backend/app/voice/`)
1. Browser captures microphone audio or user selects `.wav`/`.webm`/`.mp3`/`.ogg`/`.m4a`.
2. `POST /api/voice/transcribe` runs `faster-whisper` (`base`, `int8` CPU) with automatic or explicit `en`/`hi`/`mr` language selection and transcript normalization.
3. `POST /api/voice/respond` executes `run_helpdesk_agent` with multilingual prompt-injection and RBAC guardrails, saving voice conversations cleanly under `channel='voice'`.
4. `POST /api/voice/tts` / `GET /api/voice/voices` synthesizes local WAV audio via `pyttsx3` when an installed voice matches the reply language (`en-US` on this host), or returns an accurate `tts_note` without fabricating unsupported audio.

## PostgreSQL Schema (`001` + `002` + `003`)
Core + enterprise tables & indexes in `helpdesk_ai`:
- **Identity & RBAC**: `departments`, `employees`, `leave_balances`, `it_assets`
- **ITSM**: `support_tickets` (`sla_hours`, `due_at`, `escalated`, `escalated_reason`, `assigned_team`), `ticket_history`, `ticket_comments`
- **Hybrid RAG**: `policy_documents`, `policy_document_versions`, `document_chunks` (`vector(768)` HNSW + `tsv` `tsvector` GIN), `rag_evaluations`
- **Memory & Governance**: `conversations`, `conversation_messages`, `langgraph_checkpoints`, `langgraph_checkpoint_writes`, `memory_settings`, `agent_execution_logs` (`agent_path`, `language`), `security_audit_logs`, `rate_limit_entries`, `response_feedback`

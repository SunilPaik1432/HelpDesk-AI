# Architecture — HelpDesk AI

**HelpDesk AI** is an Enterprise Agentic HR & IT Support Platform built on FastAPI, LangGraph, the official Python Model Context Protocol (MCP) SDK, PostgreSQL with `pgvector`, local Ollama inference, local Whisper STT + SAPI/pyttsx3 TTS, and a Next.js + React + TypeScript + Tailwind CSS dashboard.

## System Topology

```mermaid
flowchart LR
    UI["Next.js 15 + React + TypeScript UI<br/>(Text Chat, Voice Mic/TTS, Dashboards)"]
    API["FastAPI Backend<br/>(Auth/RBAC, Rate Limit, Upload Validation)"]
    LG["LangGraph StateGraph<br/>(Guardrails -> Intent -> Routing -> Validation -> Audit)"]
    MCP["Official MCP SDK Client/Server<br/>(stdio JSON-RPC Transport)"]
    PG[("PostgreSQL 18 + pgvector<br/>Employees, Assets, Tickets, Chunks, Logs")]
    LLM["Ollama Local LLM &amp; Embeddings<br/>(qwen2.5:3b / qwen3:4b + nomic-embed-text)"]
    VOICE["Local Voice Stack<br/>(faster-whisper STT + pyttsx3 WAV TTS)"]

    UI -->|REST + Bearer Token| API
    API --> VOICE
    API --> LG
    LG -->|stdio_client + ClientSession| MCP
    LG -->|ChatOllama / Gemini / OpenAI| LLM
    MCP -->|Parameterized SQL| PG
    LG -->|Conversation &amp; Audit Logs| PG
    API -->|Document Indexing| LLM
    API -->|Indexed Chunks| PG
```

## LangGraph Workflow

```mermaid
flowchart TD
    S["START"] --> A["1. auth_and_authz<br/>(Deterministic RBAC &amp; cross-employee ID check)"]
    A -->|blocked| L["11. audit_logging"]
    A -->|ok| B["2. input_validation<br/>(Length, normalization, max step guard)"]
    B -->|blocked| L
    B -->|ok| C["3. injection_detection<br/>(Direct injection + out-of-scope check)"]
    C -->|blocked| L
    C -->|ok| D["4. intent_classification<br/>(Policy RAG, MCP queries, Ticket draft/confirm)"]
    D -->|rag| R["5a. rag_tool (MCP search_policies)"]
    D -->|mcp_tools / mcp_and_rag| M["5b. mcp_tool (MCP ClientSession batch)"]
    D -->|ticket_draft| T["5c. ticket_draft (Confirm before create)"]
    D -->|response_only| G["6. grounded_response"]
    R --> G
    M --> G
    T --> G
    G --> V["7. citation_validation<br/>(Verify cited policy codes exist in retrieved chunks)"]
    V --> P["8. pii_redaction<br/>(Redact email, phone, SSN, secrets)"]
    P --> L
    L --> E["END"]
```

## RAG Pipeline (`backend/app/rag/`)
1. **Ingestion (`loader.py`)**: Extracts text from `.txt`, `.pdf` (`pypdf`), and `.docx` (`python-docx`) files, parses policy metadata (`POLICY ID`, `TITLE`, `DEPARTMENT`), and strips suspicious indirect injection directives via `sanitize_untrusted_text`.
2. **Chunking (`chunker.py`)**: Section-aware overlapping chunker (`max_chars=750`, `overlap_chars=120`) preserving numbered policy headers for accurate citations.
3. **Embeddings (`embeddings.py`)**: Calls local Ollama `nomic-embed-text` (`768`-dimensional vectors).
4. **Vector Storage & Retrieval (`indexer.py`, `retriever.py`)**: Persists chunks in PostgreSQL `document_chunks` with an HNSW cosine index (`vector_cosine_ops`), performs hybrid cosine + keyword scoring, enforces `min_score=0.38` for insufficient-information handling, and sanitizes every retrieved chunk prior to LLM synthesis.

## Official MCP Architecture (`backend/app/mcp_server/`)
- **Server (`server.py`)**: `FastMCP("helpdesk-ai-mcp")` running over `stdio` transport exposing 8 typed tools:
  - `get_employee_profile`
  - `get_leave_balance`
  - `get_employee_department`
  - `get_assigned_it_assets`
  - `search_policies`
  - `create_ticket`
  - `get_ticket_status`
  - `list_employee_tickets`
- **Client (`client.py`)**: Uses official `mcp.client.stdio.stdio_client` and `mcp.ClientSession` with timeouts and clean error propagation (`MCPToolError`).
- **Safety**: Zero raw SQL exposure; all queries use `%s` parameterized `psycopg3` SQL and enforce deterministic RBAC (`actor_employee_id == target_employee_id` or `actor_role in {'admin', 'hr_admin', 'it_admin'}`).

## Voice Workflow (`backend/app/voice/`)
1. Browser `MediaRecorder` captures microphone audio (or user uploads `.wav`/`.webm`/`.mp3`/`.ogg`).
2. `POST /api/voice/transcribe` transcribes locally using `faster-whisper` (`base`, `int8` on CPU).
3. User previews/edits transcript and submits to `POST /api/voice/respond`.
4. `POST /api/voice/respond` executes the **exact same** `run_helpdesk_agent` LangGraph workflow and guardrails (`channel="voice"`), then synthesizes spoken WAV output locally via `pyttsx3` (`synthesize_speech_to_wav`).

## PostgreSQL Schema (`001_initial_schema.sql`)
12 core tables: `departments`, `employees`, `leave_balances`, `it_assets`, `support_tickets`, `ticket_history`, `policy_documents`, `document_chunks` (`vector(768)` + HNSW index), `conversations`, `conversation_messages`, `agent_execution_logs`, `security_audit_logs`.

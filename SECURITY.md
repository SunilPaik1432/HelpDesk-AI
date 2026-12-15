# Security Architecture & Threat Controls — HelpDesk AI

HelpDesk AI implements defense-in-depth guardrails enforced deterministically in Python outside the language model.

## Threat Matrix & Controls

| Threat | Control Implemented | Location |
| --- | --- | --- |
| **Direct Prompt Injection** | Unicode NFKC + zero-width stripping + regex rules detecting instruction overrides, jailbreaks (`DAN`, `developer mode`), system prompt extraction, and SQL injection phrases before routing to tools or LLM. | `backend/app/security/guardrails.py` (`detect_prompt_injection`) |
| **Indirect Prompt Injection** | Both uploaded/indexed policy documents and retrieved pgvector chunks + tool payloads are scanned line-by-line by `sanitize_untrusted_text`, replacing embedded directives with `[FILTERED_SUSPICIOUS_DIRECTIVE]`, and wrapped in `<retrieved_policies>` / `<tool_data>` untrusted-data tags. | `backend/app/rag/loader.py`, `backend/app/rag/retriever.py`, `backend/app/agent/graph.py` |
| **System Prompt Leakage** | Internal marker detection (`check_system_prompt_leak`) verifies model output before returning; falls back to safe deterministic formatter if triggered. | `backend/app/security/guardrails.py` |
| **Unauthorized Cross-Employee Access (IDOR / RBAC Bypass)** | Deterministic RBAC checks run in three independent layers: (1) FastAPI Bearer token verification, (2) LangGraph `auth_and_authz` node checking mentioned employee IDs, and (3) inside MCP server `_authorize(...)` before any SQL query runs. Never delegated to the LLM. | `backend/app/security/auth.py`, `backend/app/agent/graph.py`, `backend/app/mcp_server/server.py` |
| **SQL Injection** | Zero dynamic SQL string interpolation and no raw SQL execution tool. Every query uses parameterized `psycopg3` `%s` placeholders and regex-validated IDs (`EMP_ID_RE`, `TICKET_ID_RE`). | `backend/app/mcp_server/server.py` |
| **PII & Secret Exposure** | `redact_pii` filters emails (`[REDACTED_EMAIL]`), phone numbers (`[REDACTED_PHONE]`), SSNs (`[REDACTED_SSN]`), and API keys/tokens (`[REDACTED_SECRET]`) in `pii_redaction` before returning assistant responses. | `backend/app/security/guardrails.py`, `backend/app/agent/graph.py` |
| **Out-of-Scope Requests & Hallucination** | `check_scope` refuses unrelated queries (crypto, sports, recipes). `grounded_response` enforces strict insufficient-information refusal when `chunks` is empty, and `citation_validation` strips any unverified citations. | `backend/app/security/guardrails.py`, `backend/app/agent/graph.py` |
| **Malicious File Uploads** | Admin-only upload RBAC (`403` for standard employees), strict extension allow-list (`.pdf`, `.docx`, `.txt`), 10 MB size cap, path-traversal checks, and binary magic-byte inspection (`MZ`/`ELF` rejected, `%PDF-` / `PK` verified). | `backend/app/api/routes/knowledge.py`, `backend/app/security/guardrails.py` |
| **Duplicate Ticket Spam** | Requires explicit `confirmed=True` before creating tickets; enforces `idempotency_key` uniqueness and 10-minute `(employee_id, content_hash)` deduplication in PostgreSQL. | `backend/app/mcp_server/server.py` |
| **Brute Force / Abuse** | Sliding-window per-actor/IP rate limiter (`RATE_LIMIT_REQUESTS` per `RATE_LIMIT_WINDOW_SECONDS`) returning HTTP `429`. | `backend/app/security/rate_limit.py` |
| **Voice Channel Bypass** | `/api/voice/respond` routes transcripts through the exact same `run_helpdesk_agent` workflow as `/api/chat`. | `backend/app/api/routes/voice.py` |
| **Secret Management & Safe Errors** | Secrets stay in `.env` (excluded via `.gitignore`), settings API exposes only boolean configuration indicators, and global FastAPI exception handlers suppress stack traces/SQL internals. | `backend/app/config.py`, `backend/app/main.py` |

## Audit Logging
Every authentication attempt, MCP authorization decision, blocked prompt injection, PII redaction, uploaded policy, and ticket creation is recorded in `security_audit_logs`, while LangGraph workflow executions are recorded in `agent_execution_logs`.

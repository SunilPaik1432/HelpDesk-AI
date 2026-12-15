# Security Architecture & Threat Controls — HelpDesk AI

HelpDesk AI enforces deterministic, defense-in-depth security controls in Python and PostgreSQL independent of language model behavior.

## Threat Matrix & Controls

| Threat | Control Implemented | Location |
| --- | --- | --- |
| **Direct & Multilingual Prompt Injection** | Unicode NFKC + zero-width stripping + pattern detectors across English, Hindi (Devanagari & transliterated), and Marathi (`multilingual_injection_hi_mr`) detecting instruction overrides, system prompt extraction, jailbreaks, and SQL keywords prior to agent handoff. | `backend/app/security/guardrails.py` |
| **Indirect Prompt Injection** | Policy chunks (at upload/index and retrieval) and tool payloads are sanitized line-by-line via `sanitize_untrusted_text`, replacing directives with `[FILTERED_SUSPICIOUS_DIRECTIVE]`, and enclosed in `<retrieved_policies>` / `<tool_data>` delimiters. | `backend/app/rag/loader.py`, `backend/app/rag/retriever.py`, `backend/app/agent/graph.py` |
| **System Prompt Leakage** | `check_system_prompt_leak` scans responses prior to delivery; triggers deterministic safe fallback if internal instruction strings appear. | `backend/app/security/guardrails.py` |
| **Unauthorized Cross-Employee Access (IDOR / RBAC)** | Enforced in 3 independent layers: (1) signed HMAC Bearer token (`exp` validated), (2) LangGraph `auth_and_authz` blocking unauthorized employee ID probes, and (3) MCP `_authorize` prior to SQL execution. | `backend/app/security/auth.py`, `backend/app/agent/graph.py`, `backend/app/mcp_server/server.py` |
| **Cross-User Memory & Cache Leakage** | LangGraph checkpoint threads use `f"{employee_id}:{conversation_id}"`; conversation reads/searches/summaries/deletes filter `WHERE employee_id = %s` for non-admins; `api_cache` keys include `employee_id` + `role`. | `backend/app/agent/checkpointer.py`, `backend/app/api/routes/chat.py`, `backend/app/api/cache.py` |
| **Cross-Agent Tool Privilege Escalation** | `AGENT_TOOL_ALLOWLIST` enforces least privilege: `hr_agent`, `it_agent`, and `ticket_agent` can only invoke domain-approved MCP tools. | `backend/app/agent/graph.py` |
| **SQL Injection** | Zero dynamic SQL string construction; no unrestricted SQL execution tool. All queries use parameterized `psycopg3` `%s` bindings and strict ID regex checks (`EMP_ID_RE`, `TICKET_ID_RE`). | `backend/app/mcp_server/server.py`, `backend/app/rag/retriever.py` |
| **PII & Secret Redaction** | `redact_pii` redacts email addresses (`[REDACTED_EMAIL]`), phone numbers (`[REDACTED_PHONE]`), SSNs (`[REDACTED_SSN]`), and secret tokens/keys (`[REDACTED_SECRET]`) before final output & persistence. | `backend/app/security/guardrails.py` |
| **Out-of-Scope Queries & Hallucinated Citations** | `check_scope` refuses off-topic requests; insufficient retrieval triggers strict refusal; `citation_validation` strips unverified policy codes. | `backend/app/security/guardrails.py`, `backend/app/agent/graph.py` |
| **Malicious File Uploads** | Admin-only RBAC (`403` for employees), `.pdf`/`.docx`/`.txt` allow-list, 10 MB limit, path traversal rejection, magic-byte inspection (`MZ`/`ELF` rejected, `%PDF-`/`PK` checked). | `backend/app/api/routes/knowledge.py`, `backend/app/security/guardrails.py` |
| **Ticket Spam & RBAC Violation on ITSM Actions** | `confirm_ticket=True` required; `idempotency_key` + 10-minute `content_hash` dedup; non-admins restricted to updating/commenting/escalating their own tickets, while status/team reassignment is admin-only (`403` otherwise). | `backend/app/mcp_server/server.py`, `backend/app/api/routes/tickets.py` |
| **Persistent Rate Limiting & Export Authorization** | PostgreSQL-backed sliding-window rate limiter (`rate_limit_entries` with in-memory fallback) returning HTTP `429`. CSV and PDF exports (`GET /api/admin/export/*`) enforce admin/HR/IT RBAC (`403` for standard employees) and audit logging. | `backend/app/security/rate_limit.py`, `backend/app/api/routes/admin.py` |
| **Multilingual Voice Parity** | `/api/voice/respond` routes English, Hindi, and Marathi transcripts through the exact same `run_helpdesk_agent` guardrail pipeline as `/api/chat`. | `backend/app/api/routes/voice.py` |
| **Safe Errors & XSS Prevention** | Secrets reside only in `.env` (`.gitignore` excluded); global exception handlers hide tracebacks/SQL details; frontend `SafeMarkdown` never uses `dangerouslySetInnerHTML` and blocks `javascript:`/`data:` URLs. | `backend/app/main.py`, `frontend/src/components/SafeMarkdown.tsx` |

## Audit Logging & Dependency Review
Authentication attempts, RBAC denials, blocked prompt injections (including Hindi/Marathi), PII redactions, ITSM escalations, document uploads, and CSV/PDF report exports are logged to `security_audit_logs`, while LangGraph multi-agent paths (`agent_path`, `language`, `tools_used`, latency) are persisted in `agent_execution_logs`.

- **Python Dependencies**: `pip check` passed with no broken dependencies; OSV.dev advisory scan across `112` installed `.venv` packages returned **`0` known vulnerabilities**.
- **Frontend Dependencies**: Resolved transitive `next@15.5.29 -> postcss@8.4.31` high/moderate advisories cleanly via `"overrides": { "postcss": "^8.5.35" }` in `frontend/package.json`; re-running `npm audit` reported **`0` vulnerabilities**.
- **Repository Hygiene**: `.env`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*.log`, uploaded files, and generated WAV audio are excluded by `.gitignore` and verified absent across all commits in `git rev-list --all` (`git ls-files` tracks only `.env.example`, not `.env`).

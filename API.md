# API Reference — HelpDesk AI

Base URL: `http://127.0.0.1:8000` (interactive OpenAPI docs at `/docs`).  
Protected endpoints require `Authorization: Bearer <token>`.

## Health & Authentication
- `GET /api/health` — Live PostgreSQL, `pgvector`, Ollama models, and MCP transport status.
- `GET /api/auth/demo-accounts` — List synthetic employee & admin demo accounts.
- `POST /api/auth/login` — Body: `{"employee_id": "E102", "pin": "demo1234"}` -> `{access_token, token_type, user}`.
- `GET /api/auth/me` — Return currently authenticated user profile.

## AI Chat, Persistent Memory & Feedback
- `POST /api/chat` — Body: `{"message": "...", "conversation_id": "...", "language": "auto|en|hi|mr", "confirm_ticket": false, "pending_ticket_draft": null, "idempotency_key": "..."}` -> `{reply, citations, tools_used, timeline, agent_path, language, blocked, redactions, pending_confirmation, latency_ms}`.
- `POST /api/chat/stream` — Server-Sent Events (`text/event-stream`) emitting live `event: node` step updates and `event: final` complete response payload.
- `POST /api/chat/feedback` — Body: `{"conversation_id": "...", "message_index": 0, "rating": 1|-1, "comment": "..."}` -> persists response feedback to `response_feedback`.
- `GET /api/conversations?q=...` — Search/list employee-isolated conversation history (RBAC-scoped).
- `GET /api/conversations/{conversation_id}` — Fetch full multi-turn message history.
- `POST /api/conversations/{conversation_id}/summarize` — Persist and return concise summary for the conversation.
- `DELETE /api/conversations/{conversation_id}` — Delete conversation and its PostgreSQL LangGraph checkpoints (employee-isolated).
- `GET /api/memory/settings` / `PUT /api/memory/settings` — Read/update per-employee `memory_retention_days` and `summarization_enabled`.

## Multilingual Voice Assistant (`en` / `hi` / `mr`)
- `GET /api/voice/voices` — List locally installed SAPI5 TTS voices plus `stt_languages` and `tts_language_support`.
- `GET /api/voice/history` — List voice conversation sessions for the authenticated employee.
- `POST /api/voice/transcribe` — Multipart upload (`file`, `language=auto|en|hi|mr`) -> `{transcript, raw_transcript, language, language_probability, duration_seconds}`.
- `POST /api/voice/respond` — Executes identical multilingual LangGraph guardrails + local WAV TTS `{reply, agent_path, language, audio_url, tts_note, citations, tools_used, timeline, blocked}`.
- `POST /api/voice/tts` — Body: `{"text": "...", "language": "en|hi|mr", "speech_rate": 175, "voice_id": "..."}` -> `{audio_url}` (or HTTP `422` if requested language has no host TTS voice).
- `GET /api/voice/audio/{filename}` — Stream synthesized `.wav` audio.

## Employee Self-Service (MCP-Backed)
- `GET /api/employee/profile?employee_id=E102`
- `GET /api/employee/leave-balance?employee_id=E102&year=2026`
- `GET /api/employee/department?employee_id=E102`
- `GET /api/employee/assets?employee_id=E102`

## Enterprise Service Management / Tickets
- `GET /api/tickets?all_tickets=false&status=&priority=&category=&q=` — Filter/search employee or all tickets (admin RBAC) including SLA `due_at` & breach status.
- `POST /api/tickets` — Create ticket (`confirmed: true` required; automatic SLA hours/deadline + duplicate prevention).
- `GET /api/tickets/{ticket_id}` — Get ticket details, `ticket_history`, and `ticket_comments`.
- `PATCH /api/tickets/{ticket_id}` — Update `status`, `priority`, `assigned_team`, `escalated`, and `escalated_reason` (`status`/`assigned_team` changes require admin role).
- `POST /api/tickets/{ticket_id}/comments` — Add ticket comment (owner or admin only).

## Policy Knowledge Base & Hybrid RAG
- `GET /api/knowledge/documents` — List active indexed documents with version metadata.
- `GET /api/knowledge/documents/{document_id}/preview` — Inspect document metadata, chunk excerpts, and `policy_document_versions`.
- `GET /api/knowledge/search?q=...&top_k=4&category=&file_type=` — Hybrid vector + PostgreSQL `tsvector` FTS search via MCP `search_policies`.
- `GET /api/knowledge/evaluations?limit=25` — Real `rag_evaluations` retrieval latency, confidence score, and groundedness history.
- `POST /api/knowledge/upload` — Admin-only upload with duplicate checksum detection, versioning, and `pgvector` + FTS indexing.

## Admin, Analytics, Telemetry & RBAC Exports
- `GET /api/admin/overview` — Consolidated PostgreSQL counts, active multi-agent count, and average latency.
- `GET /api/admin/agent-logs?limit=50` — Multi-agent execution telemetry (`agent_path`, `language`, `tools_used`, `status`, `latency_ms`).
- `GET /api/admin/audit-logs?limit=50` — Security audit events.
- `GET /api/admin/analytics?days=30` — Intent breakdown, latency trend, model performance, agent success/failure stats, SLA compliance, feedback summary, RAG eval stats, and voice stats.
- `GET /api/admin/export/csv?days=30` — Admin-only CSV report download (`403` for regular employees, audit-logged).
- `GET /api/admin/export/pdf?days=30` — Admin-only ReportLab PDF enterprise summary download (`403` for regular employees, audit-logged).
- `GET /api/admin/settings` — Non-secret system configuration and connected MCP tool inventory.
- `PUT /api/admin/settings/provider` — Admin-only runtime switch between `ollama`, `gemini`, and `openai`.

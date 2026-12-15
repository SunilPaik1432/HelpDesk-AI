# API Reference — HelpDesk AI

Base URL: `http://127.0.0.1:8000` (interactive OpenAPI docs at `/docs`).
All protected endpoints require `Authorization: Bearer <token>`.

## Health & Authentication
- `GET /api/health` — Live PostgreSQL, `pgvector`, Ollama, and MCP transport status.
- `GET /api/auth/demo-accounts` — List synthetic employee & administrator demo accounts.
- `POST /api/auth/login` — Body: `{"employee_id": "E102", "pin": "demo1234"}` -> `{access_token, token_type, user}`.
- `GET /api/auth/me` — Return currently authenticated user profile.

## AI Chat & Conversations
- `POST /api/chat` — Body: `{"message": "...", "conversation_id": "...", "confirm_ticket": false, "pending_ticket_draft": null, "idempotency_key": "..."}` -> LangGraph response with `reply`, `citations`, `tools_used`, `timeline`, `blocked`, `redactions`, `pending_confirmation`, `latency_ms`.
- `POST /api/chat/stream` — Server-Sent Events (`text/event-stream`) emitting live `event: node` LangGraph step updates followed by `event: final` complete response payload.
- `GET /api/conversations` — List persisted conversations (scoped by RBAC).
- `GET /api/conversations/{conversation_id}` — Fetch full multi-turn message history.

## Voice Assistant
- `GET /api/voice/voices` — List locally installed TTS voices.
- `POST /api/voice/transcribe` — Multipart audio upload (`.wav`, `.webm`, `.mp3`, `.ogg`, `.m4a`) -> local `faster-whisper` transcription `{transcript, language, duration_seconds}`.
- `POST /api/voice/respond` — Body: `{"transcript": "...", "conversation_id": "...", "generate_audio": true, "speech_rate": 175, "voice_id": "..."}` -> executes LangGraph agent with full guardrails + local WAV TTS `{reply, audio_url, citations, tools_used, timeline, blocked}`.
- `POST /api/voice/tts` — Body: `{"text": "..."}` -> `{audio_url}`.
- `GET /api/voice/audio/{filename}` — Stream synthesized `.wav` audio.

## Employee Self-Service (MCP-Backed)
- `GET /api/employee/profile?employee_id=E102`
- `GET /api/employee/leave-balance?employee_id=E102&year=2026`
- `GET /api/employee/department?employee_id=E102`
- `GET /api/employee/assets?employee_id=E102`

## Tickets (MCP-Backed)
- `GET /api/tickets?all_tickets=false` — List user's tickets (or all for admins).
- `POST /api/tickets` — Create ticket (`confirmed: true` required; supports `idempotency_key` deduplication).
- `GET /api/tickets/{ticket_id}` — Get ticket status and `ticket_history`.

## Policy Knowledge Base
- `GET /api/knowledge/documents` — List indexed documents in PostgreSQL.
- `GET /api/knowledge/search?q=...&top_k=4` — Search via MCP `search_policies`.
- `POST /api/knowledge/upload` — Admin-only upload & pgvector indexing for `.pdf`, `.docx`, `.txt`.

## Admin, Telemetry & Settings
- `GET /api/admin/overview` — Live DB counts & average latency.
- `GET /api/admin/agent-logs` — LangGraph execution telemetry.
- `GET /api/admin/audit-logs` — Security audit events.
- `GET /api/admin/analytics` — Intent, ticket category, and security outcome aggregations.
- `GET /api/admin/settings` — Non-secret configuration and connected MCP tool inventory.
- `PUT /api/admin/settings/provider` — Admin-only runtime switch between `ollama`, `gemini`, and `openai`.

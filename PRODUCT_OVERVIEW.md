# Product Overview — HelpDesk AI

**HelpDesk AI** is an **Enterprise Agentic HR & IT Support Platform** designed to eliminate slow internal support queues while enforcing strict enterprise security, grounded policy citations, and deterministic access control.

## Core Capabilities
1. **Grounded Policy Intelligence (pgvector RAG)**: Answers HR and IT policy questions across 14 indexed documents (`.txt`, `.pdf`, `.docx`) covering annual leave, sick leave, WFH, benefits, onboarding, data privacy, password/MFA, VPN, laptop lifecycle, software catalog, IT security, and incident reporting—always returning verifiable policy citations or an explicit insufficient-information refusal.
2. **Real-Time Employee & Asset Self-Service (Official MCP)**: Connects an official Python MCP stdio server to PostgreSQL so authenticated employees can inspect their profile, leave balances, department/cost center, assigned laptops/security keys, and ticket statuses in real time.
3. **Human-in-the-Loop Ticket Creation**: Drafts support tickets from natural language or voice, requires explicit confirmation before persisting to PostgreSQL, assigns unique `HD-2026-XXXXXX` IDs, and prevents accidental duplicate submissions.
4. **Local-First Voice Assistant**: Records microphone audio in the browser, transcribes locally with `faster-whisper`, previews the transcript, enforces identical LangGraph security guardrails, and plays back locally synthesized WAV audio.
5. **Security & Observability Dashboard**: Tracks every LangGraph run, MCP tool invocation, blocked prompt injection, unauthorized cross-employee probe, and PII redaction in live PostgreSQL audit tables.

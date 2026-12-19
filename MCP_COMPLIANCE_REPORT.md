# HelpDesk-AI MCP compliance report

19 December 2026 • Release based on main at 775cdf6 • Python MCP SDK and mcp-types 2.3.0

## Audit and disposition

M8ven audited 015315a and reported C (Emerging), Verified Publisher, 22 findings, 18 passes, 1 failure, 1 warning and 2 informational observations. All eight tools lacked explicit boolean annotations. The warning also identified absent read-only and destructive hints. Both checks now pass the local wire contract. Only a new external scan can establish the grade. The README publisher badge, private frontend package and local service endpoints remain unchanged.

## Live discovery

The test starts the actual Python module over stdio, initializes an SDK ClientSession and calls list_tools(). A second process exchanges JSON-RPC initialize, notifications/initialized and tools/list using protocol 2025-11-25. The test inspects decoded JSON before SDK coercion, requiring identity with Python True or False for each field. It also checks names, required arguments, optional defaults, required types, confirmation type and priority choices.

Observed 8 distinct tools, 32 explicit booleans and 0 missing fields. The matrix records the values returned on the wire.

| Tool | readOnlyHint | destructiveHint | idempotentHint | openWorldHint | Effect |
|---|---|---|---|---|---|
| get_employee_profile | true | false | true | false | Selects employee and department details |
| get_leave_balance | true | false | true | false | Reads balances and computes remaining days |
| get_employee_department | true | false | true | false | Reads department membership |
| get_assigned_it_assets | true | false | true | false | Lists assigned assets |
| search_policies | true | false | true | false | Embeds via configured Ollama and searches internal pgvector and full-text indexes |
| create_ticket | false | false | false | false | Inserts a confirmed ticket and initial history entry |
| get_ticket_status | true | false | true | false | Reads authorized ticket and history |
| list_employee_tickets | true | false | true | false | Lists a bounded set of employee tickets |

The SDK decorators use ToolAnnotations from mcp_types. Read hints describe business data. Repeating reads leaves those records unchanged. Access audit records and policy retrieval evaluation logs (including up to 500 query characters) remain enabled. Creation is additive. The optional key and ten-minute content window cannot guarantee idempotency for every call. Endpoints are operator-controlled, with no caller-selected URLs or arbitrary web browsing. This assumes a trusted Ollama endpoint. Review the hints if a deployment opens access to external systems.

## Security review

- FastAPI continues to derive actors from signed tokens. Signature validation rejects trailing junk and tokens expire at the stated second. Production checks trimmed values for the built-in secret, placeholder prefix and minimum length of 32 characters. Settings validation messages hide input values. Login uses the existing rate limiter with ten attempts per normalized account per configured window.
- Employee tools check active database membership and matching role before the self/admin rule. Denied ticket status responses omit owner IDs. The local stdio host still supplies identity and confirmation. Only trusted hosts should launch it. Knowledge of a valid employee ID and role is not proof of identity. Never expose raw stdio as an unauthenticated multi-user gateway.
- A globally keyed replay could disclose another employee's ticket. Replay lookup now includes the employee. A key already used by another employee returns a generic failure under the existing global unique constraint. A transaction advisory lock per target serializes key and content checks with insertion under PostgreSQL READ COMMITTED. Four simultaneous submissions with and without keys yielded one ticket and three duplicates. No schema change was needed.
- Confirmation fields accept JSON booleans only. Explicit conversational confirmation of a pending draft remains supported. MCP enforces priority and field limits, bounds policy queries at 8,000 characters and retains parameterized SQL. The reviewed dynamic ticket SQL uses fixed fragments with bound values.
- Conversation history checks ownership before processing. An owner predicate on the upsert blocks cross-employee writes even during a race. Generated audio URLs carry 15-minute signatures with private no-store responses. Treat URLs as bearer capabilities until expiry and keep query strings out of shared logs. Old unsigned URLs are rejected.
- SDK errors now fail closed. Tool responses, audit warnings, health failures, transcription and indexing errors omit raw exception details. The stdio client launches the current interpreter with fixed module arguments. Local speech synthesis passes text and voice as separate process arguments. No shell command is built from user text.
- The review covers the listed paths and synthetic local stack. It does not certify all deployment configurations. Keep demo credentials and development settings out of production.

## Reproduction and results

Use the existing virtual environment in backend and installed node_modules in frontend.

| Check | Result |
|---|---|
| `python -m pytest tests/security/test_mcp_compliance.py -qs --tb=short` | Final targeted run with -q passed 8/8 in 11.14s after tightening production secret validation |
| `python -m pytest -q --tb=short -ra` | Before the final secret validation adjustment, 58 passed in 50.85s, 0 failed, 0 skipped, including the 8 targeted tests |
| `python -m pip check` | No broken requirements |
| Python urllib.request GET of each installed version's PyPI JSON metadata using requirements.lock.txt names | 111/111 checked, zero non-withdrawn advisories returned. Point-in-time metadata check, pip-audit unavailable |
| `npm.cmd audit --audit-level=moderate` | 0 vulnerabilities |
| `node_modules\.bin\tsc.cmd --noEmit --incremental false` | Passed |
| `node node_modules/@playwright/test/cli.js test --reporter=list` | 2 passed, 0 failed on loopback Uvicorn and existing Next build. Next warned about standalone output |
| `npm.cmd run lint` | No lint verdict. Next requested interactive ESLint setup. No dependencies or config installed |
| `git diff --check` and README/package comparison | Passed |

Native PostgreSQL 18 with pgvector and Ollama were available. Docker Desktop's engine was unavailable and unnecessary. The real integration suite runs its existing migration, seed and indexing setup on the synthetic database. No new migrations, installs, service restarts or frontend rebuilds were required.

## Changed files

- `backend/app/mcp_server/server.py` and `client.py`
- `backend/app/api/routes/` — `auth.py`, `chat.py`, `health.py`, `knowledge.py`, `tickets.py`, `voice.py`
- `backend/app/config.py`, `backend/app/security/auth.py`, `backend/app/security/audit.py`
- `backend/tests/security/test_mcp_compliance.py`
- `MCP_COMPLIANCE_REPORT.md`

The local results above precede the external M8ven recheck.

"""Overview, analytics, agent logs, security audit logs, and runtime settings routes."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.deps import get_current_user, require_admin
from app.config import get_settings
from app.db.connection import db_session
from app.mcp_server.client import list_mcp_tools
from app.security.auth import AuthenticatedUser, is_admin_role

router = APIRouter(prefix="/api/admin", tags=["admin"])


class RuntimeProviderUpdate(BaseModel):
    llm_provider: str = Field(..., pattern="^(ollama|gemini|openai)$")
    ollama_chat_model: str = Field(default="qwen2.5:3b", min_length=2, max_length=80)


@router.get("/overview")
async def get_overview(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Return real aggregated dashboard metrics from PostgreSQL."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM policy_documents")
            doc_count = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM document_chunks")
            chunk_count = cur.fetchone()["cnt"]

            if is_admin_role(user.role):
                cur.execute("SELECT COUNT(*) AS cnt FROM support_tickets")
                total_tickets = cur.fetchone()["cnt"]
                cur.execute("SELECT COUNT(*) AS cnt FROM support_tickets WHERE status IN ('Open', 'In Progress')")
                open_tickets = cur.fetchone()["cnt"]
                cur.execute("SELECT COUNT(*) AS cnt FROM agent_execution_logs")
                total_runs = cur.fetchone()["cnt"]
                cur.execute("SELECT COUNT(*) AS cnt FROM security_audit_logs WHERE outcome = 'BLOCKED'")
                blocked_events = cur.fetchone()["cnt"]
            else:
                cur.execute("SELECT COUNT(*) AS cnt FROM support_tickets WHERE employee_id = %s", (user.employee_id,))
                total_tickets = cur.fetchone()["cnt"]
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM support_tickets WHERE employee_id = %s AND status IN ('Open', 'In Progress')",
                    (user.employee_id,),
                )
                open_tickets = cur.fetchone()["cnt"]
                cur.execute("SELECT COUNT(*) AS cnt FROM agent_execution_logs WHERE employee_id = %s", (user.employee_id,))
                total_runs = cur.fetchone()["cnt"]
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM security_audit_logs WHERE employee_id = %s AND outcome = 'BLOCKED'",
                    (user.employee_id,),
                )
                blocked_events = cur.fetchone()["cnt"]

            cur.execute(
                """
                SELECT COALESCE(AVG(latency_ms), 0)::int AS avg_latency_ms
                FROM agent_execution_logs
                """
            )
            avg_latency = cur.fetchone()["avg_latency_ms"]

    return {
        "policy_documents": doc_count,
        "indexed_chunks": chunk_count,
        "total_tickets": total_tickets,
        "open_tickets": open_tickets,
        "agent_executions": total_runs,
        "blocked_security_events": blocked_events,
        "avg_latency_ms": avg_latency,
    }


@router.get("/agent-logs")
async def get_agent_logs(
    limit: int = Query(default=40, ge=1, le=200),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Fetch LangGraph agent execution telemetry (scoped by RBAC)."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            if is_admin_role(user.role):
                cur.execute(
                    """
                    SELECT id, conversation_id, employee_id, user_role, intent, route,
                           tools_invoked, step_count, latency_ms, status, error_message,
                           model_used, created_at::text AS created_at
                    FROM agent_execution_logs
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
            else:
                cur.execute(
                    """
                    SELECT id, conversation_id, employee_id, user_role, intent, route,
                           tools_invoked, step_count, latency_ms, status, error_message,
                           model_used, created_at::text AS created_at
                    FROM agent_execution_logs
                    WHERE employee_id = %s
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (user.employee_id, limit),
                )
            rows = list(cur.fetchall())
    return {"logs": rows}


@router.get("/audit-logs")
async def get_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Fetch security audit logs (all for admins, own events for employees)."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            if is_admin_role(user.role):
                cur.execute(
                    """
                    SELECT id, event_type, severity, employee_id, actor_role, resource,
                           action, outcome, reason, details, created_at::text AS created_at
                    FROM security_audit_logs
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
            else:
                cur.execute(
                    """
                    SELECT id, event_type, severity, employee_id, actor_role, resource,
                           action, outcome, reason, details, created_at::text AS created_at
                    FROM security_audit_logs
                    WHERE employee_id = %s
                    ORDER BY id DESC
                    LIMIT %s
                    """,
                    (user.employee_id, limit),
                )
            rows = list(cur.fetchall())
    return {"logs": rows}


@router.get("/analytics")
async def get_analytics(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Return real intent, ticket-category, and security breakdown analytics."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT intent, COUNT(*)::int AS count, COALESCE(AVG(latency_ms), 0)::int AS avg_latency_ms
                FROM agent_execution_logs
                GROUP BY intent
                ORDER BY count DESC
                """
            )
            intents = list(cur.fetchall())

            cur.execute(
                """
                SELECT category, status, COUNT(*)::int AS count
                FROM support_tickets
                GROUP BY category, status
                ORDER BY count DESC
                """
            )
            tickets = list(cur.fetchall())

            cur.execute(
                """
                SELECT outcome, COUNT(*)::int AS count
                FROM security_audit_logs
                GROUP BY outcome
                ORDER BY count DESC
                """
            )
            security = list(cur.fetchall())

            cur.execute(
                """
                SELECT category, COUNT(*)::int AS count
                FROM policy_documents
                GROUP BY category
                ORDER BY count DESC
                """
            )
            policies = list(cur.fetchall())

    return {
        "by_intent": intents,
        "tickets_by_category": tickets,
        "security_by_outcome": security,
        "policies_by_category": policies,
    }


@router.get("/settings")
async def get_runtime_settings(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Return non-secret system configuration and active MCP tool inventory."""
    settings = get_settings()
    try:
        mcp_tools = await list_mcp_tools()
    except Exception:
        mcp_tools = []
    return {
        "llm_provider": settings.llm_provider,
        "ollama_base_url": settings.ollama_base_url,
        "ollama_chat_model": settings.ollama_chat_model,
        "ollama_embed_model": settings.ollama_embed_model,
        "gemini_configured": bool(settings.gemini_api_key),
        "gemini_model": settings.gemini_model,
        "openai_configured": bool(settings.openai_api_key),
        "openai_model": settings.openai_model,
        "whisper_model_size": settings.whisper_model_size,
        "tts_engine": settings.tts_engine,
        "rate_limit_requests": settings.rate_limit_requests,
        "rate_limit_window_seconds": settings.rate_limit_window_seconds,
        "max_upload_size_mb": settings.max_upload_size_mb,
        "mcp_tools": mcp_tools,
    }


@router.put("/settings/provider")
async def update_runtime_provider(
    payload: RuntimeProviderUpdate,
    admin_user: AuthenticatedUser = Depends(require_admin),
) -> dict:
    """Allow admins to switch active LLM provider/model at runtime (without exposing keys)."""
    settings = get_settings()
    if payload.llm_provider == "gemini" and not settings.gemini_api_key:
        raise HTTPException(status_code=400, detail="GEMINI_API_KEY is not configured in environment.")
    if payload.llm_provider == "openai" and not settings.openai_api_key:
        raise HTTPException(status_code=400, detail="OPENAI_API_KEY is not configured in environment.")

    settings.llm_provider = payload.llm_provider
    settings.ollama_chat_model = payload.ollama_chat_model
    return {
        "ok": True,
        "llm_provider": settings.llm_provider,
        "ollama_chat_model": settings.ollama_chat_model,
    }

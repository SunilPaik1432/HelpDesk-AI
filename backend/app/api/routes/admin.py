"""Overview, analytics, agent logs, security audit logs, and runtime settings routes."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.cache import api_cache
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
    """Return real aggregated dashboard metrics from PostgreSQL (scoped & cached per user)."""
    def _compute() -> dict:
        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        (SELECT COUNT(*)::int FROM policy_documents) AS policy_documents,
                        (SELECT COUNT(*)::int FROM document_chunks) AS indexed_chunks
                    """
                )
                kb_counts = cur.fetchone()

                if is_admin_role(user.role):
                    cur.execute(
                        """
                        SELECT
                            (SELECT COUNT(*)::int FROM support_tickets) AS total_tickets,
                            (SELECT COUNT(*)::int FROM support_tickets WHERE status IN ('Open', 'In Progress')) AS open_tickets,
                            (SELECT COUNT(*)::int FROM agent_execution_logs) AS agent_executions,
                            (SELECT COUNT(*)::int FROM security_audit_logs WHERE outcome = 'BLOCKED') AS blocked_security_events,
                            (SELECT COALESCE(AVG(latency_ms), 0)::int FROM agent_execution_logs) AS avg_latency_ms
                        """
                    )
                else:
                    cur.execute(
                        """
                        SELECT
                            (SELECT COUNT(*)::int FROM support_tickets WHERE employee_id = %s) AS total_tickets,
                            (SELECT COUNT(*)::int FROM support_tickets WHERE employee_id = %s AND status IN ('Open', 'In Progress')) AS open_tickets,
                            (SELECT COUNT(*)::int FROM agent_execution_logs WHERE employee_id = %s) AS agent_executions,
                            (SELECT COUNT(*)::int FROM security_audit_logs WHERE employee_id = %s AND outcome = 'BLOCKED') AS blocked_security_events,
                            (SELECT COALESCE(AVG(latency_ms), 0)::int FROM agent_execution_logs WHERE employee_id = %s) AS avg_latency_ms
                        """,
                        (user.employee_id, user.employee_id, user.employee_id, user.employee_id, user.employee_id),
                    )
                metrics = cur.fetchone()

        return {
            "policy_documents": kb_counts["policy_documents"],
            "indexed_chunks": kb_counts["indexed_chunks"],
            "total_tickets": metrics["total_tickets"],
            "open_tickets": metrics["open_tickets"],
            "agent_executions": metrics["agent_executions"],
            "blocked_security_events": metrics["blocked_security_events"],
            "avg_latency_ms": metrics["avg_latency_ms"],
        }

    return api_cache.get_or_compute("overview", user.employee_id, user.role, "summary", 10.0, _compute)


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
    """Return real PostgreSQL analytics across intents, latency, tickets, security, RAG, and voice."""
    def _compute() -> dict:
        is_adm = is_admin_role(user.role)
        emp_filter = "" if is_adm else "WHERE employee_id = %s"
        emp_args = () if is_adm else (user.employee_id,)

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT intent, COUNT(*)::int AS count, COALESCE(AVG(latency_ms), 0)::int AS avg_latency_ms
                    FROM agent_execution_logs
                    {emp_filter}
                    GROUP BY intent
                    ORDER BY count DESC
                    """,
                    emp_args,
                )
                intents = list(cur.fetchall())

                cur.execute(
                    f"""
                    SELECT id, intent, route, latency_ms, status, model_used, created_at::text AS created_at
                    FROM agent_execution_logs
                    {emp_filter}
                    ORDER BY id DESC
                    LIMIT 15
                    """,
                    emp_args,
                )
                latency_trend = list(cur.fetchall())
                latency_trend.reverse()

                cur.execute(
                    f"""
                    SELECT category, status, COUNT(*)::int AS count
                    FROM support_tickets
                    {emp_filter}
                    GROUP BY category, status
                    ORDER BY count DESC
                    """,
                    emp_args,
                )
                tickets = list(cur.fetchall())

                cur.execute(
                    f"""
                    SELECT status, COUNT(*)::int AS count
                    FROM support_tickets
                    {emp_filter}
                    GROUP BY status
                    ORDER BY count DESC
                    """,
                    emp_args,
                )
                tickets_by_status = list(cur.fetchall())

                cur.execute(
                    f"""
                    SELECT outcome, COUNT(*)::int AS count
                    FROM security_audit_logs
                    {emp_filter}
                    GROUP BY outcome
                    ORDER BY count DESC
                    """,
                    emp_args,
                )
                security = list(cur.fetchall())

                cur.execute(
                    f"""
                    SELECT severity, COUNT(*)::int AS count
                    FROM security_audit_logs
                    {emp_filter}
                    GROUP BY severity
                    ORDER BY count DESC
                    """,
                    emp_args,
                )
                security_by_severity = list(cur.fetchall())

                cur.execute(
                    """
                    SELECT category, COUNT(*)::int AS count, COALESCE(SUM(chunk_count), 0)::int AS chunks
                    FROM policy_documents
                    GROUP BY category
                    ORDER BY count DESC
                    """
                )
                policies = list(cur.fetchall())

                cur.execute(
                    f"""
                    SELECT channel, COUNT(*)::int AS conversations
                    FROM conversations
                    {emp_filter}
                    GROUP BY channel
                    ORDER BY conversations DESC
                    """,
                    emp_args,
                )
                voice_stats = list(cur.fetchall())

                cur.execute(
                    f"""
                    SELECT COUNT(*)::int AS rag_queries
                    FROM agent_execution_logs
                    {emp_filter + (' AND ' if emp_filter else 'WHERE ')} tools_invoked ? 'search_policies'
                    """,
                    emp_args,
                )
                rag_queries = cur.fetchone()["rag_queries"]

                cur.execute(
                    f"""
                    SELECT id, event_type, severity, outcome, reason, created_at::text AS created_at
                    FROM security_audit_logs
                    {emp_filter}
                    ORDER BY id DESC
                    LIMIT 8
                    """,
                    emp_args,
                )
                recent_activity = list(cur.fetchall())

        return {
            "by_intent": intents,
            "latency_trend": latency_trend,
            "tickets_by_category": tickets,
            "tickets_by_status": tickets_by_status,
            "security_by_outcome": security,
            "security_by_severity": security_by_severity,
            "policies_by_category": policies,
            "voice_stats": voice_stats,
            "rag_metrics": {
                "rag_queries": rag_queries,
                "documents_total": sum(p["count"] for p in policies),
                "chunks_total": sum(p["chunks"] for p in policies),
            },
            "recent_activity": recent_activity,
        }

    return api_cache.get_or_compute("analytics", user.employee_id, user.role, "full", 10.0, _compute)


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
    api_cache.invalidate_namespaces("overview", "analytics")
    return {
        "ok": True,
        "llm_provider": settings.llm_provider,
        "ollama_chat_model": settings.ollama_chat_model,
    }

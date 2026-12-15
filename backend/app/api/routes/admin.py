"""Overview, advanced analytics, logs, RBAC CSV/PDF report exports, and runtime settings."""

import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.api.cache import api_cache
from app.api.deps import get_current_user, require_admin
from app.config import get_settings
from app.db.connection import db_session
from app.mcp_server.client import list_mcp_tools
from app.security.audit import log_security_event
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
                        (SELECT COUNT(*)::int FROM policy_documents WHERE is_active = TRUE) AS policy_documents,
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
    """Fetch LangGraph agent execution telemetry including multi-agent paths."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            if is_admin_role(user.role):
                cur.execute(
                    """
                    SELECT id, conversation_id, employee_id, user_role, intent, route,
                           tools_invoked, agent_path, language, step_count, latency_ms,
                           status, error_message, model_used, created_at::text AS created_at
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
                           tools_invoked, agent_path, language, step_count, latency_ms,
                           status, error_message, model_used, created_at::text AS created_at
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


def _query_analytics(user: AuthenticatedUser, days: int) -> dict:
    is_adm = is_admin_role(user.role)
    emp_clause = "" if is_adm else "employee_id = %s AND "
    emp_params = () if is_adm else (user.employee_id,)

    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT intent, COUNT(*)::int AS count, COALESCE(AVG(latency_ms), 0)::int AS avg_latency_ms
                FROM agent_execution_logs
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY intent
                ORDER BY count DESC
                """,
                emp_params + (days,),
            )
            intents = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT id, intent, route, latency_ms, status, model_used, created_at::text AS created_at
                FROM agent_execution_logs
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                ORDER BY id DESC
                LIMIT 20
                """,
                emp_params + (days,),
            )
            latency_trend = list(cur.fetchall())
            latency_trend.reverse()

            cur.execute(
                f"""
                SELECT COALESCE(model_used, 'unknown') AS model_used,
                       COUNT(*)::int AS count,
                       COALESCE(AVG(latency_ms), 0)::int AS avg_latency_ms,
                       SUM(CASE WHEN status IN ('completed', 'awaiting_confirmation', 'blocked') THEN 1 ELSE 0 END)::int AS success_count
                FROM agent_execution_logs
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY model_used
                ORDER BY count DESC
                """,
                emp_params + (days,),
            )
            model_performance = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT status, COUNT(*)::int AS count
                FROM agent_execution_logs
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY status
                """,
                emp_params + (days,),
            )
            agent_status = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT category, status, COUNT(*)::int AS count
                FROM support_tickets
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY category, status
                ORDER BY count DESC
                """,
                emp_params + (days,),
            )
            tickets = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT status, COUNT(*)::int AS count
                FROM support_tickets
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY status
                ORDER BY count DESC
                """,
                emp_params + (days,),
            )
            tickets_by_status = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT
                    COUNT(*)::int AS total,
                    SUM(CASE WHEN status IN ('Open', 'In Progress') AND due_at IS NOT NULL AND due_at < NOW() THEN 1 ELSE 0 END)::int AS breached,
                    SUM(CASE WHEN escalated THEN 1 ELSE 0 END)::int AS escalated
                FROM support_tickets
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                """,
                emp_params + (days,),
            )
            sla_row = dict(cur.fetchone())

            cur.execute(
                f"""
                SELECT outcome, COUNT(*)::int AS count
                FROM security_audit_logs
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY outcome
                ORDER BY count DESC
                """,
                emp_params + (days,),
            )
            security = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT severity, COUNT(*)::int AS count
                FROM security_audit_logs
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY severity
                ORDER BY count DESC
                """,
                emp_params + (days,),
            )
            security_by_severity = list(cur.fetchall())

            cur.execute(
                """
                SELECT category, COUNT(*)::int AS count, COALESCE(SUM(chunk_count), 0)::int AS chunks
                FROM policy_documents
                WHERE is_active = TRUE
                GROUP BY category
                ORDER BY count DESC
                """
            )
            policies = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT channel, COUNT(*)::int AS conversations
                FROM conversations
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                GROUP BY channel
                ORDER BY conversations DESC
                """,
                emp_params + (days,),
            )
            voice_stats = list(cur.fetchall())

            cur.execute(
                f"""
                SELECT COUNT(*)::int AS rag_queries
                FROM agent_execution_logs
                WHERE {emp_clause} tools_invoked ? 'search_policies'
                  AND created_at >= NOW() - (%s * INTERVAL '1 day')
                """,
                emp_params + (days,),
            )
            rag_queries = cur.fetchone()["rag_queries"]

            cur.execute(
                f"""
                SELECT
                    COUNT(*)::int AS total,
                    COALESCE(SUM(CASE WHEN rating = 1 THEN 1 ELSE 0 END), 0)::int AS positive,
                    COALESCE(SUM(CASE WHEN rating = -1 THEN 1 ELSE 0 END), 0)::int AS negative
                FROM response_feedback
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                """,
                emp_params + (days,),
            )
            feedback_summary = dict(cur.fetchone())

            cur.execute(
                """
                SELECT COALESCE(AVG(retrieval_ms), 0)::int AS avg_retrieval_ms,
                       COALESCE(AVG(top_score), 0)::float AS avg_top_score,
                       COUNT(*)::int AS eval_runs
                FROM rag_evaluations
                WHERE created_at >= NOW() - (%s * INTERVAL '1 day')
                """,
                (days,),
            )
            rag_eval = dict(cur.fetchone())

            cur.execute(
                f"""
                SELECT id, event_type, severity, outcome, reason, created_at::text AS created_at
                FROM security_audit_logs
                WHERE {emp_clause} created_at >= NOW() - (%s * INTERVAL '1 day')
                ORDER BY id DESC
                LIMIT 8
                """,
                emp_params + (days,),
            )
            recent_activity = list(cur.fetchall())

    return {
        "days": days,
        "by_intent": intents,
        "latency_trend": latency_trend,
        "model_performance": model_performance,
        "agent_status": agent_status,
        "tickets_by_category": tickets,
        "tickets_by_status": tickets_by_status,
        "sla_compliance": sla_row,
        "security_by_outcome": security,
        "security_by_severity": security_by_severity,
        "policies_by_category": policies,
        "voice_stats": voice_stats,
        "feedback_summary": feedback_summary,
        "rag_metrics": {
            "rag_queries": rag_queries,
            "documents_total": sum(p["count"] for p in policies),
            "chunks_total": sum(p["chunks"] for p in policies),
            **rag_eval,
        },
        "recent_activity": recent_activity,
    }


@router.get("/analytics")
async def get_analytics(
    days: int = Query(default=30, ge=1, le=365),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Return real RBAC-scoped PostgreSQL analytics filtered by date range."""
    return api_cache.get_or_compute(
        "analytics", user.employee_id, user.role, f"days:{days}", 10.0,
        lambda: _query_analytics(user, days),
    )


@router.get("/export/csv")
async def export_analytics_csv(
    days: int = Query(default=30, ge=1, le=365),
    user: AuthenticatedUser = Depends(get_current_user),
) -> StreamingResponse:
    """Export RBAC-scoped analytics & execution summary as CSV."""
    data = _query_analytics(user, days)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Metric", "Value", "Extra"])
    for row in data["by_intent"]:
        writer.writerow(["Intent", row["intent"], row["count"], f"{row['avg_latency_ms']} ms avg"])
    for row in data["model_performance"]:
        writer.writerow(["Model", row["model_used"], row["count"], f"{row['avg_latency_ms']} ms avg"])
    for row in data["tickets_by_status"]:
        writer.writerow(["TicketStatus", row["status"], row["count"], ""])
    writer.writerow(["SLA", "Total", data["sla_compliance"]["total"], f"Breached={data['sla_compliance']['breached']}"])
    for row in data["security_by_outcome"]:
        writer.writerow(["Security", row["outcome"], row["count"], ""])
    writer.writerow(["Feedback", "Positive", data["feedback_summary"]["positive"], f"Negative={data['feedback_summary']['negative']}"])
    writer.writerow(["RAG", "Documents", data["rag_metrics"]["documents_total"], f"Chunks={data['rag_metrics']['chunks_total']}"])

    log_security_event(
        event_type="REPORT_EXPORTED_CSV",
        severity="INFO",
        action="EXPORT_CSV",
        outcome="ALLOWED",
        reason=f"Exported {days}-day CSV analytics report.",
        employee_id=user.employee_id,
        actor_role=user.role,
        resource="analytics_csv",
    )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=helpdesk_analytics_{user.employee_id}_{days}d.csv"},
    )


@router.get("/export/pdf")
async def export_analytics_pdf(
    days: int = Query(default=30, ge=1, le=365),
    user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    """Export RBAC-scoped analytics summary as a real PDF report using reportlab."""
    data = _query_analytics(user, days)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 755
    c.setFont("Helvetica-Bold", 14)
    c.drawString(48, y, f"HelpDesk AI — Analytics Report ({days} days)")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(48, y, f"Generated for: {user.full_name} ({user.employee_id}, role={user.role})")
    y -= 24

    def _line(text: str):
        nonlocal y
        if y < 60:
            c.showPage()
            y = 750
            c.setFont("Helvetica", 10)
        c.drawString(48, y, text[:105])
        y -= 16

    c.setFont("Helvetica-Bold", 11)
    _line("Agent Intents:")
    c.setFont("Helvetica", 10)
    for r in data["by_intent"]:
        _line(f"  - {r['intent']}: {r['count']} runs (avg {r['avg_latency_ms']} ms)")

    y -= 6
    c.setFont("Helvetica-Bold", 11)
    _line("Ticket & SLA Summary:")
    c.setFont("Helvetica", 10)
    _line(f"  - Total tickets: {data['sla_compliance']['total']} | Breached: {data['sla_compliance']['breached']} | Escalated: {data['sla_compliance']['escalated']}")
    for r in data["tickets_by_status"]:
        _line(f"  - {r['status']}: {r['count']}")

    y -= 6
    c.setFont("Helvetica-Bold", 11)
    _line("Security & RAG Metrics:")
    c.setFont("Helvetica", 10)
    for r in data["security_by_outcome"]:
        _line(f"  - Security {r['outcome']}: {r['count']}")
    _line(f"  - RAG Docs: {data['rag_metrics']['documents_total']} | Chunks: {data['rag_metrics']['chunks_total']} | Avg retrieval: {data['rag_metrics']['avg_retrieval_ms']} ms")
    _line(f"  - AI Feedback: +{data['feedback_summary']['positive']} / -{data['feedback_summary']['negative']}")

    c.save()
    pdf_bytes = buf.getvalue()

    log_security_event(
        event_type="REPORT_EXPORTED_PDF",
        severity="INFO",
        action="EXPORT_PDF",
        outcome="ALLOWED",
        reason=f"Exported {days}-day PDF analytics report.",
        employee_id=user.employee_id,
        actor_role=user.role,
        resource="analytics_pdf",
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=helpdesk_analytics_{user.employee_id}_{days}d.pdf"},
    )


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

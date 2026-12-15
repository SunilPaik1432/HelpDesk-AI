"""Security audit logging and agent execution logging to PostgreSQL."""

import json
import logging
from typing import Any, Optional

from app.db.connection import db_session

logger = logging.getLogger("helpdesk.audit")


def log_security_event(
    event_type: str,
    severity: str,
    action: str,
    outcome: str,
    reason: str,
    employee_id: Optional[str] = None,
    actor_role: Optional[str] = None,
    resource: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> None:
    """Persist a security audit log entry safely without crashing caller on DB error."""
    payload = details or {}
    try:
        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO security_audit_logs (
                        event_type, severity, employee_id, actor_role,
                        resource, action, outcome, reason, details
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        event_type,
                        severity,
                        employee_id,
                        actor_role,
                        resource,
                        action,
                        outcome,
                        reason,
                        json.dumps(payload, default=str),
                    ),
                )
    except Exception as exc:
        logger.warning("Failed to persist security audit event %s: %s", event_type, exc)


def log_agent_execution(
    employee_id: str,
    user_role: str,
    intent: str,
    route: str,
    tools_invoked: list[str],
    step_count: int,
    latency_ms: int,
    status: str,
    conversation_id: Optional[str] = None,
    error_message: Optional[str] = None,
    model_used: Optional[str] = None,
    agent_path: Optional[list[str]] = None,
    language: str = "en",
) -> None:
    """Persist a LangGraph execution telemetry record."""
    try:
        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO agent_execution_logs (
                        conversation_id, employee_id, user_role, intent, route,
                        tools_invoked, step_count, latency_ms, status, error_message,
                        model_used, agent_path, language
                    )
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s::jsonb, %s)
                    """,
                    (
                        conversation_id,
                        employee_id,
                        user_role,
                        intent,
                        route,
                        json.dumps(tools_invoked),
                        step_count,
                        latency_ms,
                        status,
                        error_message,
                        model_used,
                        json.dumps(agent_path or []),
                        language,
                    ),
                )
    except Exception as exc:
        logger.warning("Failed to persist agent execution log: %s", exc)

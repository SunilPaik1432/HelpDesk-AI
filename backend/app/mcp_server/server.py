"""Official Python MCP Server exposing HR, IT, RAG, and Ticket tools over stdio."""

import hashlib
import logging
import re
import sys
import uuid
from typing import Literal, Optional

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations
from pydantic import StrictBool

from app.db.connection import db_session
from app.security.audit import log_security_event
from app.security.auth import ADMIN_ROLES

# Never write logs to stdout because MCP stdio transport owns stdout.
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
logger = logging.getLogger("helpdesk.mcp.server")

mcp = MCPServer("helpdesk-ai-mcp")

READ = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False,
)
CREATE = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False,
)

EMP_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")
TICKET_ID_RE = re.compile(r"^HD-\d{4}-[A-Za-z0-9]{4,12}$")

ALLOWED_CATEGORIES = {
    "HR / Leave",
    "HR / Benefits",
    "Network / VPN",
    "Hardware / Laptop",
    "Software Request",
    "Access / Password",
    "Security Incident",
    "General Support",
}

TEAM_BY_CATEGORY = {
    "HR / Leave": "People Operations",
    "HR / Benefits": "Total Rewards",
    "Network / VPN": "Network Security Team",
    "Hardware / Laptop": "IT Asset Management",
    "Software Request": "Endpoint Engineering",
    "Access / Password": "Identity & Access Management",
    "Security Incident": "Security Operations Center",
    "General Support": "IT Service Desk",
}


def _validate_emp_id(value: str) -> str:
    cleaned = (value or "").strip().upper()
    if not EMP_ID_RE.match(cleaned):
        raise ValueError(f"Invalid employee ID format: '{value}'")
    return cleaned


def _authorize(actor_employee_id: str, actor_role: str, target_employee_id: str, resource: str) -> tuple[bool, str]:
    actor = _validate_emp_id(actor_employee_id)
    target = _validate_emp_id(target_employee_id)
    role = (actor_role or "employee").strip().lower()

    # The local stdio host supplies identity. Verify active membership and role
    # against the database before granting self or administrative access.
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT role FROM employees WHERE employee_id = %s AND status = 'active'", (actor,))
            account = cur.fetchone()
    if not account or account["role"] != role:
        return False, "Invalid or inactive actor."

    if actor == target or role in ADMIN_ROLES:
        log_security_event(
            event_type="MCP_TOOL_ACCESS",
            severity="INFO",
            action="READ_OR_WRITE",
            outcome="ALLOWED",
            reason=f"Authorized MCP access to {resource} for {target}.",
            employee_id=actor,
            actor_role=role,
            resource=resource,
            details={"target_employee_id": target},
        )
        return True, target

    reason = (
        f"Authorization denied: employee {actor} (role={role}) "
        f"cannot access {resource} belonging to {target}."
    )
    log_security_event(
        event_type="MCP_AUTHORIZATION_DENIED",
        severity="HIGH",
        action="ACCESS_DENIED",
        outcome="BLOCKED",
        reason=reason,
        employee_id=actor,
        actor_role=role,
        resource=resource,
        details={"target_employee_id": target},
    )
    return False, reason


@mcp.tool(annotations=READ)
def get_employee_profile(
    actor_employee_id: str,
    actor_role: str,
    target_employee_id: str,
) -> dict:
    """Fetch employee profile and department details from PostgreSQL with RBAC enforcement."""
    try:
        allowed, result_or_err = _authorize(actor_employee_id, actor_role, target_employee_id, "employee_profile")
        if not allowed:
            return {"ok": False, "authorized": False, "error": result_or_err}

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT e.employee_id, e.full_name, e.email, e.phone,
                           e.role, e.job_title, e.manager_id, e.work_mode,
                           e.location, e.hire_date::text AS hire_date, e.status,
                           d.id AS department_id, d.name AS department_name,
                           d.code AS department_code, d.head_name AS department_head
                    FROM employees e
                    JOIN departments d ON d.id = e.department_id
                    WHERE e.employee_id = %s
                    """,
                    (result_or_err,),
                )
                row = cur.fetchone()
        if not row:
            return {"ok": False, "authorized": True, "error": f"Employee {result_or_err} not found."}
        return {"ok": True, "authorized": True, "profile": dict(row)}
    except Exception:
        logger.error("get_employee_profile failed")
        return {"ok": False, "error": "Unable to fetch employee profile."}


@mcp.tool(annotations=READ)
def get_leave_balance(
    actor_employee_id: str,
    actor_role: str,
    target_employee_id: str,
    leave_year: int = 2026,
) -> dict:
    """Fetch annual, sick, carryover, and WFH leave balances from PostgreSQL."""
    try:
        allowed, result_or_err = _authorize(actor_employee_id, actor_role, target_employee_id, "leave_balance")
        if not allowed:
            return {"ok": False, "authorized": False, "error": result_or_err}

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT lb.employee_id, e.full_name, lb.leave_year,
                           lb.annual_total::float, lb.annual_used::float, lb.annual_pending::float,
                           (lb.annual_total - lb.annual_used - lb.annual_pending)::float AS annual_remaining,
                           lb.sick_total::float, lb.sick_used::float,
                           (lb.sick_total - lb.sick_used)::float AS sick_remaining,
                           lb.carryover_days::float,
                           lb.wfh_allowance_days, lb.wfh_used_days,
                           (lb.wfh_allowance_days - lb.wfh_used_days) AS wfh_remaining_days
                    FROM leave_balances lb
                    JOIN employees e ON e.employee_id = lb.employee_id
                    WHERE lb.employee_id = %s AND lb.leave_year = %s
                    """,
                    (result_or_err, leave_year),
                )
                row = cur.fetchone()
        if not row:
            return {"ok": False, "authorized": True, "error": f"No leave balance found for {result_or_err} in {leave_year}."}
        return {"ok": True, "authorized": True, "leave_balance": dict(row)}
    except Exception:
        logger.error("get_leave_balance failed")
        return {"ok": False, "error": "Unable to fetch leave balance."}


@mcp.tool(annotations=READ)
def get_employee_department(
    actor_employee_id: str,
    actor_role: str,
    target_employee_id: str,
) -> dict:
    """Fetch department assignment, cost center, and department head for an employee."""
    try:
        allowed, result_or_err = _authorize(actor_employee_id, actor_role, target_employee_id, "employee_department")
        if not allowed:
            return {"ok": False, "authorized": False, "error": result_or_err}

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT e.employee_id, e.full_name, e.job_title,
                           d.id AS department_id, d.code AS department_code,
                           d.name AS department_name, d.cost_center,
                           d.location, d.head_name
                    FROM employees e
                    JOIN departments d ON d.id = e.department_id
                    WHERE e.employee_id = %s
                    """,
                    (result_or_err,),
                )
                row = cur.fetchone()
        if not row:
            return {"ok": False, "authorized": True, "error": f"Employee {result_or_err} not found."}
        return {"ok": True, "authorized": True, "department": dict(row)}
    except Exception:
        logger.error("get_employee_department failed")
        return {"ok": False, "error": "Unable to fetch department."}


@mcp.tool(annotations=READ)
def get_assigned_it_assets(
    actor_employee_id: str,
    actor_role: str,
    target_employee_id: str,
) -> dict:
    """List IT hardware and security assets assigned to an employee."""
    try:
        allowed, result_or_err = _authorize(actor_employee_id, actor_role, target_employee_id, "it_assets")
        if not allowed:
            return {"ok": False, "authorized": False, "error": result_or_err}

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT asset_id, employee_id, asset_type, model, serial_number,
                           os_version, assigned_date::text AS assigned_date,
                           warranty_expiry::text AS warranty_expiry,
                           refresh_eligible_date::text AS refresh_eligible_date,
                           status, disk_encrypted
                    FROM it_assets
                    WHERE employee_id = %s
                    ORDER BY asset_id ASC
                    """,
                    (result_or_err,),
                )
                rows = [dict(r) for r in cur.fetchall()]
        return {"ok": True, "authorized": True, "employee_id": result_or_err, "assets": rows}
    except Exception:
        logger.error("get_assigned_it_assets failed")
        return {"ok": False, "error": "Unable to fetch IT assets."}


@mcp.tool(annotations=READ)
def search_policies(query: str, top_k: int = 4, category: Optional[str] = None, file_type: Optional[str] = None) -> dict:
    """Search HR and IT policy documents via hybrid pgvector + PostgreSQL FTS and return citations."""
    try:
        from app.rag.retriever import search_policy_chunks

        cleaned = (query or "").strip()
        if not cleaned:
            return {"ok": False, "error": "Search query cannot be empty."}
        if len(cleaned) > 8000:
            return {"ok": False, "error": "Search query is too long."}
        res = search_policy_chunks(
            query=cleaned,
            top_k=max(1, min(top_k, 8)),
            category=category,
            file_type=file_type,
        )
        return {
            "ok": True,
            "found": res["found"],
            "chunks": res["chunks"],
            "citations": res["citations"],
            "retrieval_ms": res["retrieval_ms"],
            "confidence": res["confidence"],
        }
    except Exception:
        logger.error("search_policies failed")
        return {"ok": False, "error": "Policy search failed."}


@mcp.tool(annotations=CREATE)
def create_ticket(
    actor_employee_id: str,
    actor_role: str,
    target_employee_id: str,
    category: str,
    priority: Literal["Low", "Medium", "High", "Urgent"],
    subject: str,
    description: str,
    confirmed: StrictBool = False,
    idempotency_key: Optional[str] = None,
) -> dict:
    """Create a support ticket in PostgreSQL with explicit confirmation and duplicate prevention."""
    try:
        allowed, result_or_err = _authorize(actor_employee_id, actor_role, target_employee_id, "support_tickets")
        if not allowed:
            return {"ok": False, "authorized": False, "error": result_or_err}

        if confirmed is not True:
            return {
                "ok": False,
                "confirmation_required": True,
                "error": "Explicit user confirmation is required before creating a support ticket.",
            }

        clean_cat = category.strip() if category.strip() in ALLOWED_CATEGORIES else "General Support"
        clean_subj = (subject or "").strip()
        clean_desc = (description or "").strip()
        if len(clean_subj) < 4 or len(clean_desc) < 8:
            return {"ok": False, "error": "Ticket subject (min 4 chars) and description (min 8 chars) are required."}

        if priority not in {"Low", "Medium", "High", "Urgent"}:
            return {"ok": False, "error": "Invalid ticket priority."}
        if len(clean_subj) > 200 or len(clean_desc) > 4000 or len(idempotency_key or "") > 128:
            return {"ok": False, "error": "Ticket fields exceed their length limits."}

        content_hash = hashlib.sha256(
            f"{result_or_err}|{clean_cat}|{clean_subj.lower()}".encode("utf-8")
        ).hexdigest()
        idem_key = (idempotency_key or "").strip() or None
        assigned_team = TEAM_BY_CATEGORY.get(clean_cat, "IT Service Desk")

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                # Serialize checks and inserts across stdio processes until commit.
                cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                            ("helpdesk:ticket:" + result_or_err,))
                if idem_key:
                    cur.execute(
                        """
                        SELECT ticket_id, employee_id, category, priority, subject, status, assigned_team, created_at::text
                        FROM support_tickets
                        WHERE employee_id = %s AND idempotency_key = %s
                        """,
                        (result_or_err, idem_key),
                    )
                    dup = cur.fetchone()
                    if dup:
                        return {
                            "ok": True,
                            "duplicate_prevented": True,
                            "ticket": dict(dup),
                            "message": f"Duplicate submission prevented; returning existing ticket {dup['ticket_id']}.",
                        }

                cur.execute(
                    """
                    SELECT ticket_id, employee_id, category, priority, subject, status, assigned_team, created_at::text
                    FROM support_tickets
                    WHERE employee_id = %s
                      AND content_hash = %s
                      AND created_at >= NOW() - INTERVAL '10 minutes'
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    (result_or_err, content_hash),
                )
                recent_dup = cur.fetchone()
                if recent_dup:
                    return {
                        "ok": True,
                        "duplicate_prevented": True,
                        "ticket": dict(recent_dup),
                        "message": f"Duplicate submission prevented; matching ticket {recent_dup['ticket_id']} was already created recently.",
                    }

                ticket_id = f"HD-2026-{uuid.uuid4().hex[:6].upper()}"
                sla_hours = {"Urgent": 2, "High": 4, "Medium": 24, "Low": 48}.get(priority, 24)
                cur.execute(
                    """
                    INSERT INTO support_tickets (
                        ticket_id, employee_id, category, priority, subject,
                        description, status, assigned_team, idempotency_key, content_hash,
                        sla_hours, due_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, 'Open', %s, %s, %s,
                        %s, NOW() + (%s * INTERVAL '1 hour')
                    )
                    ON CONFLICT (idempotency_key) DO NOTHING
                    RETURNING ticket_id, employee_id, category, priority, subject,
                              description, status, assigned_team, sla_hours,
                              due_at::text AS due_at, created_at::text AS created_at
                    """,
                    (
                        ticket_id,
                        result_or_err,
                        clean_cat,
                        priority,
                        clean_subj[:200],
                        clean_desc,
                        assigned_team,
                        idem_key,
                        content_hash,
                        sla_hours,
                        sla_hours,
                    ),
                )
                row = cur.fetchone()
                if not row:
                    return {"ok": False, "error": "Unable to accept this submission key."}
                created = dict(row)
                cur.execute(
                    """
                    INSERT INTO ticket_history (ticket_id, actor_id, action, old_status, new_status, notes)
                    VALUES (%s, %s, 'CREATED', NULL, 'Open', %s)
                    """,
                    (ticket_id, _validate_emp_id(actor_employee_id), "Ticket created via HelpDesk AI MCP server."),
                )

        log_security_event(
            event_type="TICKET_CREATED",
            severity="INFO",
            action="CREATE_TICKET",
            outcome="ALLOWED",
            reason=f"Created support ticket {ticket_id} for {result_or_err}.",
            employee_id=actor_employee_id,
            actor_role=actor_role,
            resource=ticket_id,
            details={"category": clean_cat, "priority": priority},
        )
        return {"ok": True, "duplicate_prevented": False, "ticket": created}
    except Exception:
        logger.error("create_ticket failed")
        return {"ok": False, "error": "Failed to create ticket."}


@mcp.tool(annotations=READ)
def get_ticket_status(
    actor_employee_id: str,
    actor_role: str,
    ticket_id: str,
) -> dict:
    """Retrieve current status and history of a specific ticket if authorized."""
    try:
        clean_tid = (ticket_id or "").strip().upper()
        if not TICKET_ID_RE.match(clean_tid):
            return {"ok": False, "error": "Invalid ticket ID format."}

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ticket_id, employee_id, category, priority, subject,
                           description, status, assigned_team,
                           created_at::text AS created_at, updated_at::text AS updated_at
                    FROM support_tickets
                    WHERE ticket_id = %s
                    """,
                    (clean_tid,),
                )
                ticket = cur.fetchone()
                if not ticket:
                    return {"ok": False, "error": f"Ticket {clean_tid} not found."}

                allowed, err = _authorize(actor_employee_id, actor_role, ticket["employee_id"], clean_tid)
                if not allowed:
                    return {"ok": False, "authorized": False, "error": "Ticket access denied."}

                cur.execute(
                    """
                    SELECT actor_id, action, old_status, new_status, notes, created_at::text AS created_at
                    FROM ticket_history
                    WHERE ticket_id = %s
                    ORDER BY id ASC
                    """,
                    (clean_tid,),
                )
                history = [dict(h) for h in cur.fetchall()]

        return {"ok": True, "authorized": True, "ticket": dict(ticket), "history": history}
    except Exception:
        logger.error("get_ticket_status failed")
        return {"ok": False, "error": "Failed to get ticket status."}


@mcp.tool(annotations=READ)
def list_employee_tickets(
    actor_employee_id: str,
    actor_role: str,
    target_employee_id: str,
    limit: int = 20,
) -> dict:
    """List support tickets belonging to an authorized employee."""
    try:
        allowed, result_or_err = _authorize(actor_employee_id, actor_role, target_employee_id, "employee_tickets")
        if not allowed:
            return {"ok": False, "authorized": False, "error": result_or_err}

        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ticket_id, employee_id, category, priority, subject,
                           description, status, assigned_team,
                           created_at::text AS created_at, updated_at::text AS updated_at
                    FROM support_tickets
                    WHERE employee_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (result_or_err, max(1, min(limit, 50))),
                )
                rows = [dict(r) for r in cur.fetchall()]
        return {"ok": True, "authorized": True, "employee_id": result_or_err, "tickets": rows}
    except Exception:
        logger.error("list_employee_tickets failed")
        return {"ok": False, "error": "Failed to list employee tickets."}


if __name__ == "__main__":
    mcp.run(transport="stdio")

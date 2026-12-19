"""Enterprise IT/HR Service Management: tickets, SLA, escalation, comments, search & Kanban."""

from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StrictBool

from app.api.cache import api_cache
from app.api.deps import enforce_rate_limit, get_current_user
from app.db.connection import db_session
from app.mcp_server.client import call_mcp_tool
from app.security.audit import log_security_event
from app.security.auth import AuthenticatedUser, is_admin_role

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


class CreateTicketRequest(BaseModel):
    category: str = Field(..., min_length=2, max_length=64)
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    subject: str = Field(..., min_length=4, max_length=200)
    description: str = Field(..., min_length=8, max_length=4000)
    confirmed: StrictBool = False
    target_employee_id: Optional[str] = Field(default=None, max_length=32)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class TicketUpdateRequest(BaseModel):
    status: Optional[Literal["Open", "In Progress", "Resolved", "Closed"]] = None
    priority: Optional[Literal["Low", "Medium", "High", "Urgent"]] = None
    assigned_team: Optional[str] = Field(default=None, max_length=64)
    escalated: Optional[bool] = None
    escalated_to: Optional[str] = Field(default=None, max_length=64)
    note: Optional[str] = Field(default=None, max_length=400)


class TicketCommentRequest(BaseModel):
    comment: str = Field(..., min_length=2, max_length=2000)
    is_internal: bool = False


@router.get("")
async def list_tickets(
    employee_id: Optional[str] = Query(default=None),
    all_tickets: bool = Query(default=False),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """List & filter tickets with SLA metadata (strictly scoped by RBAC)."""
    is_adm = is_admin_role(user.role)
    target_emp = (employee_id or user.employee_id).strip().upper()
    if not is_adm and target_emp != user.employee_id:
        raise HTTPException(status_code=403, detail="Not authorized to list another employee's tickets.")

    clauses = []
    params: list = []
    if not (all_tickets and is_adm):
        clauses.append("employee_id = %s")
        params.append(target_emp)
    if status_filter and status_filter.lower() != "all":
        clauses.append("status = %s")
        params.append(status_filter)
    if priority and priority.lower() != "all":
        clauses.append("priority = %s")
        params.append(priority)
    if category and category.lower() != "all":
        clauses.append("category = %s")
        params.append(category)
    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(ticket_id ILIKE %s OR subject ILIKE %s OR description ILIKE %s)")
        params.extend([like, like, like])

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT ticket_id, employee_id, category, priority, subject,
                       description, status, assigned_team, sla_hours,
                       due_at::text AS due_at, escalated, escalated_to,
                       resolved_at::text AS resolved_at,
                       created_at::text AS created_at, updated_at::text AS updated_at,
                       (status IN ('Open', 'In Progress') AND due_at IS NOT NULL AND due_at < NOW()) AS sla_breached
                FROM support_tickets
                {where_sql}
                ORDER BY created_at DESC
                LIMIT 100
                """,
                tuple(params),
            )
            rows = list(cur.fetchall())
    return {"ok": True, "tickets": rows}


@router.post("")
async def create_ticket_endpoint(
    payload: CreateTicketRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Create a support ticket via MCP with explicit confirmation, SLA, and duplicate prevention."""
    target = payload.target_employee_id or user.employee_id
    res = await call_mcp_tool(
        "create_ticket",
        {
            "actor_employee_id": user.employee_id,
            "actor_role": user.role,
            "target_employee_id": target,
            "category": payload.category,
            "priority": payload.priority,
            "subject": payload.subject,
            "description": payload.description,
            "confirmed": payload.confirmed,
            "idempotency_key": payload.idempotency_key,
        },
    )
    if not res.get("ok"):
        if res.get("confirmation_required"):
            raise HTTPException(status_code=400, detail=res.get("error"))
        if res.get("authorized") is False:
            raise HTTPException(status_code=403, detail=res.get("error"))
        raise HTTPException(status_code=400, detail=res.get("error", "Ticket creation failed."))
    api_cache.invalidate_namespaces("overview", "analytics")
    return res


@router.get("/{ticket_id}")
async def get_ticket(
    ticket_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Fetch ticket status, SLA info, audit history, and comments."""
    res = await call_mcp_tool(
        "get_ticket_status",
        {"actor_employee_id": user.employee_id, "actor_role": user.role, "ticket_id": ticket_id},
    )
    if not res.get("ok"):
        status_code = 403 if res.get("authorized") is False else 404
        raise HTTPException(status_code=status_code, detail=res.get("error"))

    clean_tid = ticket_id.strip().upper()
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT sla_hours, due_at::text AS due_at, escalated, escalated_to,
                       resolved_at::text AS resolved_at,
                       (status IN ('Open', 'In Progress') AND due_at IS NOT NULL AND due_at < NOW()) AS sla_breached
                FROM support_tickets
                WHERE ticket_id = %s
                """,
                (clean_tid,),
            )
            sla_meta = cur.fetchone()
            if sla_meta:
                res["ticket"].update(dict(sla_meta))

            if is_admin_role(user.role):
                cur.execute(
                    """
                    SELECT id, author_id, author_role, comment, is_internal, created_at::text AS created_at
                    FROM ticket_comments
                    WHERE ticket_id = %s
                    ORDER BY id ASC
                    """,
                    (clean_tid,),
                )
            else:
                cur.execute(
                    """
                    SELECT id, author_id, author_role, comment, is_internal, created_at::text AS created_at
                    FROM ticket_comments
                    WHERE ticket_id = %s AND is_internal = FALSE
                    ORDER BY id ASC
                    """,
                    (clean_tid,),
                )
            res["comments"] = list(cur.fetchall())
    return res


@router.patch("/{ticket_id}")
async def update_ticket_lifecycle(
    ticket_id: str,
    payload: TicketUpdateRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Update ticket status, assignment, priority, or human escalation with RBAC."""
    clean_tid = ticket_id.strip().upper()
    is_adm = is_admin_role(user.role)

    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM support_tickets WHERE ticket_id = %s", (clean_tid,))
            existing = cur.fetchone()
            if not existing:
                raise HTTPException(status_code=404, detail=f"Ticket {clean_tid} not found.")

            is_owner = existing["employee_id"] == user.employee_id
            if not is_adm and not is_owner:
                raise HTTPException(status_code=403, detail="Not authorized to modify this ticket.")

            # Employees may escalate their own ticket, while admins may change status/team/priority
            if not is_adm and (payload.status is not None or payload.assigned_team is not None or payload.priority is not None):
                raise HTTPException(status_code=403, detail="Only HR/IT administrators can change ticket status, team assignment, or priority.")

            new_status = payload.status or existing["status"]
            new_priority = payload.priority or existing["priority"]
            new_team = payload.assigned_team or existing["assigned_team"]
            new_escalated = payload.escalated if payload.escalated is not None else existing["escalated"]
            new_escalated_to = payload.escalated_to or (existing["escalated_to"] if not new_escalated else existing["escalated_to"] or "Senior Escalation Lead")
            resolved_sql = "NOW()" if new_status in ("Resolved", "Closed") and existing["status"] not in ("Resolved", "Closed") else "resolved_at"

            cur.execute(
                f"""
                UPDATE support_tickets
                SET status = %s,
                    priority = %s,
                    assigned_team = %s,
                    escalated = %s,
                    escalated_to = %s,
                    resolved_at = {resolved_sql},
                    updated_at = NOW()
                WHERE ticket_id = %s
                RETURNING ticket_id, employee_id, category, priority, subject, status,
                          assigned_team, sla_hours, due_at::text AS due_at, escalated,
                          escalated_to, resolved_at::text AS resolved_at, updated_at::text AS updated_at
                """,
                (new_status, new_priority, new_team, new_escalated, new_escalated_to, clean_tid),
            )
            updated = dict(cur.fetchone())

            action = "ESCALATED" if payload.escalated else "STATUS_UPDATED"
            notes = payload.note or f"Updated by {user.employee_id}: status={new_status}, team={new_team}, escalated={new_escalated}"
            cur.execute(
                """
                INSERT INTO ticket_history (ticket_id, actor_id, action, old_status, new_status, notes)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (clean_tid, user.employee_id, action, existing["status"], new_status, notes),
            )

    log_security_event(
        event_type="TICKET_LIFECYCLE_UPDATED",
        severity="WARNING" if payload.escalated else "INFO",
        action=action,
        outcome="ALLOWED",
        reason=f"Ticket {clean_tid} updated ({existing['status']} -> {new_status}, escalated={new_escalated}).",
        employee_id=user.employee_id,
        actor_role=user.role,
        resource=clean_tid,
    )
    api_cache.invalidate_namespaces("overview", "analytics")
    return {"ok": True, "ticket": updated}


@router.post("/{ticket_id}/comments")
async def add_ticket_comment(
    ticket_id: str,
    payload: TicketCommentRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Add a comment to a support ticket with RBAC."""
    clean_tid = ticket_id.strip().upper()
    is_adm = is_admin_role(user.role)
    if payload.is_internal and not is_adm:
        raise HTTPException(status_code=403, detail="Only administrators can post internal notes.")

    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT employee_id FROM support_tickets WHERE ticket_id = %s", (clean_tid,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Ticket {clean_tid} not found.")
            if row["employee_id"] != user.employee_id and not is_adm:
                raise HTTPException(status_code=403, detail="Not authorized to comment on this ticket.")

            cur.execute(
                """
                INSERT INTO ticket_comments (ticket_id, author_id, author_role, comment, is_internal)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, author_id, author_role, comment, is_internal, created_at::text AS created_at
                """,
                (clean_tid, user.employee_id, user.role, payload.comment.strip(), payload.is_internal),
            )
            comment = dict(cur.fetchone())
    return {"ok": True, "comment": comment}

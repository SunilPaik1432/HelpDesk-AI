"""Support ticket routes backed by official MCP server and PostgreSQL."""

from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.cache import api_cache
from app.api.deps import enforce_rate_limit, get_current_user
from app.db.connection import db_session
from app.mcp_server.client import call_mcp_tool
from app.security.auth import AuthenticatedUser, is_admin_role

router = APIRouter(prefix="/api/tickets", tags=["tickets"])


class CreateTicketRequest(BaseModel):
    category: str = Field(..., min_length=2, max_length=64)
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    subject: str = Field(..., min_length=4, max_length=200)
    description: str = Field(..., min_length=8, max_length=4000)
    confirmed: bool = False
    target_employee_id: Optional[str] = Field(default=None, max_length=32)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


@router.get("")
async def list_tickets(
    employee_id: Optional[str] = Query(default=None),
    all_tickets: bool = Query(default=False),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """List tickets for the authenticated user (or all tickets for admins)."""
    if all_tickets and is_admin_role(user.role):
        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ticket_id, employee_id, category, priority, subject,
                           description, status, assigned_team,
                           created_at::text AS created_at, updated_at::text AS updated_at
                    FROM support_tickets
                    ORDER BY created_at DESC
                    LIMIT 100
                    """
                )
                return {"ok": True, "tickets": list(cur.fetchall())}

    target = employee_id or user.employee_id
    res = await call_mcp_tool(
        "list_employee_tickets",
        {"actor_employee_id": user.employee_id, "actor_role": user.role, "target_employee_id": target},
    )
    if not res.get("ok"):
        raise HTTPException(status_code=403 if res.get("authorized") is False else 400, detail=res.get("error"))
    return res


@router.post("")
async def create_ticket_endpoint(
    payload: CreateTicketRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Create a support ticket via MCP with explicit confirmation and duplicate prevention."""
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
    """Fetch ticket status and audit history via MCP."""
    res = await call_mcp_tool(
        "get_ticket_status",
        {"actor_employee_id": user.employee_id, "actor_role": user.role, "ticket_id": ticket_id},
    )
    if not res.get("ok"):
        status_code = 403 if res.get("authorized") is False else 404
        raise HTTPException(status_code=status_code, detail=res.get("error"))
    return res

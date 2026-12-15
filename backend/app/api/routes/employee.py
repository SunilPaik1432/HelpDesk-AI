"""Employee self-service endpoints backed by real MCP tools and RBAC."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_current_user
from app.mcp_server.client import call_mcp_tool
from app.security.auth import AuthenticatedUser

router = APIRouter(prefix="/api/employee", tags=["employee"])


def _handle_mcp_result(res: dict) -> dict:
    if not res.get("ok"):
        status_code = 403 if res.get("authorized") is False else 404
        raise HTTPException(status_code=status_code, detail=res.get("error", "Request failed."))
    return res


@router.get("/profile")
async def get_profile(
    employee_id: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Fetch employee profile via real MCP server with RBAC."""
    target = employee_id or user.employee_id
    res = await call_mcp_tool(
        "get_employee_profile",
        {"actor_employee_id": user.employee_id, "actor_role": user.role, "target_employee_id": target},
    )
    return _handle_mcp_result(res)


@router.get("/leave-balance")
async def get_leave_balance(
    employee_id: Optional[str] = Query(default=None),
    year: int = Query(default=2026, ge=2020, le=2035),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Fetch employee leave balance via real MCP server with RBAC."""
    target = employee_id or user.employee_id
    res = await call_mcp_tool(
        "get_leave_balance",
        {
            "actor_employee_id": user.employee_id,
            "actor_role": user.role,
            "target_employee_id": target,
            "leave_year": year,
        },
    )
    return _handle_mcp_result(res)


@router.get("/department")
async def get_department(
    employee_id: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Fetch employee department via real MCP server with RBAC."""
    target = employee_id or user.employee_id
    res = await call_mcp_tool(
        "get_employee_department",
        {"actor_employee_id": user.employee_id, "actor_role": user.role, "target_employee_id": target},
    )
    return _handle_mcp_result(res)


@router.get("/assets")
async def get_assets(
    employee_id: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Fetch assigned IT assets via real MCP server with RBAC."""
    target = employee_id or user.employee_id
    res = await call_mcp_tool(
        "get_assigned_it_assets",
        {"actor_employee_id": user.employee_id, "actor_role": user.role, "target_employee_id": target},
    )
    return _handle_mcp_result(res)

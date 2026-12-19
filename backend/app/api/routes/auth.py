"""Authentication routes for synthetic demo accounts."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.security.rate_limit import rate_limiter
from app.security.audit import log_security_event
from app.security.auth import (
    AuthenticatedUser,
    authenticate_demo_employee,
    create_access_token,
    list_demo_accounts,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    employee_id: str = Field(..., min_length=2, max_length=32)
    pin: str = Field(..., min_length=4, max_length=32)


@router.get("/demo-accounts")
async def get_demo_accounts() -> dict:
    """List synthetic demo employee and administrator accounts."""
    try:
        accounts = list_demo_accounts()
        return {"accounts": accounts, "demo_pin_hint": "demo1234"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {type(exc).__name__}")


@router.post("/login")
async def login(payload: LoginRequest) -> dict:
    """Authenticate synthetic employee/admin and issue signed bearer token."""
    allowed, _ = rate_limiter.check(f"login:{payload.employee_id.strip().upper()}", limit=10)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")
    user = authenticate_demo_employee(payload.employee_id, payload.pin)
    if not user:
        log_security_event(
            event_type="LOGIN_FAILED",
            severity="WARNING",
            action="LOGIN",
            outcome="BLOCKED",
            reason=f"Invalid demo credentials for employee_id={payload.employee_id.upper()}",
            employee_id=payload.employee_id.upper(),
            resource="auth",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid employee ID or demo PIN.",
        )

    token = create_access_token(user)
    log_security_event(
        event_type="LOGIN_SUCCESS",
        severity="INFO",
        action="LOGIN",
        outcome="ALLOWED",
        reason=f"Authenticated {user.employee_id} ({user.role}).",
        employee_id=user.employee_id,
        actor_role=user.role,
        resource="auth",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "employee_id": user.employee_id,
            "full_name": user.full_name,
            "role": user.role,
            "department_id": user.department_id,
            "department_name": user.department_name,
            "work_mode": user.work_mode,
        },
    }


@router.get("/me")
async def me(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Return currently authenticated actor identity."""
    return {
        "employee_id": user.employee_id,
        "full_name": user.full_name,
        "role": user.role,
        "department_id": user.department_id,
        "department_name": user.department_name,
        "work_mode": user.work_mode,
    }

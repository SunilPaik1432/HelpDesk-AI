"""FastAPI authentication, RBAC, and rate-limiting dependencies."""

from typing import Optional
from fastapi import Depends, Header, HTTPException, Request, status

from app.security.auth import AuthenticatedUser, is_admin_role, verify_access_token
from app.security.rate_limit import rate_limiter


def get_current_user(authorization: Optional[str] = Header(default=None)) -> AuthenticatedUser:
    """Extract and validate Bearer token; never trust unverified user IDs."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization Bearer token.",
        )
    token = authorization.split(" ", 1)[1].strip()
    user = verify_access_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )
    return user


def require_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Enforce deterministic administrative RBAC."""
    if not is_admin_role(user.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Administrator role required (current role: {user.role}).",
        )
    return user


def enforce_rate_limit(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Apply sliding-window rate limiting per authenticated employee."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"{user.employee_id}:{client_ip}"
    allowed, _ = rate_limiter.check(key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait briefly before sending more requests.",
        )
    return user

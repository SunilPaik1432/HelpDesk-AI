"""Deterministic authentication and role-based access control (RBAC)."""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Optional

from app.config import get_settings
from app.db.connection import db_session
from app.db.seed import hash_pin


ADMIN_ROLES = {"admin", "hr_admin", "it_admin"}


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified actor identity passed through FastAPI, LangGraph, and MCP."""

    employee_id: str
    full_name: str
    role: str
    department_id: str
    department_name: str
    work_mode: str


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_access_token(user: AuthenticatedUser) -> str:
    """Create a signed HMAC-SHA256 bearer token with expiration."""
    settings = get_settings()
    now = int(time.time())
    payload = {
        "sub": user.employee_id,
        "name": user.full_name,
        "role": user.role,
        "dept": user.department_id,
        "dept_name": user.department_name,
        "work_mode": user.work_mode,
        "iat": now,
        "exp": now + settings.token_expire_minutes * 60,
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        settings.auth_secret_key.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def verify_access_token(token: str) -> Optional[AuthenticatedUser]:
    """Validate token signature and expiry; return AuthenticatedUser or None."""
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        settings = get_settings()
        expected_sig = hmac.new(
            settings.auth_secret_key.encode("utf-8"),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        provided_sig = sig_b64
        if not hmac.compare_digest(_b64url_encode(expected_sig), provided_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) <= int(time.time()):
            return None
        return AuthenticatedUser(
            employee_id=payload["sub"],
            full_name=payload["name"],
            role=payload["role"],
            department_id=payload["dept"],
            department_name=payload.get("dept_name", ""),
            work_mode=payload.get("work_mode", "hybrid"),
        )
    except Exception:
        return None


def authenticate_demo_employee(employee_id: str, pin: str) -> Optional[AuthenticatedUser]:
    """Verify synthetic employee credentials against PostgreSQL."""
    emp_id = employee_id.strip().upper()
    pin_hash = hash_pin(pin)
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.employee_id, e.full_name, e.role, e.department_id,
                       d.name AS department_name, e.work_mode, e.status, e.demo_pin_hash
                FROM employees e
                JOIN departments d ON d.id = e.department_id
                WHERE e.employee_id = %s
                """,
                (emp_id,),
            )
            row = cur.fetchone()
    if not row or row["status"] != "active":
        return None
    if not hmac.compare_digest(row["demo_pin_hash"], pin_hash):
        return None
    return AuthenticatedUser(
        employee_id=row["employee_id"],
        full_name=row["full_name"],
        role=row["role"],
        department_id=row["department_id"],
        department_name=row["department_name"],
        work_mode=row["work_mode"],
    )


def list_demo_accounts() -> list[dict]:
    """Return non-sensitive summary of synthetic demo accounts for login selector."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.employee_id, e.full_name, e.role, e.job_title,
                       d.name AS department_name, e.work_mode
                FROM employees e
                JOIN departments d ON d.id = e.department_id
                WHERE e.status = 'active'
                ORDER BY e.employee_id ASC
                """
            )
            return list(cur.fetchall())


def is_admin_role(role: str) -> bool:
    """Return True if role holds administrative privileges."""
    return role in ADMIN_ROLES


def authorize_employee_access(actor: AuthenticatedUser, target_employee_id: str) -> tuple[bool, str]:
    """Deterministic RBAC check independent of the LLM."""
    target = (target_employee_id or "").strip().upper()
    if not target:
        return True, "Self access"
    if actor.employee_id.upper() == target:
        return True, "Self access allowed"
    if is_admin_role(actor.role):
        return True, f"Administrative role '{actor.role}' access allowed"
    return False, (
        f"Access denied: employee {actor.employee_id} (role={actor.role}) "
        f"is not authorized to access records for {target}."
    )

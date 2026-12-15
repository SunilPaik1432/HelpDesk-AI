"""Shared pytest fixtures for unit, security, and integration tests."""

import pytest

from app.api.cache import api_cache
from app.security.auth import AuthenticatedUser, create_access_token
from app.security.rate_limit import rate_limiter


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    rate_limiter.reset()
    api_cache.clear()
    yield
    rate_limiter.reset()
    api_cache.clear()


@pytest.fixture
def employee_e102() -> AuthenticatedUser:
    return AuthenticatedUser(
        employee_id="E102",
        full_name="Rohan Verma",
        role="employee",
        department_id="DEPT-ENG",
        department_name="Platform Engineering",
        work_mode="hybrid",
    )


@pytest.fixture
def admin_e105() -> AuthenticatedUser:
    return AuthenticatedUser(
        employee_id="E105",
        full_name="Marcus Chen",
        role="admin",
        department_id="DEPT-IT",
        department_name="Information Technology & Security",
        work_mode="onsite",
    )


@pytest.fixture
def token_e102(employee_e102: AuthenticatedUser) -> str:
    return create_access_token(employee_e102)


@pytest.fixture
def token_admin(admin_e105: AuthenticatedUser) -> str:
    return create_access_token(admin_e105)

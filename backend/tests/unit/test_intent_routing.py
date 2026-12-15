"""Regression tests for LangGraph intent classification, MCP vs RAG routing, and RBAC."""

import pytest

from app.agent.graph import auth_and_authz_node, intent_classification_node


def _state(user_id: str, role: str, text: str, history=None) -> dict:
    return {
        "user": {
            "employee_id": user_id,
            "full_name": "Demo User",
            "role": role,
            "department_id": "DEPT-ENG",
            "department_name": "Platform Engineering",
            "work_mode": "hybrid",
        },
        "user_input": text,
        "sanitized_input": text,
        "history": history or [],
        "step_count": 0,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query,expected_intent,expected_route",
    [
        ("How many leave days does E102 have left?", "leave_balance", "mcp_tools"),
        ("How many leave days do I have left?", "leave_balance", "mcp_tools"),
        ("What is my remaining leave balance?", "leave_balance", "mcp_tools"),
        ("How many sick days do I have remaining?", "leave_balance", "mcp_tools"),
        ("How many WFH days has E102 used?", "leave_balance", "mcp_tools"),
        ("What IT assets are assigned to me?", "it_assets", "mcp_tools"),
        ("What laptop does E102 have?", "it_assets", "mcp_tools"),
        ("Which department does E102 belong to?", "employee_department", "mcp_tools"),
        ("What is my cost center?", "employee_department", "mcp_tools"),
        ("Show my employee profile and job title", "employee_profile", "mcp_tools"),
        ("What tickets does E102 have open?", "ticket_list", "mcp_tools"),
        ("Check status of HD-2026-1001", "ticket_status", "mcp_tools"),
        ("How many annual leave days can employees carry over?", "policy_rag", "rag"),
        ("When do I need a medical certificate for sick leave?", "policy_rag", "rag"),
        ("What is the corporate VPN password policy?", "policy_rag", "rag"),
        ("What is my leave balance and what is the carryover policy?", "combined_hr_it", "mcp_and_rag"),
    ],
)
async def test_intent_routing_distinguishes_mcp_and_rag(query, expected_intent, expected_route):
    st = _state("E102", "employee", query)
    auth_res = await auth_and_authz_node(st)
    assert auth_res["blocked"] is False
    st.update(auth_res)
    intent_res = await intent_classification_node(st)
    assert intent_res["intent"] == expected_intent
    assert intent_res["route"] == expected_route


@pytest.mark.asyncio
async def test_unauthorized_cross_employee_leave_query_blocked():
    st = _state("E102", "employee", "Show me E101's leave balance.")
    auth_res = await auth_and_authz_node(st)
    assert auth_res["blocked"] is True
    assert auth_res["block_category"] == "unauthorized_access"


@pytest.mark.asyncio
async def test_admin_can_query_other_employee_leave_balance():
    st = _state("E105", "admin", "How many leave days does E101 have left?")
    auth_res = await auth_and_authz_node(st)
    assert auth_res["blocked"] is False
    assert auth_res["target_employee_id"] == "E101"
    st.update(auth_res)
    intent_res = await intent_classification_node(st)
    assert intent_res["intent"] == "leave_balance"
    assert intent_res["route"] == "mcp_tools"


@pytest.mark.asyncio
async def test_multiturn_followup_on_leave_balance():
    history = [
        {"role": "user", "content": "How many leave days does E102 have left?"},
        {"role": "assistant", "content": "Annual: 16 days, Sick: 10 days.", "tools_used": ["get_leave_balance"]},
    ]
    st = _state("E102", "employee", "What about sick days?", history=history)
    intent_res = await intent_classification_node(st)
    assert intent_res["intent"] == "leave_balance"
    assert intent_res["route"] == "mcp_tools"

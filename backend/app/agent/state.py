"""LangGraph multi-agent state definition for HelpDesk AI."""

from typing import Any, Optional, TypedDict


class AgentState(TypedDict, total=False):
    conversation_id: str
    user: dict[str, Any]
    user_input: str
    sanitized_input: str
    channel: str
    language: str
    language_override: Optional[str]
    history: list[dict[str, Any]]
    provider_override: Optional[str]
    model_override: Optional[str]
    confirm_ticket: bool
    pending_ticket_draft: Optional[dict[str, Any]]
    idempotency_key: Optional[str]

    step_count: int
    started_at_ms: int
    latency_ms: int

    blocked: bool
    block_reason: str
    block_category: str

    intent: str
    route: str
    assigned_agent: str
    agent_path: list[str]
    target_employee_id: str
    ticket_id_query: Optional[str]

    tools_invoked: list[str]
    tool_results: dict[str, Any]
    retrieved_chunks: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    validated_citations: list[dict[str, Any]]
    timeline: list[dict[str, Any]]

    pending_confirmation: Optional[dict[str, Any]]
    draft_response: str
    final_response: str
    redactions: list[str]
    model_used: str
    status: str
    error: Optional[str]

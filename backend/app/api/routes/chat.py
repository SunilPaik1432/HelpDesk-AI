"""Chat & multi-turn conversation persistence routes."""

import json
import uuid
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.graph import run_helpdesk_agent, stream_helpdesk_agent
from app.api.cache import api_cache
from app.api.deps import enforce_rate_limit, get_current_user
from app.db.connection import db_session
from app.security.auth import AuthenticatedUser, is_admin_role

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2500)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    provider: Optional[str] = Field(default=None, max_length=32)
    model: Optional[str] = Field(default=None, max_length=80)
    confirm_ticket: bool = False
    pending_ticket_draft: Optional[dict[str, Any]] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


def load_conversation_history(conversation_id: str, employee_id: str) -> list[dict[str, Any]]:
    """Fetch recent turns for a conversation owned by employee_id."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT role, content, citations, tools_used, created_at::text AS created_at
                FROM conversation_messages
                WHERE conversation_id = %s AND employee_id = %s
                ORDER BY id DESC
                LIMIT 10
                """,
                (conversation_id, employee_id),
            )
            rows = list(cur.fetchall())
    rows.reverse()
    return rows


def persist_turn(
    conversation_id: str,
    employee_id: str,
    user_message: str,
    agent_result: dict[str, Any],
    channel: str = "text",
) -> None:
    """Persist conversation and user/assistant messages in PostgreSQL."""
    title = (user_message.strip()[:72] + ("..." if len(user_message.strip()) > 72 else "")) or "New Conversation"
    model_used = agent_result.get("model_used", "")
    provider, _, model_name = model_used.partition("/")

    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO conversations (conversation_id, employee_id, title, channel)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (conversation_id) DO UPDATE SET updated_at = NOW()
                """,
                (conversation_id, employee_id, title, channel),
            )
            cur.execute(
                """
                INSERT INTO conversation_messages (
                    conversation_id, employee_id, role, content,
                    citations, tools_used, blocked
                )
                VALUES (%s, %s, 'user', %s, '[]'::jsonb, '[]'::jsonb, FALSE)
                """,
                (conversation_id, employee_id, user_message),
            )
            cur.execute(
                """
                INSERT INTO conversation_messages (
                    conversation_id, employee_id, role, content,
                    citations, tools_used, model_provider, model_name,
                    latency_ms, blocked
                )
                VALUES (%s, %s, 'assistant', %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s)
                """,
                (
                    conversation_id,
                    employee_id,
                    agent_result["reply"],
                    json.dumps(agent_result.get("citations", [])),
                    json.dumps(agent_result.get("tools_used", [])),
                    provider or None,
                    model_name or None,
                    int(agent_result.get("latency_ms", 0)),
                    bool(agent_result.get("blocked", False)),
                ),
            )


@router.post("/chat")
async def chat_endpoint(
    payload: ChatRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Execute the LangGraph agent workflow and persist conversation history."""
    conv_id = payload.conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
    try:
        history = load_conversation_history(conv_id, user.employee_id)
    except Exception:
        history = []

    result = await run_helpdesk_agent(
        user=user,
        message=payload.message,
        conversation_id=conv_id,
        history=history,
        channel="text",
        provider_override=payload.provider,
        model_override=payload.model,
        confirm_ticket=payload.confirm_ticket,
        pending_ticket_draft=payload.pending_ticket_draft,
        idempotency_key=payload.idempotency_key,
    )

    try:
        persist_turn(conv_id, user.employee_id, payload.message, result, channel="text")
    except Exception:
        pass
    api_cache.invalidate_namespaces("overview", "analytics")

    return result


@router.post("/chat/stream")
async def chat_stream_endpoint(
    payload: ChatRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
):
    """Stream real-time LangGraph node timeline updates and final response over SSE."""
    conv_id = payload.conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
    try:
        history = load_conversation_history(conv_id, user.employee_id)
    except Exception:
        history = []

    async def event_generator():
        final_result = None
        async for evt in stream_helpdesk_agent(
            user=user,
            message=payload.message,
            conversation_id=conv_id,
            history=history,
            channel="text",
            provider_override=payload.provider,
            model_override=payload.model,
            confirm_ticket=payload.confirm_ticket,
            pending_ticket_draft=payload.pending_ticket_draft,
            idempotency_key=payload.idempotency_key,
        ):
            if evt["event"] == "final":
                final_result = evt["data"]
            yield f"event: {evt['event']}\ndata: {json.dumps(evt['data'], default=str)}\n\n"

        if final_result is not None:
            try:
                persist_turn(conv_id, user.employee_id, payload.message, final_result, channel="text")
            except Exception:
                pass
            api_cache.invalidate_namespaces("overview", "analytics")

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/conversations")
async def list_conversations(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """List conversations belonging to the current user (or all for admin)."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            if is_admin_role(user.role):
                cur.execute(
                    """
                    SELECT c.conversation_id, c.employee_id, c.title, c.channel,
                           c.created_at::text AS created_at, c.updated_at::text AS updated_at,
                           COUNT(m.id) AS message_count
                    FROM conversations c
                    LEFT JOIN conversation_messages m ON m.conversation_id = c.conversation_id
                    GROUP BY c.conversation_id
                    ORDER BY c.updated_at DESC
                    LIMIT 50
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT c.conversation_id, c.employee_id, c.title, c.channel,
                           c.created_at::text AS created_at, c.updated_at::text AS updated_at,
                           COUNT(m.id) AS message_count
                    FROM conversations c
                    LEFT JOIN conversation_messages m ON m.conversation_id = c.conversation_id
                    WHERE c.employee_id = %s
                    GROUP BY c.conversation_id
                    ORDER BY c.updated_at DESC
                    LIMIT 50
                    """,
                    (user.employee_id,),
                )
            rows = list(cur.fetchall())
    return {"conversations": rows}


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Retrieve all messages in an authorized conversation."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT conversation_id, employee_id, title, channel FROM conversations WHERE conversation_id = %s",
                (conversation_id,),
            )
            conv = cur.fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            if conv["employee_id"] != user.employee_id and not is_admin_role(user.role):
                raise HTTPException(status_code=403, detail="Not authorized to access this conversation.")

            cur.execute(
                """
                SELECT id, role, content, citations, tools_used, model_provider,
                       model_name, latency_ms, blocked, created_at::text AS created_at
                FROM conversation_messages
                WHERE conversation_id = %s
                ORDER BY id ASC
                """,
                (conversation_id,),
            )
            messages = list(cur.fetchall())

    return {"conversation": conv, "messages": messages}

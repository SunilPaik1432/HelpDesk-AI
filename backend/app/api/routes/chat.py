"""Chat, SSE streaming, persistent conversation memory, summarization, search, deletion, and feedback."""

import json
import uuid
from typing import Any, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StrictBool

from app.agent.checkpointer import PostgresCheckpointSaver
from app.agent.graph import run_helpdesk_agent, stream_helpdesk_agent
from app.api.cache import api_cache
from app.api.deps import enforce_rate_limit, get_current_user
from app.db.connection import db_session
from app.security.auth import AuthenticatedUser, is_admin_role

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2500)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    language: Optional[str] = Field(default="auto", pattern="^(auto|en|hi|mr)$")
    provider: Optional[str] = Field(default=None, max_length=32)
    model: Optional[str] = Field(default=None, max_length=80)
    confirm_ticket: StrictBool = False
    pending_ticket_draft: Optional[dict[str, Any]] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class FeedbackRequest(BaseModel):
    conversation_id: str = Field(..., min_length=3, max_length=64)
    message_id: Optional[int] = None
    rating: Literal[-1, 1]
    comment: Optional[str] = Field(default=None, max_length=500)


class MemorySettingsUpdate(BaseModel):
    retention_days: int = Field(default=90, ge=7, le=365)
    auto_summarize: bool = True
    preferred_language: str = Field(default="en", pattern="^(en|hi|mr)$")


def load_conversation_history(conversation_id: str, employee_id: str) -> list[dict[str, Any]]:
    """Fetch recent turns strictly owned by employee_id."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT employee_id FROM conversations WHERE conversation_id = %s", (conversation_id,))
            owner = cur.fetchone()
            if owner and owner["employee_id"] != employee_id:
                raise HTTPException(status_code=403, detail="Conversation access denied.")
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
    language: str = "en",
) -> None:
    """Persist conversation, user/assistant messages, and auto-summary in PostgreSQL."""
    title = (user_message.strip()[:72] + ("..." if len(user_message.strip()) > 72 else "")) or "New Conversation"
    model_used = agent_result.get("model_used", "")
    provider, _, model_name = model_used.partition("/")
    summary_snippet = f"{user_message.strip()[:90]} -> {agent_result.get('reply', '').strip()[:120]}"

    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO conversations (conversation_id, employee_id, title, channel, language, summary)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (conversation_id) DO UPDATE SET
                    updated_at = NOW(),
                    language = EXCLUDED.language,
                    summary = COALESCE(conversations.summary, EXCLUDED.summary)
                WHERE conversations.employee_id = EXCLUDED.employee_id
                """,
                (conversation_id, employee_id, title, channel, language, summary_snippet),
            )
            if cur.rowcount != 1:
                raise HTTPException(status_code=403, detail="Conversation access denied.")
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
    """Execute the multi-agent LangGraph workflow and persist conversation history."""
    conv_id = payload.conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
    try:
        history = load_conversation_history(conv_id, user.employee_id)
    except HTTPException:
        raise
    except Exception:
        history = []

    lang_override = None if (not payload.language or payload.language == "auto") else payload.language

    result = await run_helpdesk_agent(
        user=user,
        message=payload.message,
        conversation_id=conv_id,
        history=history,
        channel="text",
        language_override=lang_override,
        provider_override=payload.provider,
        model_override=payload.model,
        confirm_ticket=payload.confirm_ticket,
        pending_ticket_draft=payload.pending_ticket_draft,
        idempotency_key=payload.idempotency_key,
    )

    try:
        persist_turn(
            conv_id, user.employee_id, payload.message, result,
            channel="text", language=result.get("language", "en"),
        )
    except HTTPException:
        raise
    except Exception:
        pass
    api_cache.invalidate_namespaces("overview", "analytics")
    return result


@router.post("/chat/stream")
async def chat_stream_endpoint(
    payload: ChatRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
):
    """Stream real-time multi-agent LangGraph node updates and final response over SSE."""
    conv_id = payload.conversation_id or f"conv-{uuid.uuid4().hex[:12]}"
    try:
        history = load_conversation_history(conv_id, user.employee_id)
    except HTTPException:
        raise
    except Exception:
        history = []

    lang_override = None if (not payload.language or payload.language == "auto") else payload.language

    async def event_generator():
        final_result = None
        async for evt in stream_helpdesk_agent(
            user=user,
            message=payload.message,
            conversation_id=conv_id,
            history=history,
            channel="text",
            language_override=lang_override,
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
                persist_turn(
                    conv_id, user.employee_id, payload.message, final_result,
                    channel="text", language=final_result.get("language", "en"),
                )
            except Exception:
                pass
            api_cache.invalidate_namespaces("overview", "analytics")

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/chat/feedback")
async def submit_feedback(
    payload: FeedbackRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Record thumbs up/down quality feedback for an AI response."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT employee_id FROM conversations WHERE conversation_id = %s", (payload.conversation_id,))
            conv = cur.fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            if conv["employee_id"] != user.employee_id and not is_admin_role(user.role):
                raise HTTPException(status_code=403, detail="Not authorized for this conversation.")
            cur.execute(
                """
                INSERT INTO response_feedback (conversation_id, message_id, employee_id, rating, comment)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, rating, created_at::text AS created_at
                """,
                (payload.conversation_id, payload.message_id, user.employee_id, payload.rating, payload.comment),
            )
            row = cur.fetchone()
    api_cache.invalidate_namespaces("analytics")
    return {"ok": True, "feedback": dict(row)}


@router.get("/conversations")
async def list_conversations(
    q: Optional[str] = Query(default=None, max_length=120),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """List or search persisted conversations belonging to the current user (or all for admin)."""
    search_like = f"%{q.strip()}%" if q and q.strip() else None
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            if is_admin_role(user.role):
                if search_like:
                    cur.execute(
                        """
                        SELECT c.conversation_id, c.employee_id, c.title, c.channel, c.language, c.summary,
                               c.created_at::text AS created_at, c.updated_at::text AS updated_at,
                               COUNT(m.id)::int AS message_count
                        FROM conversations c
                        LEFT JOIN conversation_messages m ON m.conversation_id = c.conversation_id
                        WHERE c.title ILIKE %s OR COALESCE(c.summary, '') ILIKE %s
                           OR EXISTS (SELECT 1 FROM conversation_messages cm WHERE cm.conversation_id = c.conversation_id AND cm.content ILIKE %s)
                        GROUP BY c.conversation_id
                        ORDER BY c.updated_at DESC
                        LIMIT 50
                        """,
                        (search_like, search_like, search_like),
                    )
                else:
                    cur.execute(
                        """
                        SELECT c.conversation_id, c.employee_id, c.title, c.channel, c.language, c.summary,
                               c.created_at::text AS created_at, c.updated_at::text AS updated_at,
                               COUNT(m.id)::int AS message_count
                        FROM conversations c
                        LEFT JOIN conversation_messages m ON m.conversation_id = c.conversation_id
                        GROUP BY c.conversation_id
                        ORDER BY c.updated_at DESC
                        LIMIT 50
                        """
                    )
            else:
                if search_like:
                    cur.execute(
                        """
                        SELECT c.conversation_id, c.employee_id, c.title, c.channel, c.language, c.summary,
                               c.created_at::text AS created_at, c.updated_at::text AS updated_at,
                               COUNT(m.id)::int AS message_count
                        FROM conversations c
                        LEFT JOIN conversation_messages m ON m.conversation_id = c.conversation_id
                        WHERE c.employee_id = %s
                          AND (c.title ILIKE %s OR COALESCE(c.summary, '') ILIKE %s
                               OR EXISTS (SELECT 1 FROM conversation_messages cm WHERE cm.conversation_id = c.conversation_id AND cm.content ILIKE %s))
                        GROUP BY c.conversation_id
                        ORDER BY c.updated_at DESC
                        LIMIT 50
                        """,
                        (user.employee_id, search_like, search_like, search_like),
                    )
                else:
                    cur.execute(
                        """
                        SELECT c.conversation_id, c.employee_id, c.title, c.channel, c.language, c.summary,
                               c.created_at::text AS created_at, c.updated_at::text AS updated_at,
                               COUNT(m.id)::int AS message_count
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
                "SELECT conversation_id, employee_id, title, channel, language, summary FROM conversations WHERE conversation_id = %s",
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


@router.post("/conversations/{conversation_id}/summarize")
async def summarize_conversation(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Generate and persist a concise conversation summary."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT employee_id, title FROM conversations WHERE conversation_id = %s", (conversation_id,))
            conv = cur.fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            if conv["employee_id"] != user.employee_id and not is_admin_role(user.role):
                raise HTTPException(status_code=403, detail="Not authorized.")
            cur.execute(
                "SELECT role, content FROM conversation_messages WHERE conversation_id = %s ORDER BY id ASC",
                (conversation_id,),
            )
            msgs = list(cur.fetchall())
            user_topics = [m["content"].strip()[:80] for m in msgs if m["role"] == "user"][:4]
            summary = f"{len(msgs)} turns | Topics: " + ("; ".join(user_topics) if user_topics else conv["title"])
            cur.execute(
                "UPDATE conversations SET summary = %s, updated_at = NOW() WHERE conversation_id = %s",
                (summary[:500], conversation_id),
            )
    return {"ok": True, "conversation_id": conversation_id, "summary": summary[:500]}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Delete a conversation and its employee-isolated LangGraph checkpoints."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT employee_id FROM conversations WHERE conversation_id = %s", (conversation_id,))
            conv = cur.fetchone()
            if not conv:
                raise HTTPException(status_code=404, detail="Conversation not found.")
            if conv["employee_id"] != user.employee_id and not is_admin_role(user.role):
                raise HTTPException(status_code=403, detail="Not authorized to delete this conversation.")
            cur.execute("DELETE FROM conversations WHERE conversation_id = %s", (conversation_id,))
            owner_id = conv["employee_id"]

    await PostgresCheckpointSaver().adelete_thread(f"{owner_id}:{conversation_id}")
    api_cache.invalidate_namespaces("overview", "analytics")
    return {"ok": True, "deleted": conversation_id}


@router.get("/memory/settings")
async def get_memory_settings(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Fetch employee-scoped memory retention & summarization preferences."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT employee_id, retention_days, auto_summarize, preferred_language FROM employee_memory_settings WHERE employee_id = %s",
                (user.employee_id,),
            )
            row = cur.fetchone()
    if not row:
        return {
            "employee_id": user.employee_id,
            "retention_days": 90,
            "auto_summarize": True,
            "preferred_language": "en",
        }
    return dict(row)


@router.put("/memory/settings")
async def update_memory_settings(
    payload: MemorySettingsUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Persist employee memory retention & preferred language settings."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO employee_memory_settings (employee_id, retention_days, auto_summarize, preferred_language, updated_at)
                VALUES (%s, %s, %s, %s, NOW())
                ON CONFLICT (employee_id) DO UPDATE SET
                    retention_days = EXCLUDED.retention_days,
                    auto_summarize = EXCLUDED.auto_summarize,
                    preferred_language = EXCLUDED.preferred_language,
                    updated_at = NOW()
                RETURNING employee_id, retention_days, auto_summarize, preferred_language
                """,
                (user.employee_id, payload.retention_days, payload.auto_summarize, payload.preferred_language),
            )
            row = cur.fetchone()
    return {"ok": True, "settings": dict(row)}

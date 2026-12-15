"""Policy knowledge base hybrid search, document versioning, preview, upload, and RAG evaluations."""

from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from app.api.cache import api_cache
from app.api.deps import enforce_rate_limit, get_current_user
from app.config import UPLOADS_DIR, get_settings
from app.db.connection import db_session
from app.mcp_server.client import call_mcp_tool
from app.rag.indexer import get_document_preview, index_policy_file, list_indexed_documents
from app.security.audit import log_security_event
from app.security.auth import AuthenticatedUser, is_admin_role
from app.security.guardrails import validate_uploaded_file

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


@router.get("/documents")
async def get_documents(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """List all active indexed policy documents with versions."""
    def _compute() -> dict:
        docs = list_indexed_documents()
        return {"documents": docs, "total": len(docs)}

    return api_cache.get_or_compute("knowledge_docs", user.employee_id, user.role, "all", 15.0, _compute)


@router.get("/documents/{document_id}/preview")
async def preview_document(
    document_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Return extracted text chunks and version history for a policy document."""
    data = get_document_preview(document_id)
    if not data:
        raise HTTPException(status_code=404, detail="Policy document not found.")
    return data


@router.get("/evaluations")
async def get_rag_evaluations(
    limit: int = Query(default=25, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Return real RAG retrieval latency and groundedness telemetry from PostgreSQL."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, query, top_score::float, avg_score::float, retrieval_ms,
                       chunks_returned, grounded, citations_count, created_at::text AS created_at
                FROM rag_evaluations
                ORDER BY id DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = list(cur.fetchall())
            cur.execute(
                """
                SELECT COUNT(*)::int AS total_searches,
                       COALESCE(AVG(retrieval_ms), 0)::int AS avg_retrieval_ms,
                       COALESCE(AVG(top_score), 0)::float AS avg_top_score,
                       COALESCE(SUM(CASE WHEN grounded THEN 1 ELSE 0 END), 0)::int AS grounded_count
                FROM rag_evaluations
                """
            )
            summary = dict(cur.fetchone())
    return {"evaluations": rows, "summary": summary}


@router.get("/search")
async def search_knowledge(
    q: str = Query(..., min_length=2, max_length=300),
    top_k: int = Query(default=4, ge=1, le=8),
    category: Optional[str] = Query(default=None),
    file_type: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Search policy documents via hybrid MCP search_policies tool."""
    res = await call_mcp_tool(
        "search_policies",
        {"query": q, "top_k": top_k, "category": category, "file_type": file_type},
    )
    if not res.get("ok"):
        raise HTTPException(status_code=500, detail=res.get("error", "Policy search failed."))
    return res


@router.post("/upload")
async def upload_and_index_policy(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Validate, detect duplicates, version, store, and index a PDF, DOCX, or TXT policy document."""
    if not is_admin_role(user.role):
        log_security_event(
            event_type="UNAUTHORIZED_DOCUMENT_UPLOAD",
            severity="HIGH",
            action="UPLOAD_POLICY",
            outcome="BLOCKED",
            reason=f"Employee {user.employee_id} (role={user.role}) attempted policy upload.",
            employee_id=user.employee_id,
            actor_role=user.role,
            resource=file.filename,
        )
        raise HTTPException(status_code=403, detail="Only HR/IT administrators may upload policy documents.")

    settings = get_settings()
    content = await file.read()
    valid, reason, safe_name = validate_uploaded_file(
        filename=file.filename or "",
        content_bytes=content,
        allowed_extensions=settings.allowed_extensions_set,
        max_bytes=settings.max_upload_bytes,
    )
    if not valid:
        log_security_event(
            event_type="INVALID_FILE_UPLOAD_BLOCKED",
            severity="WARNING",
            action="UPLOAD_POLICY",
            outcome="BLOCKED",
            reason=reason,
            employee_id=user.employee_id,
            actor_role=user.role,
            resource=safe_name or "unknown",
        )
        raise HTTPException(status_code=400, detail=reason)

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    target_path = UPLOADS_DIR / safe_name
    target_path.write_bytes(content)

    try:
        indexed = index_policy_file(target_path, uploaded_by=user.employee_id, force_reindex=False)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to index document: {exc}")

    log_security_event(
        event_type="POLICY_DOCUMENT_INDEXED",
        severity="INFO",
        action="UPLOAD_POLICY",
        outcome="ALLOWED",
        reason=f"Processed {safe_name} (status={indexed['status']}, chunks={indexed['chunk_count']}).",
        employee_id=user.employee_id,
        actor_role=user.role,
        resource=safe_name,
        details=indexed,
    )
    api_cache.invalidate_namespaces("knowledge_docs", "overview", "analytics")
    return {"ok": True, "indexed": indexed}

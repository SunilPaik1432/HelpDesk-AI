"""Policy document indexing with version management and duplicate detection."""

import hashlib
import json
from pathlib import Path
from typing import Callable, Optional

from app.config import POLICIES_DIR
from app.db.connection import db_session
from app.rag.chunker import chunk_document
from app.rag.embeddings import embed_texts
from app.rag.loader import load_policy_file
from app.security.audit import log_security_event


def _file_checksum(file_path: Path) -> str:
    return hashlib.sha256(file_path.read_bytes()).hexdigest()


def index_policy_file(
    file_path: Path,
    uploaded_by: str = "system",
    embed_fn: Optional[Callable[[list[str]], list[list[float]]]] = None,
    force_reindex: bool = False,
) -> dict:
    """Load, chunk, embed, and persist a policy file with versioning and duplicate detection."""
    checksum = _file_checksum(file_path)
    doc_id = f"doc-{hashlib.sha1(file_path.name.encode('utf-8')).hexdigest()[:12]}"

    next_version = 1
    with db_session() as conn:
        with conn.cursor() as cur:
            # Check duplicate content across any existing document
            cur.execute(
                "SELECT id, filename, version, chunk_count FROM policy_documents WHERE checksum = %s LIMIT 1",
                (checksum,),
            )
            dup = cur.fetchone()
            if dup and not force_reindex:
                return {
                    "document_id": dup["id"],
                    "filename": dup["filename"],
                    "status": "duplicate_detected",
                    "duplicate_of": dup["filename"],
                    "version": dup["version"],
                    "chunk_count": dup["chunk_count"],
                }

            cur.execute("SELECT id, checksum, chunk_count, version FROM policy_documents WHERE id = %s", (doc_id,))
            existing = cur.fetchone()
            if existing:
                if existing["checksum"] == checksum and not force_reindex:
                    return {
                        "document_id": doc_id,
                        "filename": file_path.name,
                        "status": "unchanged",
                        "version": existing["version"],
                        "chunk_count": existing["chunk_count"],
                    }
                next_version = int(existing["version"]) + (1 if existing["checksum"] != checksum else 0)

    loaded = load_policy_file(file_path)
    if loaded.injection_flags:
        log_security_event(
            event_type="UPLOAD_INDIRECT_INJECTION_SANITIZED",
            severity="WARNING",
            action="INDEX_DOCUMENT",
            outcome="REDACTED",
            reason=f"Suspicious directive lines filtered during indexing of {loaded.filename}.",
            employee_id=uploaded_by,
            resource=loaded.filename,
            details={"flagged_samples": loaded.injection_flags[:5]},
        )

    chunks = chunk_document(loaded.text)
    if not chunks:
        raise ValueError(f"No extractable text found in {file_path.name}")

    generator = embed_fn or embed_texts
    vectors = generator([c.content for c in chunks])

    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM document_chunks WHERE document_id = %s", (doc_id,))
            cur.execute(
                """
                INSERT INTO policy_documents (
                    id, title, filename, file_type, category, policy_code,
                    checksum, chunk_count, uploaded_by, status, version, is_active, indexed_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'indexed', %s, TRUE, NOW())
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title,
                    file_type = EXCLUDED.file_type,
                    category = EXCLUDED.category,
                    policy_code = EXCLUDED.policy_code,
                    checksum = EXCLUDED.checksum,
                    chunk_count = EXCLUDED.chunk_count,
                    uploaded_by = EXCLUDED.uploaded_by,
                    status = 'indexed',
                    version = %s,
                    is_active = TRUE,
                    indexed_at = NOW()
                """,
                (
                    doc_id,
                    loaded.title,
                    loaded.filename,
                    loaded.file_type,
                    loaded.category,
                    loaded.policy_code,
                    checksum,
                    len(chunks),
                    uploaded_by,
                    next_version,
                    next_version,
                ),
            )
            cur.execute(
                """
                INSERT INTO policy_document_versions (
                    document_id, version, checksum, chunk_count, uploaded_by
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (doc_id, next_version, checksum, len(chunks), uploaded_by),
            )

            for chunk, vec in zip(chunks, vectors):
                meta = {
                    "filename": loaded.filename,
                    "title": loaded.title,
                    "policy_code": loaded.policy_code,
                    "category": loaded.category,
                    "section": chunk.section_title,
                    "version": next_version,
                }
                cur.execute(
                    """
                    INSERT INTO document_chunks (
                        document_id, chunk_index, section_title, content,
                        token_estimate, metadata, embedding
                    )
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::vector)
                    """,
                    (
                        doc_id,
                        chunk.chunk_index,
                        chunk.section_title,
                        chunk.content,
                        chunk.token_estimate,
                        json.dumps(meta),
                        vec,
                    ),
                )

    return {
        "document_id": doc_id,
        "filename": loaded.filename,
        "title": loaded.title,
        "policy_code": loaded.policy_code,
        "category": loaded.category,
        "version": next_version,
        "status": "indexed",
        "chunk_count": len(chunks),
        "injection_flags_filtered": len(loaded.injection_flags),
    }


def index_all_policies(
    directory: Path | None = None,
    embed_fn: Optional[Callable[[list[str]], list[list[float]]]] = None,
    force_reindex: bool = False,
) -> list[dict]:
    """Index all supported policy files (.txt, .pdf, .docx) in a directory."""
    target_dir = directory or POLICIES_DIR
    results: list[dict] = []
    for path in sorted(target_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in {".txt", ".pdf", ".docx"}:
            results.append(index_policy_file(path, uploaded_by="system", embed_fn=embed_fn, force_reindex=force_reindex))
    return results


def list_indexed_documents() -> list[dict]:
    """Return metadata for all active indexed policy documents."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, filename, file_type, category, policy_code,
                       chunk_count, uploaded_by, status, version, indexed_at::text AS indexed_at
                FROM policy_documents
                WHERE is_active = TRUE
                ORDER BY category ASC, policy_code ASC
                """
            )
            return list(cur.fetchall())


def get_document_preview(document_id: str) -> Optional[dict]:
    """Return document metadata, version history, and extracted chunk text for preview."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, filename, file_type, category, policy_code,
                       checksum, chunk_count, uploaded_by, status, version, indexed_at::text AS indexed_at
                FROM policy_documents
                WHERE id = %s
                """,
                (document_id,),
            )
            doc = cur.fetchone()
            if not doc:
                return None

            cur.execute(
                """
                SELECT chunk_index, section_title, content
                FROM document_chunks
                WHERE document_id = %s
                ORDER BY chunk_index ASC
                """,
                (document_id,),
            )
            chunks = list(cur.fetchall())

            cur.execute(
                """
                SELECT version, checksum, chunk_count, uploaded_by, indexed_at::text AS indexed_at
                FROM policy_document_versions
                WHERE document_id = %s
                ORDER BY version DESC
                """,
                (document_id,),
            )
            versions = list(cur.fetchall())
            if not versions:
                versions = [
                    {
                        "version": doc["version"],
                        "checksum": doc["checksum"],
                        "chunk_count": doc["chunk_count"],
                        "uploaded_by": doc["uploaded_by"],
                        "indexed_at": doc["indexed_at"],
                    }
                ]

    return {
        "document": dict(doc),
        "chunks": chunks,
        "versions": versions,
    }


if __name__ == "__main__":
    summary = index_all_policies()
    for item in summary:
        print(item)

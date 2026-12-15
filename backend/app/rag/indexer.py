"""Policy document indexing into PostgreSQL + pgvector."""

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
    """Load, chunk, embed, and persist a policy file into pgvector."""
    checksum = _file_checksum(file_path)
    doc_id = f"doc-{hashlib.sha1(file_path.name.encode('utf-8')).hexdigest()[:12]}"

    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, checksum, chunk_count FROM policy_documents WHERE id = %s", (doc_id,))
            existing = cur.fetchone()
            if existing and existing["checksum"] == checksum and not force_reindex:
                return {
                    "document_id": doc_id,
                    "filename": file_path.name,
                    "status": "unchanged",
                    "chunk_count": existing["chunk_count"],
                }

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
                    checksum, chunk_count, uploaded_by, status, indexed_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'indexed', NOW())
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title,
                    file_type = EXCLUDED.file_type,
                    category = EXCLUDED.category,
                    policy_code = EXCLUDED.policy_code,
                    checksum = EXCLUDED.checksum,
                    chunk_count = EXCLUDED.chunk_count,
                    uploaded_by = EXCLUDED.uploaded_by,
                    status = 'indexed',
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
                ),
            )

            for chunk, vec in zip(chunks, vectors):
                meta = {
                    "filename": loaded.filename,
                    "title": loaded.title,
                    "policy_code": loaded.policy_code,
                    "category": loaded.category,
                    "section": chunk.section_title,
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
    """Return metadata for all indexed policy documents."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, title, filename, file_type, category, policy_code,
                       chunk_count, uploaded_by, status, indexed_at
                FROM policy_documents
                ORDER BY category ASC, policy_code ASC
                """
            )
            return list(cur.fetchall())


if __name__ == "__main__":
    summary = index_all_policies()
    for item in summary:
        print(item)

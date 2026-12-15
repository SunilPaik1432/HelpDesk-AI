"""Hybrid pgvector + PostgreSQL Full-Text Search retriever with metadata filters & evaluation telemetry."""

import re
import time
from typing import Callable, Optional

from app.db.connection import db_session
from app.rag.embeddings import embed_query
from app.security.guardrails import sanitize_untrusted_text


STOPWORDS = {
    "what", "is", "the", "a", "an", "for", "of", "in", "on", "to", "how",
    "many", "much", "can", "i", "my", "do", "does", "company", "policy",
    "about", "and", "or", "are", "with", "if", "when", "we", "our",
}


def _extract_keywords(query: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9]{3,}", (query or "").lower())
    return [t for t in tokens if t not in STOPWORDS][:8]


def _log_rag_eval(
    query: str,
    top_score: float,
    avg_score: float,
    retrieval_ms: int,
    chunks_returned: int,
    citations_count: int,
) -> None:
    try:
        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO rag_evaluations (
                        query, top_score, avg_score, retrieval_ms,
                        chunks_returned, grounded, citations_count
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        query[:500],
                        round(top_score, 4),
                        round(avg_score, 4),
                        retrieval_ms,
                        chunks_returned,
                        chunks_returned > 0,
                        citations_count,
                    ),
                )
    except Exception:
        pass


def search_policy_chunks(
    query: str,
    top_k: int = 4,
    min_score: float = 0.68,
    category: Optional[str] = None,
    file_type: Optional[str] = None,
    embed_fn: Optional[Callable[[str], list[float]]] = None,
    record_eval: bool = True,
) -> dict:
    """Hybrid pgvector cosine + PostgreSQL FTS search with metadata filtering and indirect injection defense."""
    t0 = time.perf_counter()
    q_embed = (embed_fn or embed_query)(query)
    keywords = _extract_keywords(query)

    filters = ["pd.is_active = TRUE"]
    filter_params: list = []
    if category and category.lower() != "all":
        filters.append("LOWER(pd.category) = LOWER(%s)")
        filter_params.append(category.strip())
    if file_type and file_type.lower() != "all":
        filters.append("LOWER(pd.file_type) = LOWER(%s)")
        filter_params.append(file_type.strip().lstrip("."))
    params: list = [q_embed, query, *filter_params, q_embed, max(top_k * 4, 14)]

    where_sql = " AND ".join(filters)

    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    dc.id,
                    dc.document_id,
                    dc.chunk_index,
                    dc.section_title,
                    dc.content,
                    pd.title AS doc_title,
                    pd.filename,
                    pd.policy_code,
                    pd.category,
                    pd.version,
                    1 - (dc.embedding <=> %s::vector) AS vector_score,
                    ts_rank_cd(dc.tsv, plainto_tsquery('english', %s)) AS fts_rank
                FROM document_chunks dc
                JOIN policy_documents pd ON pd.id = dc.document_id
                WHERE {where_sql}
                ORDER BY dc.embedding <=> %s::vector ASC
                LIMIT %s
                """,
                tuple(params),
            )
            rows = list(cur.fetchall())

    scored: list[dict] = []
    for row in rows:
        vec_score = float(row["vector_score"] or 0.0)
        fts_rank = float(row.get("fts_rank") or 0.0)
        haystack = f"{row['doc_title']} {row['section_title']} {row['content']}".lower()
        kw_hits = sum(1 for kw in keywords if kw in haystack)
        kw_bonus = min(0.16, kw_hits * 0.04) if keywords else 0.0
        fts_bonus = min(0.14, fts_rank * 0.35)
        combined = vec_score + kw_bonus + fts_bonus

        clean_content, flags = sanitize_untrusted_text(row["content"])
        scored.append(
            {
                "chunk_id": row["id"],
                "document_id": row["document_id"],
                "source": row["filename"],
                "title": row["doc_title"],
                "policy_code": row["policy_code"],
                "category": row["category"],
                "version": row.get("version", 1),
                "section": row["section_title"],
                "content": clean_content,
                "vector_score": round(vec_score, 4),
                "fts_score": round(fts_rank, 4),
                "score": round(combined, 4),
                "filtered_directives": len(flags),
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    top_results = [r for r in scored[:top_k] if r["score"] >= min_score]

    citations = []
    seen = set()
    for r in top_results:
        key = (r["policy_code"], r["section"])
        if key not in seen:
            seen.add(key)
            citations.append(
                {
                    "source": r["source"],
                    "title": r["title"],
                    "policy_code": r["policy_code"],
                    "section": r["section"],
                    "score": r["score"],
                    "vector_score": r["vector_score"],
                    "fts_score": r["fts_score"],
                }
            )

    retrieval_ms = max(1, int((time.perf_counter() - t0) * 1000))
    top_score = top_results[0]["score"] if top_results else (scored[0]["score"] if scored else 0.0)
    avg_score = (
        sum(r["score"] for r in top_results) / len(top_results)
        if top_results
        else 0.0
    )

    if record_eval:
        _log_rag_eval(query, top_score, avg_score, retrieval_ms, len(top_results), len(citations))

    return {
        "found": len(top_results) > 0,
        "chunks": top_results,
        "citations": citations,
        "retrieval_ms": retrieval_ms,
        "confidence": round(top_score, 4),
    }

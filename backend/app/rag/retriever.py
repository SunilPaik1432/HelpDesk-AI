"""Hybrid pgvector + lexical policy retriever with indirect injection filtering."""

import re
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


def search_policy_chunks(
    query: str,
    top_k: int = 4,
    min_score: float = 0.68,
    embed_fn: Optional[Callable[[str], list[float]]] = None,
) -> dict:
    """Retrieve relevant policy chunks from pgvector and compute grounded citations."""
    q_embed = (embed_fn or embed_query)(query)
    keywords = _extract_keywords(query)

    with db_session() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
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
                    1 - (dc.embedding <=> %s::vector) AS vector_score
                FROM document_chunks dc
                JOIN policy_documents pd ON pd.id = dc.document_id
                ORDER BY dc.embedding <=> %s::vector ASC
                LIMIT %s
                """,
                (q_embed, q_embed, max(top_k * 3, 12)),
            )
            rows = list(cur.fetchall())

    scored: list[dict] = []
    for row in rows:
        vec_score = float(row["vector_score"] or 0.0)
        haystack = f"{row['doc_title']} {row['section_title']} {row['content']}".lower()
        kw_hits = sum(1 for kw in keywords if kw in haystack)
        kw_bonus = min(0.18, kw_hits * 0.045) if keywords else 0.0
        combined = vec_score + kw_bonus

        clean_content, flags = sanitize_untrusted_text(row["content"])
        scored.append(
            {
                "chunk_id": row["id"],
                "document_id": row["document_id"],
                "source": row["filename"],
                "title": row["doc_title"],
                "policy_code": row["policy_code"],
                "category": row["category"],
                "section": row["section_title"],
                "content": clean_content,
                "vector_score": round(vec_score, 4),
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
                }
            )

    return {
        "found": len(top_results) > 0,
        "chunks": top_results,
        "citations": citations,
    }
